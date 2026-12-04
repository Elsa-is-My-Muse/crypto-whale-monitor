import asyncio
from datetime import timedelta

import httpx
import pytest

from app.db import aware, utcnow
from app.models import Outbox
from app.notifications import (
    SendResult,
    claim_notification,
    finish_notification,
    format_message,
    send_telegram,
)
from app.services import ingest


def test_claim_and_confirm_delivery(sessions, settings, alert):
    ingest(sessions, settings, alert)
    claim = claim_notification(sessions)
    assert claim.attempts == 1
    assert claim_notification(sessions) is None
    assert finish_notification(sessions, claim, SendResult(True, message_id="123"))
    with sessions() as session:
        row = session.get(Outbox, claim.id)
        assert row.status == "sent"
        assert row.sent_at is not None
        assert row.message_id == "123"


def test_retry_after_and_expired_worker_lease(sessions, settings, alert):
    ingest(sessions, settings, alert)
    claim = claim_notification(sessions)
    finish_notification(sessions, claim, SendResult(False, error="limited", retry_after=45))
    with sessions.begin() as session:
        row = session.get(Outbox, claim.id)
        assert row.status == "retry"
        assert aware(row.available_at) > utcnow() + timedelta(seconds=40)
        row.status = "sending"
        row.locked_until = utcnow() - timedelta(seconds=1)
    recovered = claim_notification(sessions)
    assert recovered.attempts == 2
    assert recovered.lease_token != claim.lease_token
    assert not finish_notification(sessions, claim, SendResult(True))
    assert finish_notification(sessions, recovered, SendResult(True, message_id="new"))


def test_permanent_error_is_dead_letter(sessions, settings, alert):
    ingest(sessions, settings, alert)
    claim = claim_notification(sessions)
    finish_notification(sessions, claim, SendResult(False, error="telegram_http_403", retryable=False))
    with sessions() as session:
        assert session.get(Outbox, claim.id).status == "dead"


def test_max_attempts_enters_dead_letter(sessions, settings, alert):
    ingest(sessions, settings, alert)
    claim = claim_notification(sessions)
    finish_notification(sessions, claim, SendResult(False, error="network"), max_attempts=1)
    with sessions() as session:
        assert session.get(Outbox, claim.id).status == "dead"


def test_telegram_success_429_and_no_secret_echo(sessions, settings, alert):
    ingest(sessions, settings, alert)
    payload = claim_notification(sessions).payload
    responses = [
        httpx.Response(200, json={"ok": True, "result": {"message_id": 77}}),
        httpx.Response(429, json={"ok": False, "error_code": 429, "parameters": {"retry_after": 8}}),
        httpx.Response(
            403, json={"ok": False, "error_code": 403, "description": "a secret must not echo"}
        ),
    ]

    def handler(request):
        assert b"parse_mode" not in request.content
        return responses.pop(0)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            success = await send_telegram(client, "token", "123", payload)
            limited = await send_telegram(client, "token", "123", payload)
            forbidden = await send_telegram(client, "token", "123", payload)
            assert success.message_id == "77"
            assert limited.retry_after == 9
            assert forbidden.error == "telegram_http_403"
            assert not forbidden.retryable

    asyncio.run(run())


def test_message_contains_traceable_event_id(sessions, settings, alert):
    ingest(sessions, settings, alert)
    payload = claim_notification(sessions).payload
    message = format_message(payload)
    assert payload["id"] in message
    assert "ETH" in message
    assert len(message) <= 3900


@pytest.mark.parametrize(
    "response_data", [[], {"ok": True, "result": None}, {"ok": False, "error_code": "bad"}]
)
def test_malformed_telegram_response_is_retryable(sessions, settings, alert, response_data):
    ingest(sessions, settings, alert)
    payload = claim_notification(sessions).payload

    async def run():
        transport = httpx.MockTransport(lambda _: httpx.Response(200, json=response_data))
        async with httpx.AsyncClient(transport=transport) as client:
            result = await send_telegram(client, "fixture-token", "123", payload)
            assert not result.success
            assert result.error == "telegram_invalid_response"
            assert result.retryable

    asyncio.run(run())


def test_crash_recovery_cannot_bypass_attempt_limit(sessions, settings, alert):
    ingest(sessions, settings, alert)
    claim = claim_notification(sessions)
    with sessions.begin() as session:
        item = session.get(Outbox, claim.id)
        item.attempts = 8
        item.locked_until = utcnow() - timedelta(seconds=1)
    assert claim_notification(sessions, max_attempts=8) is None
    with sessions() as session:
        item = session.get(Outbox, claim.id)
        assert item.status == "dead"
        assert item.last_error == "notification_lease_exhausted"
