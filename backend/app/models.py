from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, utcnow


def uid() -> str:
    return str(uuid4())


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    event_key: Mapped[str] = mapped_column(String(64), unique=True)
    source: Mapped[str] = mapped_column(String(32), default="whale_alert")
    blockchain: Mapped[str] = mapped_column(String(32), index=True)
    tx_hash: Mapped[str] = mapped_column(String(200), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    tx_type: Mapped[str] = mapped_column(String(24))
    amount: Mapped[Decimal] = mapped_column(Numeric(40, 18))
    value_usd: Mapped[Decimal] = mapped_column(Numeric(32, 8))
    from_owner: Mapped[str] = mapped_column(String(200))
    to_owner: Mapped[str] = mapped_column(String(200))
    from_exchange: Mapped[str | None] = mapped_column(String(40))
    to_exchange: Mapped[str | None] = mapped_column(String(40))
    flow: Mapped[str] = mapped_column(String(32), index=True)
    stablecoin_event: Mapped[str | None] = mapped_column(String(40))
    attention_score: Mapped[int] = mapped_column(Integer)
    score_details: Mapped[dict] = mapped_column(JSON)
    raw: Mapped[dict] = mapped_column(JSON)
    __table_args__ = (Index("ix_transactions_asset_time", "symbol", "timestamp"),)


class Movement(Base):
    __tablename__ = "movements"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), index=True
    )
    blockchain: Mapped[str] = mapped_column(String(32))
    address: Mapped[str] = mapped_column(String(200))
    address_key: Mapped[str] = mapped_column(String(200), index=True)
    side: Mapped[str] = mapped_column(String(8))
    amount: Mapped[Decimal] = mapped_column(Numeric(40, 18))
    balance: Mapped[Decimal | None] = mapped_column(Numeric(40, 18))
    owner: Mapped[str | None] = mapped_column(String(200))
    __table_args__ = (UniqueConstraint("transaction_id", "address_key", "side"),)


class Rule(Base):
    __tablename__ = "rules"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(100))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    notify: Mapped[bool] = mapped_column(Boolean, default=True)
    min_usd: Mapped[Decimal | None] = mapped_column(Numeric(32, 8))
    min_amount: Mapped[Decimal | None] = mapped_column(Numeric(40, 18))
    symbols: Mapped[list] = mapped_column(JSON, default=list)
    tx_types: Mapped[list] = mapped_column(JSON, default=list)
    flows: Mapped[list] = mapped_column(JSON, default=list)
    exchanges: Mapped[list] = mapped_column(JSON, default=list)
    min_score: Mapped[int] = mapped_column(Integer, default=0)
    include_internal: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WatchAddress(Base):
    __tablename__ = "watch_addresses"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    blockchain: Mapped[str] = mapped_column(String(32))
    address: Mapped[str] = mapped_column(String(200))
    address_key: Mapped[str] = mapped_column(String(200))
    label: Mapped[str] = mapped_column(String(100))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    notify: Mapped[bool] = mapped_column(Boolean, default=True)
    dormant_days: Mapped[int] = mapped_column(Integer, default=180)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("blockchain", "address_key"),)


class AddressLabel(Base):
    __tablename__ = "address_labels"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    blockchain: Mapped[str] = mapped_column(String(32))
    address: Mapped[str] = mapped_column(String(200))
    address_key: Mapped[str] = mapped_column(String(200))
    owner: Mapped[str] = mapped_column(String(100))
    exchange: Mapped[str | None] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint("blockchain", "address_key"),)


class Outbox(Base):
    __tablename__ = "notification_outbox"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"))
    channel: Mapped[str] = mapped_column(String(24), default="telegram")
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[str | None] = mapped_column(String(36))
    last_error: Mapped[str | None] = mapped_column(String(300))
    message_id: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("transaction_id", "channel"),)


class SystemState(Base):
    __tablename__ = "system_state"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkerLease(Base):
    __tablename__ = "worker_leases"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    owner: Mapped[str] = mapped_column(String(36))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DataGap(Base):
    __tablename__ = "data_gaps"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(String(200))


class RejectedEvent(Base):
    __tablename__ = "rejected_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reason: Mapped[str] = mapped_column(String(300))
    raw: Mapped[dict] = mapped_column(JSON)
