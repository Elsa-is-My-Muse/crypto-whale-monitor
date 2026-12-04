import asyncio
import hmac
import json
import logging
import time
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

import redis.asyncio as async_redis
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError

from app.config import Settings, get_settings
from app.db import aware, make_engine, make_sessions, utcnow
from app.domain import EXCHANGES, address_key, chain_name
from app.models import (
    AddressLabel,
    DataGap,
    Movement,
    Outbox,
    RejectedEvent,
    Rule,
    SystemState,
    Transaction,
    WatchAddress,
)
from app.schemas import LabelInput, RuleInput, WatchInput
from app.services import tx_dict

log = logging.getLogger(__name__)
security = HTTPBearer(auto_error=False)


def record_dict(item, fields):
    result = {}
    for field in fields:
        value = getattr(item, field)
        result[field] = (
            str(value)
            if isinstance(value, Decimal)
            else aware(value).isoformat()
            if isinstance(value, datetime)
            else value
        )
    return result


RULE_FIELDS = (
    "id",
    "name",
    "enabled",
    "notify",
    "min_usd",
    "min_amount",
    "symbols",
    "tx_types",
    "flows",
    "exchanges",
    "min_score",
    "include_internal",
)
WATCH_FIELDS = (
    "id",
    "blockchain",
    "address",
    "label",
    "enabled",
    "notify",
    "dormant_days",
    "created_at",
)


