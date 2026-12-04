import os
from copy import deepcopy
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import Base, make_engine, make_sessions
from app.main import create_app
from app.services import seed_rules


@pytest.fixture
def settings():
    return Settings(
        _env_file=None,
        admin_api_token="test-admin-token-at-least-32-characters",
        telegram_enabled=True,
        telegram_bot_token="test-token",
        telegram_chat_id="1234",
    )


@pytest.fixture
def database(settings):
    engine = make_engine(os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    sessions = make_sessions(engine)
    seed_rules(sessions)
    yield engine, sessions
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def sessions(database):
    return database[1]


@pytest.fixture
def client(database, settings):
    with TestClient(create_app(settings, database[0])) as client:
        client.headers["Authorization"] = "Bearer " + settings.admin_api_token.get_secret_value()
        yield client


@pytest.fixture
def alert():
    return {
        "type": "alert",
        "channel_id": "test",
        "timestamp": int(datetime.now(UTC).timestamp()),
        "blockchain": "ethereum",
        "transaction_type": "transfer",
        "from": "unknown wallet",
        "to": "binance",
        "amounts": [{"symbol": "ETH", "amount": "2500", "value_usd": "5000000"}],
        "transaction": {
            "height": 12345,
            "hash": "0x" + "a" * 64,
            "sub_transactions": [
                {
                    "symbol": "ETH",
                    "transaction_type": "transfer",
                    "unit_price_usd": "2000",
                    "inputs": [
                        {
                            "address": "0x" + "1" * 40,
                            "amount": "2500",
                            "owner": "unknown wallet",
                            "balance": "5000",
                        }
                    ],
                    "outputs": [
                        {
                            "address": "0x" + "2" * 40,
                            "amount": "2500",
                            "owner": "binance",
                            "balance": "10000",
                        }
                    ],
                }
            ],
        },
    }


@pytest.fixture
def change_alert(alert):
    def change(**kwargs):
        data = deepcopy(alert)
        for key, value in kwargs.items():
            if key == "hash":
                data["transaction"]["hash"] = value
            else:
                data[key] = value
        return data

    return change
