import asyncio
import json

from pydantic import SecretStr
from sqlalchemy import func, select
from websockets.asyncio.client import connect as real_connect
from websockets.asyncio.server import serve

from app.models import Outbox, Transaction
from app.worker import collect


def test_real_websocket_handshake_and_nested_alert_ingestion(monkeypatch, sessions, settings, alert):
    settings.whale_alert_api_key = SecretStr("local-fixture-key-no-external-access")
    seen = []

    async def scenario():
        async def source(socket):
            request = json.loads(await socket.recv())
            seen.append(request)
            await socket.send(json.dumps({"type": "subscribed_alerts", "id": request["id"]}))
            await socket.send(json.dumps(alert))
            await socket.wait_closed()

        async with serve(source, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            monkeypatch.setattr(
                "app.worker.connect",
                lambda _url, **kwargs: real_connect(f"ws://127.0.0.1:{port}", **kwargs),
            )
            task = asyncio.create_task(collect(sessions, settings, None))
            try:
                for _ in range(100):
                    await asyncio.sleep(0.02)
                    with sessions() as session:
                        if session.scalar(select(func.count()).select_from(Transaction)):
                            break
                else:
                    raise AssertionError("Collector did not persist the socket alert")
            finally:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    asyncio.run(scenario())
    assert seen[0]["type"] == "subscribe_alerts"
    assert seen[0]["id"] == "cwm-primary-v1"
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Outbox)) == 1
