import asyncio
import logging
import random
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
from sqlalchemy import and_, or_, select, update

from app.db import utcnow
from app.models import Outbox
from app.services import set_state

log = logging.getLogger(__name__)


@dataclass
class Claim:
    id: str
    lease_token: str
    attempts: int
    payload: dict


@dataclass
class SendResult:
    success: bool
    message_id: str | None = None
    error: str | None = None
    retryable: bool = True
    retry_after: float | None = None


def claim_notification(sessions, lease_seconds: int = 90, max_attempts: int = 8) -> Claim | None:
    now = utcnow()
    eligible = or_(
        and_(Outbox.status.in_(["pending", "retry"]), Outbox.available_at <= now),
        and_(Outbox.status == "sending", Outbox.locked_until < now),
    )
    with sessions.begin() as session:
        row = session.scalar(
            select(Outbox)
            .where(eligible)
            .order_by(Outbox.available_at, Outbox.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if row is None:
            return None
        if row.attempts >= max_attempts:
            row.status = "dead"
            row.last_error = "notification_lease_exhausted"
            row.locked_until, row.lease_token = None, None
            return None
        token = str(uuid4())
        result = session.execute(
            update(Outbox)
            .where(Outbox.id == row.id, eligible)
            .values(
                status="sending",
                lease_token=token,
                locked_until=now + timedelta(seconds=lease_seconds),
                attempts=Outbox.attempts + 1,
            )
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            return None
        return Claim(row.id, token, row.attempts + 1, row.payload)


def finish_notification(sessions, claim: Claim, result: SendResult, max_attempts: int = 8):
    now = utcnow()
    with sessions.begin() as session:
        row = session.scalar(
            select(Outbox)
            .where(
                Outbox.id == claim.id,
                Outbox.lease_token == claim.lease_token,
                Outbox.status == "sending",
            )
            .with_for_update()
        )
        if row is None:
            return False
        row.locked_until, row.lease_token = None, None
        if result.success:
            row.status, row.sent_at, row.message_id, row.last_error = (
                "sent",
                now,
                result.message_id,
                None,
            )
        elif not result.retryable or claim.attempts >= max_attempts:
            row.status, row.last_error = "dead", result.error
        else:
            delay = (
                result.retry_after
                if result.retry_after is not None
                else min(3600, 2 ** min(claim.attempts, 11)) + random.uniform(0, 1)
            )
            row.status, row.last_error = "retry", result.error
            row.available_at = now + timedelta(seconds=max(1, delay))
        return True


def format_message(payload: dict) -> str:
    score = payload["attention_score"]
    attention = "高" if score >= 60 else "中" if score >= 30 else "低"
    amount = format(Decimal(payload["amount"]), ",.8f").rstrip("0").rstrip(".")
    usd = format(Decimal(payload["value_usd"]), ",.2f")
    reasons = payload.get("matched_rules", []) + payload.get("watched_addresses", [])
    return (
        f"🐋 Crypto Whale Monitor\n\n检测到巨鲸异动\n币种：{payload['symbol']}\n"
        f"交易金额：{amount} {payload['symbol']}\n估算价值：${usd}\n"
        f"发送方：{payload['from_owner']}\n接收方：{payload['to_owner']}\n"
        f"交易类型：{payload['tx_type']} / {payload['flow']}\n关注等级：{attention}（{score}/100）\n"
        f"时间（UTC）：{payload['timestamp']}\n匹配：{', '.join(reasons[:5])}\n"
        f"事件：{payload['id']}\n\n关注评分是未校准的启发式排序，不代表市场风险概率。"
    )[:3900]


async def send_telegram(
    client: httpx.AsyncClient, token: str, chat_id: str, payload: dict
) -> SendResult:
    body = {
        "chat_id": chat_id,
        "text": format_message(payload),
        "link_preview_options": {"is_disabled": True},
    }
    if payload.get("explorer_url"):
        body["reply_markup"] = {
            "inline_keyboard": [[{"text": "??????", "url": payload["explorer_url"]}]]
        }
    try:
        response = await client.post(f"https://api.telegram.org/bot{token}/sendMessage", json=body)
        try:
            data = response.json()
        except ValueError:
            return SendResult(
                False, error="telegram_invalid_response", retryable=response.status_code >= 500
            )
        if not isinstance(data, dict):
            return SendResult(False, error="telegram_invalid_response")
        if response.is_success and data.get("ok"):
            message = data.get("result")
            if not isinstance(message, dict) or "message_id" not in message:
                return SendResult(False, error="telegram_invalid_response")
            return SendResult(True, message_id=str(message["message_id"]))
        code = data.get("error_code", response.status_code)
        if not isinstance(code, int):
            return SendResult(False, error="telegram_invalid_response")
        if code == 429:
            wait = data.get("parameters", {}).get("retry_after", 30)
            return SendResult(False, error="telegram_rate_limited", retry_after=float(wait) + 1)
        return SendResult(
            False, error=f"telegram_http_{code}", retryable=code >= 500 or code in {408, 409}
        )
    except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
        # Never log request URLs: Telegram embeds the bot token in the URL.
        return SendResult(False, error="telegram_network_error")


async def notifier_loop(sessions, settings):
    async with httpx.AsyncClient(timeout=20) as client:
        while True:
            if not settings.telegram_enabled:
                await asyncio.to_thread(set_state, sessions, "notifier", {"status": "disabled"})
                await asyncio.sleep(20)
                continue
            token = settings.telegram_bot_token.get_secret_value()
            if not token or not settings.telegram_chat_id:
                await asyncio.to_thread(
                    set_state, sessions, "notifier", {"status": "waiting_configuration"}
                )
                await asyncio.sleep(20)
                continue
            try:
                claim = await asyncio.to_thread(
                    claim_notification,
                    sessions,
                    settings.notification_lease_seconds,
                    settings.notification_max_attempts,
                )
                if claim:
                    result = await send_telegram(client, token, settings.telegram_chat_id, claim.payload)
                    await asyncio.to_thread(
                        finish_notification, sessions, claim, result, settings.notification_max_attempts
                    )
                await asyncio.to_thread(set_state, sessions, "notifier", {"status": "running"})
                await asyncio.sleep(1.1)
            except Exception as exc:
                log.error("Notifier iteration failed (%s); lease will expire", type(exc).__name__)
                await asyncio.sleep(5)