def create_app(settings: Settings | None = None, engine=None) -> FastAPI:
    settings = settings or get_settings()
    engine = engine or make_engine(settings.database_url)
    sessions = make_sessions(engine)
    api = FastAPI(
        title="Crypto Whale Monitor",
        version="0.2.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    api.state.sessions = sessions
    api.state.settings = settings

    def authorize(credentials: HTTPAuthorizationCredentials | None = Depends(security)):
        expected = settings.admin_api_token.get_secret_value()
        if len(expected) < 24:
            raise HTTPException(
                503, "Set ADMIN_API_TOKEN to a random secret with at least 24 characters"
            )
        if credentials is None or not hmac.compare_digest(
            credentials.credentials.encode(), expected.encode()
        ):
            raise HTTPException(401, "Invalid API access token", headers={"WWW-Authenticate": "Bearer"})

    def database():
        with sessions() as session:
            yield session

    protected = [Depends(authorize)]

    @api.get("/health/live", include_in_schema=False)
    def live():
        return {"status": "ok"}

    @api.get("/health/ready", include_in_schema=False)
    def ready():
        try:
            with sessions() as session:
                session.execute(select(SystemState.key).limit(1))
            return {"status": "ready"}
        except Exception as exc:
            raise HTTPException(503, "Database or migrations unavailable") from exc

    @api.get("/api/system/status", dependencies=protected)
    def status(session=Depends(database)):
        states = {
            s.key: {**s.value, "updated_at": aware(s.updated_at).isoformat()}
            for s in session.scalars(select(SystemState))
            if s.key != "seeded"
        }
        collector = states.get("collector", {})
        if collector.get("updated_at"):
            collector["heartbeat_stale"] = (
                utcnow() - datetime.fromisoformat(collector["updated_at"])
            ).total_seconds() > 90
        return {
            "collector": collector or {"status": "not_started"},
            "states": states,
            "api_key_configured": bool(settings.whale_alert_api_key.get_secret_value()),
            "telegram_enabled": settings.telegram_enabled,
            "telegram_configured": bool(
                settings.telegram_bot_token.get_secret_value() and settings.telegram_chat_id
            ),
            "collection": {
                "source": "Whale Alert official WebSocket",
                "symbols": [s.upper() for s in settings.symbols],
                "min_value_usd": settings.whale_alert_min_usd,
                "hourly_alert_limit": settings.whale_alert_hourly_limit,
                "replay_window_seconds": settings.replay_window_seconds,
                "coverage": "Subscription-filtered alerts; not a complete blockchain ledger",
            },
            "gaps": [
                record_dict(g, ("id", "start", "end", "reason"))
                for g in session.scalars(select(DataGap).order_by(DataGap.end.desc()).limit(10))
            ],
            "rejected_events": session.scalar(select(func.count()).select_from(RejectedEvent)),
            "score_model": "heuristic-v1; uncalibrated attention priority",
        }

    @api.get("/api/transactions", dependencies=protected)
    def transactions(
        symbol: str | None = None,
        tx_type: str | None = None,
        flow: str | None = None,
        min_usd: Decimal = Query(0, ge=0),
        min_amount: Decimal = Query(0, ge=0),
        since: datetime | None = None,
        until: datetime | None = None,
        stablecoin: bool = False,
        min_score: int = Query(0, ge=0, le=100),
        page: int = Query(1, ge=1, le=100000),
        page_size: int = Query(30, ge=1, le=100),
        session=Depends(database),
    ):
        query = select(Transaction).where(
            Transaction.value_usd >= min_usd,
            Transaction.amount >= min_amount,
            Transaction.attention_score >= min_score,
        )
        if symbol:
            query = query.where(Transaction.symbol == symbol.upper())
        if tx_type:
            query = query.where(Transaction.tx_type == tx_type)
        if flow:
            query = query.where(Transaction.flow == flow)
        if since:
            query = query.where(Transaction.timestamp >= aware(since))
        if until:
            query = query.where(Transaction.timestamp <= aware(until))
        if stablecoin:
            query = query.where(Transaction.symbol.in_(["USDT", "USDC"]))
        total = session.scalar(select(func.count()).select_from(query.subquery()))
        rows = list(
            session.scalars(
                query.order_by(Transaction.timestamp.desc(), Transaction.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        by_id = defaultdict(list)
        if rows:
            for movement in session.scalars(
                select(Movement).where(Movement.transaction_id.in_([r.id for r in rows]))
            ):
                by_id[movement.transaction_id].append(movement)
        return {
            "items": [tx_dict(row, by_id[row.id]) for row in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @api.get("/api/transactions/{tx_id}", dependencies=protected)
    def transaction(tx_id: str, session=Depends(database)):
        row = session.get(Transaction, tx_id)
        if not row:
            raise HTTPException(404, "Transaction not found")
        moves = list(session.scalars(select(Movement).where(Movement.transaction_id == tx_id)))
        return tx_dict(row, moves)

    @api.get("/api/analytics/overview", dependencies=protected)
    def overview(hours: int = Query(24, ge=1, le=2160), session=Depends(database)):
        since = utcnow() - timedelta(hours=hours)
        count, value, internal, high = session.execute(
            select(
                func.count(Transaction.id),
                func.coalesce(func.sum(Transaction.value_usd), 0),
                func.sum(case((Transaction.flow == "internal", 1), else_=0)),
                func.sum(case((Transaction.attention_score >= 60, 1), else_=0)),
            ).where(Transaction.timestamp >= since)
        ).one()
        symbols = session.execute(
            select(Transaction.symbol, func.count(Transaction.id), func.sum(Transaction.value_usd))
            .where(Transaction.timestamp >= since)
            .group_by(Transaction.symbol)
        ).all()
        notifications = dict(
            session.execute(select(Outbox.status, func.count(Outbox.id)).group_by(Outbox.status)).all()
        )
        return {
            "hours": hours,
            "transactions": count,
            "value_usd": str(value),
            "internal_transactions": internal or 0,
            "high_attention": high or 0,
            "assets": [{"symbol": s, "count": n, "value_usd": str(v)} for s, n, v in symbols],
            "notifications": notifications,
        }

    @api.get("/api/analytics/flows", dependencies=protected)
    def flows(
        hours: int = Query(24, ge=1, le=2160), symbol: str | None = None, session=Depends(database)
    ):
        query = select(Transaction).where(
            Transaction.timestamp >= utcnow() - timedelta(hours=hours),
            Transaction.tx_type == "transfer",
            Transaction.flow != "internal",
        )
        if symbol:
            query = query.where(Transaction.symbol == symbol.upper())
        totals = {
            ex: {"exchange": ex, "inflow_usd": Decimal(0), "outflow_usd": Decimal(0), "count": 0}
            for ex in EXCHANGES
        }
        series, assets = {}, {}
        for tx in session.scalars(query.execution_options(yield_per=1000)):
            bucket = aware(tx.timestamp).replace(minute=0, second=0, microsecond=0).isoformat()
            for exchange, direction in ((tx.to_exchange, "inflow"), (tx.from_exchange, "outflow")):
                if exchange not in totals:
                    continue
                totals[exchange][direction + "_usd"] += tx.value_usd
                totals[exchange]["count"] += 1
                key = (bucket, exchange)
                point = series.setdefault(
                    key,
                    {
                        "timestamp": bucket,
                        "exchange": exchange,
                        "inflow_usd": Decimal(0),
                        "outflow_usd": Decimal(0),
                    },
                )
                point[direction + "_usd"] += tx.value_usd
                asset = assets.setdefault(
                    (exchange, tx.symbol),
                    {
                        "exchange": exchange,
                        "symbol": tx.symbol,
                        "inflow": Decimal(0),
                        "outflow": Decimal(0),
                    },
                )
                asset[direction] += tx.amount

        def strings(row):
            return {k: str(v) if isinstance(v, Decimal) else v for k, v in row.items()}

        return {
            "hours": hours,
            "exchanges": [
                strings({**v, "net_usd": v["inflow_usd"] - v["outflow_usd"]}) for v in totals.values()
            ],
            "series": [strings(series[k]) for k in sorted(series)],
            "assets": [strings(v) for v in assets.values()],
            "method": "Observed transfers only; same-exchange internal movements excluded; exchange-to-exchange transfers count on both sides",
        }

    @api.get("/api/analytics/stablecoins", dependencies=protected)
    def stablecoins(hours: int = Query(24, ge=1, le=2160), session=Depends(database)):
        rows = session.execute(
            select(
                Transaction.symbol,
                Transaction.blockchain,
                Transaction.tx_type,
                func.count(Transaction.id),
                func.sum(Transaction.amount),
                func.sum(Transaction.value_usd),
            )
            .where(
                Transaction.symbol.in_(["USDT", "USDC"]),
                Transaction.timestamp >= utcnow() - timedelta(hours=hours),
            )
            .group_by(Transaction.symbol, Transaction.blockchain, Transaction.tx_type)
        ).all()
        return {
            "hours": hours,
            "by_chain": [
                {
                    "symbol": s,
                    "blockchain": c,
                    "type": t,
                    "count": n,
                    "amount": str(a),
                    "value_usd": str(v),
                }
                for s, c, t, n, a, v in rows
            ],
            "coverage": "Observed alerts only. Mint/burn across chains is not proof of a bridge or a change in global circulating supply.",
        }

    @api.get("/api/rules", dependencies=protected)
    def rules(session=Depends(database)):
        return [
            record_dict(r, RULE_FIELDS) for r in session.scalars(select(Rule).order_by(Rule.created_at))
        ]

    @api.post("/api/rules", dependencies=protected, status_code=201)
    def create_rule(data: RuleInput, session=Depends(database)):
        item = Rule(**data.model_dump())
        session.add(item)
        session.commit()
        return record_dict(item, RULE_FIELDS)

    @api.put("/api/rules/{rule_id}", dependencies=protected)
    def update_rule(rule_id: str, data: RuleInput, session=Depends(database)):
        item = session.get(Rule, rule_id)
        if not item:
            raise HTTPException(404, "Rule not found")
        for key, value in data.model_dump().items():
            setattr(item, key, value)
        session.commit()
        return record_dict(item, RULE_FIELDS)

    @api.delete("/api/rules/{rule_id}", dependencies=protected, status_code=204)
    def delete_rule(rule_id: str, session=Depends(database)):
        item = session.get(Rule, rule_id)
        if not item:
            raise HTTPException(404, "Rule not found")
        session.delete(item)
        session.commit()

    @api.get("/api/watchlist", dependencies=protected)
    def watchlist(session=Depends(database)):
        return [
            record_dict(w, WATCH_FIELDS)
            for w in session.scalars(select(WatchAddress).order_by(WatchAddress.created_at))
        ]

    @api.post("/api/watchlist", dependencies=protected, status_code=201)
    def create_watch(data: WatchInput, session=Depends(database)):
        values = data.model_dump()
        values["blockchain"] = chain_name(values["blockchain"])
        item = WatchAddress(**values, address_key=address_key(values["blockchain"], values["address"]))
        session.add(item)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(409, "Address already watched on this chain") from exc
        return record_dict(item, WATCH_FIELDS)

    @api.put("/api/watchlist/{watch_id}", dependencies=protected)
    def update_watch(watch_id: str, data: WatchInput, session=Depends(database)):
        item = session.get(WatchAddress, watch_id)
        if not item:
            raise HTTPException(404, "Watch address not found")
        values = data.model_dump()
        values["blockchain"] = chain_name(values["blockchain"])
        values["address_key"] = address_key(values["blockchain"], values["address"])
        for key, value in values.items():
            setattr(item, key, value)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(409, "Address already watched on this chain") from exc
        return record_dict(item, WATCH_FIELDS)

    @api.delete("/api/watchlist/{watch_id}", dependencies=protected, status_code=204)
    def delete_watch(watch_id: str, session=Depends(database)):
        item = session.get(WatchAddress, watch_id)
        if not item:
            raise HTTPException(404, "Watch address not found")
        session.delete(item)
        session.commit()

    @api.get("/api/watchlist/{watch_id}/history", dependencies=protected)
    def watch_history(watch_id: str, session=Depends(database)):
        watch = session.get(WatchAddress, watch_id)
        if not watch:
            raise HTTPException(404, "Watch address not found")
        predicate = (Movement.blockchain == watch.blockchain, Movement.address_key == watch.address_key)
        rows = session.execute(
            select(Transaction, Movement)
            .join(Movement, Movement.transaction_id == Transaction.id)
            .where(*predicate)
            .order_by(Transaction.timestamp.desc())
            .limit(500)
        ).all()
        portfolio, ids = {}, set()
        history = []
        for tx, move in rows:
            asset = portfolio.setdefault(
                tx.symbol,
                {
                    "symbol": tx.symbol,
                    "observed_in": Decimal(0),
                    "observed_out": Decimal(0),
                    "reported_balance": None,
                    "balance_at": None,
                },
            )
            asset["observed_in" if move.side == "out" else "observed_out"] += move.amount
            if asset["reported_balance"] is None and move.balance is not None:
                asset["reported_balance"] = str(move.balance)
                asset["balance_at"] = aware(tx.timestamp).isoformat()
            if tx.id not in ids:
                history.append(tx_dict(tx))
                ids.add(tx.id)
        for asset in portfolio.values():
            asset["observed_delta"] = str(asset["observed_in"] - asset["observed_out"])
            asset["observed_in"], asset["observed_out"] = (
                str(asset["observed_in"]),
                str(asset["observed_out"]),
            )
        return {
            "watch": record_dict(watch, WATCH_FIELDS),
            "assets": list(portfolio.values()),
            "transactions": history,
            "movement_limit": 500,
            "coverage": "Collected alerts only; reported balance is a timestamped provider observation, not a live balance",
        }

    @api.get("/api/watchlist/{watch_id}/graph", dependencies=protected)
    def watch_graph(watch_id: str, session=Depends(database)):
        watch = session.get(WatchAddress, watch_id)
        if not watch:
            raise HTTPException(404, "Watch address not found")
        tx_ids = list(
            session.scalars(
                select(Transaction.id)
                .where(
                    Transaction.id.in_(
                        select(Movement.transaction_id).where(
                            Movement.blockchain == watch.blockchain,
                            Movement.address_key == watch.address_key,
                        )
                    )
                )
                .order_by(Transaction.timestamp.desc())
                .limit(30)
            )
        )
        nodes, links = {}, []
        truncated = False
        for tx_id in tx_ids:
            tx = session.get(Transaction, tx_id)
            tx_node = "tx:" + tx_id
            nodes[tx_node] = {"id": tx_node, "name": tx.tx_hash[:12], "category": 1, "symbolSize": 18}
            moves = list(
                session.scalars(select(Movement).where(Movement.transaction_id == tx_id).limit(51))
            )
            if len(moves) > 50:
                truncated = True
            for move in moves[:50]:
                node_id = tx.blockchain + ":" + move.address_key
                nodes[node_id] = {
                    "id": node_id,
                    "name": move.address[:12],
                    "category": 0,
                    "symbolSize": 28,
                }
                links.append(
                    {
                        "source": node_id if move.side == "in" else tx_node,
                        "target": tx_node if move.side == "in" else node_id,
                        "value": str(move.amount),
                        "symbol": tx.symbol,
                    }
                )
        return {
            "nodes": list(nodes.values()),
            "links": links,
            "truncated": truncated,
            "method": "Address ? transaction ? address; no assumed pairwise attribution for multi-input transactions",
        }

    @api.get("/api/labels", dependencies=protected)
    def labels(session=Depends(database)):
        return [
            record_dict(label, ("id", "blockchain", "address", "owner", "exchange"))
            for label in session.scalars(select(AddressLabel))
        ]

    @api.post("/api/labels", dependencies=protected, status_code=201)
    def create_label(data: LabelInput, session=Depends(database)):
        values = data.model_dump()
        values["blockchain"] = chain_name(values["blockchain"])
        key = address_key(values["blockchain"], values["address"])
        item = session.scalar(
            select(AddressLabel).where(
                AddressLabel.blockchain == values["blockchain"], AddressLabel.address_key == key
            )
        )
        if item:
            for field, value in values.items():
                setattr(item, field, value)
        else:
            item = AddressLabel(**values, address_key=key)
            session.add(item)
        session.commit()
        return record_dict(item, ("id", "blockchain", "address", "owner", "exchange"))

    @api.delete("/api/labels/{label_id}", dependencies=protected, status_code=204)
    def delete_label(label_id: str, session=Depends(database)):
        item = session.get(AddressLabel, label_id)
        if not item:
            raise HTTPException(404, "Label not found")
        session.delete(item)
        session.commit()

    @api.get("/api/notifications", dependencies=protected)
    def notifications(
        status: str | None = None,
        page: int = Query(1, ge=1, le=100000),
        page_size: int = Query(30, ge=1, le=100),
        session=Depends(database),
    ):
        query = select(Outbox)
        if status:
            query = query.where(Outbox.status == status)
        total = session.scalar(select(func.count()).select_from(query.subquery()))
        rows = list(
            session.scalars(
                query.order_by(Outbox.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
            )
        )
        return {
            "total": total,
            "items": [
                record_dict(
                    row,
                    (
                        "id",
                        "transaction_id",
                        "status",
                        "attempts",
                        "available_at",
                        "last_error",
                        "message_id",
                        "created_at",
                        "sent_at",
                    ),
                )
                for row in rows
            ],
        }

    @api.post("/api/notifications/{notification_id}/retry", dependencies=protected)
    def retry_notification(notification_id: str, session=Depends(database)):
        row = session.get(Outbox, notification_id)
        if not row:
            raise HTTPException(404, "Notification not found")
        if row.status != "dead":
            raise HTTPException(409, "Only dead-letter notifications can be retried")
        row.status, row.attempts, row.last_error = "pending", 0, None
        row.available_at, row.locked_until, row.lease_token = utcnow(), None, None
        session.commit()
        return {"status": "pending"}

    @api.get("/api/events", dependencies=protected)
    async def events(request: Request):
        async def stream():
            client = async_redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=2)
            pubsub = client.pubsub()
            try:
                await pubsub.subscribe("cwm:transactions")
                yield "event: connected\ndata: {}\n\n"
                last_heartbeat = time.monotonic()
                while not await request.is_disconnected():
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
                    if message:
                        data = (
                            message["data"].decode()
                            if isinstance(message["data"], bytes)
                            else message["data"]
                        )
                        yield "event: transaction\ndata: " + json.dumps({"id": data}) + "\n\n"
                    if time.monotonic() - last_heartbeat > 15:
                        yield ": heartbeat\n\n"
                        last_heartbeat = time.monotonic()
                    await asyncio.sleep(0.05)
            except Exception:
                yield 'event: degraded\ndata: {"polling":true}\n\n'
            finally:
                await pubsub.aclose()
                await client.aclose()

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return api


app = create_app()
