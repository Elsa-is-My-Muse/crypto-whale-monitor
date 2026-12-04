import asyncio
import contextlib
import json
import logging
import random
from datetime import datetime, timedelta
from urllib.parse import urlencode
from uuid import uuid4

from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError
from websockets.asyncio.client import connect

from app.config import get_settings
from app.db import aware, make_engine, make_sessions, utcnow
from app.models import DataGap, SystemState, WorkerLease
from app.notifications import notifier_loop
from app.services import EventBus, ingest, set_state

log = logging.getLogger(__name__)


def acquire_lease(sessions, owner: str, seconds: int) -> bool:
    now = utcnow()
    with sessions.begin() as session:
        result = session.execute(
            update(WorkerLease)
            .where(
                WorkerLease.key == "whale_alert",
                or_(WorkerLease.owner == owner, WorkerLease.expires_at <= now),
            )
            .values(owner=owner, expires_at=now + timedelta(seconds=seconds))
        )
        if result.rowcount:
            return True
        if session.get(WorkerLease, "whale_alert"):
            return False
        try:
            with session.begin_nested():
                session.add(
                    WorkerLease(
                        key="whale_alert", owner=owner, expires_at=now + timedelta(seconds=seconds)
                    )
                )
                session.flush()
            return True
        except IntegrityError:
            return False


def checkpoint(sessions, key: str) -> dict:
    with sessions() as session:
        item = session.get(SystemState, key)
        return dict(item.value) if item else {}


def record_reconnect(sessions, outage_start: datetime | None, replay_seconds: int):
    now = utcnow()
    with sessions.begin() as session:
        if outage_start and now - aware(outage_start) > timedelta(seconds=replay_seconds):
            session.add(
                DataGap(
                    start=aware(outage_start),
                    end=now - timedelta(seconds=replay_seconds),
                    reason="Outage exceeded provider replay window; history may be incomplete",
                )
            )


def subscription(settings) -> dict:
    return {
        "type": "subscribe_alerts",
        "id": "cwm-primary-v1",
        "min_value_usd": settings.whale_alert_min_usd,
        "symbols": settings.symbols,
        "tx_types": ["transfer", "mint", "burn"],
    }


async def collect(sessions, settings, bus):
    prior = await asyncio.to_thread(checkpoint, sessions, "collector_checkpoint")
    previous = prior.get("disconnected_at") or prior.get("last_connected_at")
    outage_start = datetime.fromisoformat(previous) if previous else None
    delay = 2
    while True:
        key = settings.whale_alert_api_key.get_secret_value()
        if not key:
            await asyncio.to_thread(
                set_state,
                sessions,
                "collector",
                {
                    "status": "waiting_configuration",
                    "message": "Set WHALE_ALERT_API_KEY to start real-data collection",
                },
            )
            await asyncio.sleep(20)
            continue
        try:
            await asyncio.to_thread(set_state, sessions, "collector", {"status": "connecting"})
            url = "wss://leviathan.whale-alert.io/ws?" + urlencode({"api_key": key})
            async with connect(
                url,
                ping_interval=20,
                ping_timeout=20,
                open_timeout=15,
                max_size=8 * 1024 * 1024,
                max_queue=16,
            ) as websocket:
                await websocket.send(json.dumps(subscription(settings)))
                await asyncio.to_thread(set_state, sessions, "collector", {"status": "subscribing"})
                confirmed = False
                while True:
                    try:
                        message = await asyncio.wait_for(websocket.recv(), timeout=20)
                    except TimeoutError:
                        if not confirmed:
                            raise TimeoutError("Subscription acknowledgement timed out") from None
                        await asyncio.to_thread(
                            set_state, sessions, "collector", {"status": "connected"}
                        )
                        await asyncio.to_thread(
                            set_state,
                            sessions,
                            "collector_checkpoint",
                            {"last_connected_at": utcnow().isoformat()},
                        )
                        continue
                    data = json.loads(message, parse_float=str)
                    if not isinstance(data, dict):
                        raise ValueError("Unexpected provider message")
                    kind = data.get("type", "")
                    if kind == "error":
                        # No raw message logging: some providers echo credentials in errors.
                        await asyncio.to_thread(
                            set_state,
                            sessions,
                            "collector",
                            {
                                "status": "provider_error",
                                "message": "Provider rejected the request; check subscription key, limits and plan",
                            },
                        )
                        raise RuntimeError("Provider error")
                    if kind == "subscribed_alerts" and data.get("id") != "cwm-primary-v1":
                        await asyncio.to_thread(
                            set_state,
                            sessions,
                            "collector",
                            {
                                "status": "provider_error",
                                "message": "Provider subscription acknowledgement did not match this collector",
                            },
                        )
                        raise RuntimeError("Unexpected subscription id")
                    if kind in {"alert", "subscribed_alerts"}:
                        if not confirmed:
                            await asyncio.to_thread(
                                record_reconnect, sessions, outage_start, settings.replay_window_seconds
                            )
                            confirmed, outage_start, delay = True, None, 2
                        await asyncio.to_thread(
                            set_state, sessions, "collector", {"status": "connected"}
                        )
                        await asyncio.to_thread(
                            set_state,
                            sessions,
                            "collector_checkpoint",
                            {"last_connected_at": utcnow().isoformat()},
                        )
                    if kind == "alert":
                        await asyncio.to_thread(ingest, sessions, settings, data, bus)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if outage_start is None:
                outage_start = utcnow()
            log.warning("Collector disconnected (%s); reconnect scheduled", type(exc).__name__)
            await asyncio.to_thread(
                set_state,
                sessions,
                "collector",
                {
                    "status": "reconnecting",
                    "error_type": type(exc).__name__,
                    "disconnected_at": outage_start.isoformat(),
                },
            )
            await asyncio.to_thread(
                set_state,
                sessions,
                "collector_checkpoint",
                {"disconnected_at": outage_start.isoformat()},
            )
            await asyncio.sleep(delay + random.uniform(0, 1))
            delay = min(60, delay * 2)


async def collector_leader_loop(sessions, settings, bus):
    owner = str(uuid4())
    while True:
        try:
            if not await asyncio.to_thread(
                acquire_lease, sessions, owner, settings.worker_lease_seconds
            ):
                await asyncio.sleep(10)
                continue
            task = asyncio.create_task(collect(sessions, settings, bus))
            try:
                while True:
                    done, _ = await asyncio.wait({task}, timeout=10)
                    if done:
                        await task
                        break
                    if not await asyncio.to_thread(
                        acquire_lease, sessions, owner, settings.worker_lease_seconds
                    ):
                        log.warning("Collector leadership lost; closing source connection")
                        break
            finally:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.error("Collector supervisor failed (%s)", type(exc).__name__)
            await asyncio.sleep(5)


async def main():
    settings = get_settings()
    engine = make_engine(settings.database_url)
    sessions = make_sessions(engine)
    bus = EventBus(settings.redis_url)
    try:
        await asyncio.gather(
            collector_leader_loop(sessions, settings, bus), notifier_loop(sessions, settings)
        )
    finally:
        bus.client.close()
        engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("websockets").setLevel(logging.WARNING)
    asyncio.run(main())
