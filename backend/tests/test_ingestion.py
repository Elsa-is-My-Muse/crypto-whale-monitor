from copy import deepcopy
from datetime import timedelta

from sqlalchemy import func, select

from app.db import utcnow
from app.models import DataGap, Movement, Outbox, RejectedEvent, Transaction, WatchAddress
from app.services import ingest, seed_rules
from app.worker import acquire_lease, record_reconnect, subscription


def test_duplicate_replay_is_atomic_and_notifications_coalesce(sessions, settings, alert):
    first = ingest(sessions, settings, alert)
    second = ingest(sessions, settings, alert)
    assert len(first) == 1
    assert second == []
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Transaction)) == 1
        assert session.scalar(select(func.count()).select_from(Movement)) == 2
        notification = session.scalar(select(Outbox))
        assert len(notification.payload["matched_rules"]) == 2
        assert notification.transaction_id == first[0]
        assert notification.status == "pending"


def test_notification_disabled_does_not_create_outbox(sessions, settings, alert):
    settings.telegram_enabled = False
    ingest(sessions, settings, alert)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Outbox)) == 0
        assert session.scalar(select(func.count()).select_from(Transaction)) == 1


def test_internal_exchange_does_not_notify(sessions, settings, alert):
    alert["from"] = "binance"
    alert["transaction"]["sub_transactions"][0]["inputs"][0]["owner"] = "binance"
    ingest(sessions, settings, alert)
    with sessions() as session:
        assert session.scalar(select(Transaction)).flow == "internal"
        assert session.scalar(select(func.count()).select_from(Outbox)) == 0


def test_watch_only_triggers_on_matching_chain(sessions, settings, alert):
    address = alert["transaction"]["sub_transactions"][0]["inputs"][0]["address"]
    with sessions.begin() as session:
        session.add(
            WatchAddress(blockchain="bitcoin", address=address, address_key=address, label="wrong chain")
        )
        session.add(
            WatchAddress(
                blockchain="ethereum", address=address, address_key=address, label="right chain"
            )
        )
    ingest(sessions, settings, alert)
    with sessions() as session:
        assert session.scalar(select(Outbox)).payload["watched_addresses"] == ["right chain"]


def test_dormancy_requires_previous_observation(sessions, settings, alert):
    address = alert["transaction"]["sub_transactions"][0]["inputs"][0]["address"]
    with sessions.begin() as session:
        session.add(
            WatchAddress(
                blockchain="ethereum",
                address=address,
                address_key=address,
                label="early holder",
                dormant_days=30,
            )
        )
    past = deepcopy(alert)
    past["timestamp"] -= 60 * 86400
    past["transaction"]["hash"] = "0x" + "b" * 64
    ingest(sessions, settings, past)
    ids = ingest(sessions, settings, alert)
    with sessions() as session:
        tx = session.get(Transaction, ids[0])
        assert tx.score_details["observed_dormancy"] is True
        old = session.scalar(
            select(Transaction).where(Transaction.tx_hash == past["transaction"]["hash"])
        )
        assert old.score_details["observed_dormancy"] is False


def test_invalid_payload_quarantined_and_secrets_scrubbed(sessions, settings):
    assert ingest(sessions, settings, {"api_key": "do-not-store", "blockchain": "ethereum"}) == []
    with sessions() as session:
        item = session.scalar(select(RejectedEvent))
        assert item.raw["api_key"] == "[redacted]"
        assert session.scalar(select(func.count()).select_from(Transaction)) == 0


def test_seed_is_once_only(sessions):
    from app.models import Rule

    with sessions.begin() as session:
        for rule in session.scalars(select(Rule)):
            session.delete(rule)
    seed_rules(sessions)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(Rule)) == 0


def test_collector_lease_prevents_parallel_subscriptions(sessions):
    assert acquire_lease(sessions, "owner-one", 45)
    assert acquire_lease(sessions, "owner-one", 45)
    assert not acquire_lease(sessions, "owner-two", 45)
    from app.models import WorkerLease

    with sessions.begin() as session:
        session.get(WorkerLease, "whale_alert").expires_at = utcnow() - timedelta(seconds=1)
    assert acquire_lease(sessions, "owner-two", 45)


def test_reconnect_records_unrecoverable_gap(sessions):
    record_reconnect(sessions, utcnow() - timedelta(minutes=12), 300)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(DataGap)) == 1
    record_reconnect(sessions, utcnow() - timedelta(seconds=30), 300)
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(DataGap)) == 1


def test_subscription_only_uses_documented_fields(settings):
    data = subscription(settings)
    assert set(data) == {"type", "id", "min_value_usd", "symbols", "tx_types"}
    assert data["type"] == "subscribe_alerts"
    assert data["min_value_usd"] >= 100000
