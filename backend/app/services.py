import logging
from datetime import timedelta
from decimal import Decimal

import redis
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db import aware, utcnow
from app.domain import address_key, attention_score, explorer_url, matches, normalize, scrub
from app.models import (
    AddressLabel,
    Movement,
    Outbox,
    RejectedEvent,
    Rule,
    SystemState,
    Transaction,
    WatchAddress,
)

log = logging.getLogger(__name__)


class EventBus:
    def __init__(self, url: str):
        self.client = redis.Redis.from_url(
            url, socket_connect_timeout=0.3, socket_timeout=0.3, decode_responses=True
        )

    def publish(self, transaction_id: str):
        try:
            self.client.publish("cwm:transactions", transaction_id)
        except redis.RedisError:
            log.warning("Redis unavailable; dashboard polling remains active")


def set_state(sessions, key: str, value: dict):
    with sessions.begin() as session:
        item = session.get(SystemState, key)
        if item:
            item.value = value
            item.updated_at = utcnow()
        else:
            session.add(SystemState(key=key, value=value))


def seed_rules(sessions):
    defaults = [
        ("00000000-0000-0000-0000-000000000001", "USD >= 1,000,000", None, "1000000", None),
        ("00000000-0000-0000-0000-000000000002", "BTC >= 100", "BTC", None, "100"),
        ("00000000-0000-0000-0000-000000000003", "ETH >= 1,000", "ETH", None, "1000"),
        ("00000000-0000-0000-0000-000000000004", "USDT >= 5,000,000", "USDT", None, "5000000"),
    ]
    with sessions.begin() as session:
        # Seed only an empty installation: deleting defaults must stay deleted.
        if session.scalar(select(func.count()).select_from(Rule)):
            return
        marker = session.get(SystemState, "seeded")
        if marker:
            return
        for rule_id, name, symbol, usd, amount in defaults:
            session.add(
                Rule(
                    id=rule_id,
                    name=name,
                    symbols=[symbol] if symbol else [],
                    min_usd=Decimal(usd) if usd else None,
                    min_amount=Decimal(amount) if amount else None,
                )
            )
        session.add(SystemState(key="seeded", value={"version": 1}))


def tx_dict(tx: Transaction, movements=()) -> dict:
    return {
        "id": tx.id,
        "source": tx.source,
        "blockchain": tx.blockchain,
        "tx_hash": tx.tx_hash,
        "timestamp": aware(tx.timestamp).isoformat(),
        "received_at": aware(tx.received_at).isoformat(),
        "symbol": tx.symbol,
        "tx_type": tx.tx_type,
        "amount": str(tx.amount),
        "value_usd": str(tx.value_usd),
        "from_owner": tx.from_owner,
        "to_owner": tx.to_owner,
        "from_exchange": tx.from_exchange,
        "to_exchange": tx.to_exchange,
        "flow": tx.flow,
        "stablecoin_event": tx.stablecoin_event,
        "attention_score": tx.attention_score,
        "score_details": tx.score_details,
        "explorer_url": explorer_url(tx.blockchain, tx.tx_hash),
        "addresses": [
            {
                "address": m.address,
                "side": m.side,
                "amount": str(m.amount),
                "balance": str(m.balance) if m.balance is not None else None,
                "owner": m.owner,
            }
            for m in movements
        ],
    }


def ingest(sessions, settings, raw: dict, bus=None) -> list[str]:
    with sessions() as session:
        labels = {
            (label.blockchain, label.address_key): (label.owner, label.exchange)
            for label in session.scalars(select(AddressLabel))
        }
    try:
        parsed = normalize(raw, labels)
    except (ValueError, TypeError, AttributeError) as exc:
        with sessions.begin() as session:
            session.add(RejectedEvent(reason=str(exc)[:300], raw=scrub(raw)))
        return []
    inserted = []
    with sessions.begin() as session:
        rules = list(session.scalars(select(Rule).where(Rule.enabled.is_(True))))
        watches = list(session.scalars(select(WatchAddress).where(WatchAddress.enabled.is_(True))))
        for event in parsed:
            if session.scalar(select(Transaction.id).where(Transaction.event_key == event.event_key)):
                continue
            keys = {m["address_key"] for m in event.movements}
            observed = [w for w in watches if w.blockchain == event.blockchain and w.address_key in keys]
            dormant = False
            for watch in observed:
                last_seen = session.scalar(
                    select(func.max(Transaction.timestamp))
                    .join(Movement, Movement.transaction_id == Transaction.id)
                    .where(
                        Movement.blockchain == watch.blockchain,
                        Movement.address_key == watch.address_key,
                        Transaction.timestamp < event.timestamp,
                    )
                )
                if last_seen and event.timestamp - aware(last_seen) >= timedelta(
                    days=watch.dormant_days
                ):
                    dormant = True
            # Only earlier observations enter the score: replay order cannot use future data.
            values = [
                float(v)
                for v in session.scalars(
                    select(Transaction.value_usd)
                    .where(Transaction.symbol == event.symbol, Transaction.timestamp < event.timestamp)
                    .order_by(Transaction.timestamp.desc())
                    .limit(1000)
                )
            ]
            score, details = attention_score(event, values, dormant)
            matched = [rule for rule in rules if matches(rule, event, score)]
            try:
                with session.begin_nested():
                    tx = Transaction(
                        event_key=event.event_key,
                        blockchain=event.blockchain,
                        tx_hash=event.tx_hash,
                        timestamp=event.timestamp,
                        symbol=event.symbol,
                        tx_type=event.tx_type,
                        amount=event.amount,
                        value_usd=event.value_usd,
                        from_owner=event.from_owner,
                        to_owner=event.to_owner,
                        from_exchange=event.from_exchange,
                        to_exchange=event.to_exchange,
                        flow=event.flow,
                        stablecoin_event=event.stablecoin_event,
                        attention_score=score,
                        score_details=details,
                        raw=scrub(raw),
                    )
                    session.add(tx)
                    session.flush()
                    movements = []
                    for move in event.movements:
                        item = Movement(
                            transaction_id=tx.id,
                            blockchain=event.blockchain,
                            **{k: v for k, v in move.items() if k not in {"exchange", "custom"}},
                        )
                        movements.append(item)
                        session.add(item)
                    if settings.telegram_enabled and (
                        any(r.notify for r in matched) or any(w.notify for w in observed)
                    ):
                        payload = tx_dict(tx, movements)
                        payload["matched_rules"] = [r.name for r in matched if r.notify]
                        payload["watched_addresses"] = [w.label for w in observed if w.notify]
                        session.add(Outbox(transaction_id=tx.id, payload=payload))
                    inserted.append(tx.id)
            except IntegrityError:
                # Unique event key wins when replay overlaps or another collector races.
                continue
        state = session.get(SystemState, "last_ingest")
        value = {"last_received_at": utcnow().isoformat(), "inserted": len(inserted)}
        if state:
            state.value, state.updated_at = value, utcnow()
        else:
            session.add(SystemState(key="last_ingest", value=value))
    if bus:
        for tx_id in inserted:
            bus.publish(tx_id)
    return inserted


def watch_key(blockchain: str, address: str) -> str:
    return address_key(blockchain, address)
