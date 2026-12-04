"""Isolated browser-test server. Synthetic fixtures only; no provider calls."""

import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import uvicorn
from app.config import Settings
from app.db import Base, make_engine, make_sessions
from app.main import create_app
from app.models import Outbox, Transaction
from app.services import ingest, seed_rules
from sqlalchemy import select


def main():
    with tempfile.TemporaryDirectory(prefix="cwm-browser-") as temp:
        settings = Settings(
            _env_file=None,
            database_url="sqlite:///" + str(Path(temp) / "test.db"),
            admin_api_token="browser-tests-access-token-only-12345",
            telegram_enabled=True,
            telegram_bot_token="fixture-no-network",
            telegram_chat_id="test",
        )
        engine = make_engine(settings.database_url)
        Base.metadata.create_all(engine)
        sessions = make_sessions(engine)
        seed_rules(sessions)
        examples = [
            (
                "BTC",
                "bitcoin",
                "2500",
                "140000000",
                "Unknown Wallet",
                "Binance",
                "transfer",
            ),
            (
                "ETH",
                "ethereum",
                "12500",
                "25000000",
                "Coinbase",
                "Unknown Wallet",
                "transfer",
            ),
            (
                "USDT",
                "tron",
                "120000000",
                "120000000",
                "Tether Treasury",
                "Binance",
                "transfer",
            ),
            (
                "USDC",
                "ethereum",
                "200000000",
                "200000000",
                "Circle Treasury",
                "Unknown Wallet",
                "mint",
            ),
            ("BTC", "bitcoin", "3000", "168000000", "Binance", "Binance", "transfer"),
            (
                "XRP",
                "ripple",
                "25000000",
                "12500000",
                "Unknown Wallet",
                "Kraken",
                "transfer",
            ),
        ]
        for index in range(24):
            symbol, chain, amount, value, sender, receiver, kind = examples[
                index % len(examples)
            ]
            timestamp = int(datetime.now(UTC).timestamp()) - index * 3100
            prefix = "0x" if chain == "ethereum" else ""
            tx_hash = prefix + format(index + 1, "064x")
            address_a = (
                "0x" + "1" * 40
                if chain == "ethereum"
                else "SyntheticSender" + str(index)
            )
            address_b = (
                "0x" + "2" * 40
                if chain == "ethereum"
                else "SyntheticReceiver" + str(index)
            )
            raw = {
                "type": "alert",
                "blockchain": chain,
                "timestamp": timestamp,
                "transaction_type": kind,
                "from": sender,
                "to": receiver,
                "amounts": [{"symbol": symbol, "amount": amount, "value_usd": value}],
                "transaction": {
                    "hash": tx_hash,
                    "sub_transactions": [
                        {
                            "symbol": symbol,
                            "transaction_type": kind,
                            "inputs": [
                                {
                                    "address": address_a,
                                    "amount": amount,
                                    "owner": sender,
                                    "balance": "500000",
                                }
                            ],
                            "outputs": [
                                {
                                    "address": address_b,
                                    "amount": amount,
                                    "owner": receiver,
                                    "balance": "750000",
                                }
                            ],
                        }
                    ],
                },
            }
            ids = ingest(sessions, settings, raw)
            with sessions.begin() as session:
                for tx_id in ids:
                    session.get(Transaction, tx_id).source = "synthetic_fixture"
                if index == 0:
                    row = session.scalar(select(Outbox))
                    row.status, row.last_error = "dead", "fixture_delivery_failure"
        try:
            uvicorn.run(
                create_app(settings, engine),
                host="127.0.0.1",
                port=int(os.environ.get("CWM_TEST_PORT", "8000")),
                log_level="warning",
                access_log=False,
            )
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
