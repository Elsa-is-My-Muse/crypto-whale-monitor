import hashlib
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation, localcontext
from urllib.parse import quote

EXCHANGES = ("Binance", "Coinbase", "OKX", "Kraken", "Bitfinex")
STABLECOINS = {"USDT", "USDC"}
ALIASES = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "trx": "tron",
    "xrp": "ripple",
    "bsc": "binance_smart_chain",
}
EVM_CHAINS = {"ethereum", "arbitrum", "optimism", "polygon", "base", "binance_smart_chain", "avalanche"}
EXPLORERS = {
    "bitcoin": "https://mempool.space/tx/",
    "ethereum": "https://etherscan.io/tx/",
    "tron": "https://tronscan.org/#/transaction/",
    "ripple": "https://xrpscan.com/tx/",
    "arbitrum": "https://arbiscan.io/tx/",
    "optimism": "https://optimistic.etherscan.io/tx/",
    "polygon": "https://polygonscan.com/tx/",
    "base": "https://basescan.org/tx/",
    "binance_smart_chain": "https://bscscan.com/tx/",
    "solana": "https://solscan.io/tx/",
}


def chain_name(value: str) -> str:
    value = value.lower().strip()
    return ALIASES.get(value, value)


def address_key(chain: str, address: str) -> str:
    address = address.strip()
    if chain_name(chain) in EVM_CHAINS or address.lower().startswith(("bc1", "tb1")):
        return address.lower()
    return address


def decimal(value, default="0") -> Decimal:
    try:
        result = Decimal(str(value if value is not None else default))
        if not result.is_finite() or result < 0 or result >= Decimal("1e22"):
            raise ValueError("Numeric value is non-finite or outside supported range")
        return result
    except InvalidOperation as exc:
        raise ValueError("Invalid numeric value") from exc


def owner_name(value) -> str:
    if isinstance(value, dict):
        value = value.get("name") or value.get("owner") or value.get("address")
    return str(value or "Unknown Wallet")[:200]


def exchange_for(owner: str) -> str | None:
    # Exact aliases only: a 'Binance Hack' wallet is not a Binance exchange wallet.
    name = re.sub(r"[^a-z0-9]", "", owner.lower())
    for exchange in EXCHANGES:
        if name in {exchange.lower(), exchange.lower() + "hotwallet", exchange.lower() + "coldwallet"}:
            return exchange
    return "OKX" if name == "okex" else None


def explorer_url(chain: str, tx_hash: str) -> str | None:
    prefix = EXPLORERS.get(chain_name(chain))
    return prefix + quote(tx_hash, safe="") if prefix else None


def scrub(value):
    if isinstance(value, dict):
        return {
            str(k): "[redacted]"
            if any(
                s in str(k).lower() for s in ("token", "api_key", "authorization", "secret", "password")
            )
            else scrub(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


@dataclass
class ParsedEvent:
    blockchain: str
    tx_hash: str
    timestamp: datetime
    symbol: str
    tx_type: str
    amount: Decimal
    value_usd: Decimal
    from_owner: str
    to_owner: str
    from_exchange: str | None
    to_exchange: str | None
    flow: str
    stablecoin_event: str | None
    movements: list[dict] = field(default_factory=list)

    @property
    def event_key(self) -> str:
        identity = f"{self.blockchain}:{self.tx_hash}:{self.symbol}:{self.tx_type}"
        return hashlib.sha256(identity.encode()).hexdigest()


def normalize(raw: dict, labels: dict | None = None) -> list[ParsedEvent]:
    with localcontext() as context:
        context.prec = 60
        return _normalize(raw, labels)


def _normalize(raw: dict, labels: dict | None = None) -> list[ParsedEvent]:
    labels = labels or {}
    chain = chain_name(str(raw.get("blockchain", "")))
    transaction = raw.get("transaction") or raw
    if not isinstance(transaction, dict):
        raise ValueError("Invalid transaction payload")
    tx_hash = str(
        transaction.get("hash") or raw.get("hash") or raw.get("transaction_hash") or ""
    ).strip()
    if not chain or not tx_hash or len(chain) > 32 or len(tx_hash) > 200:
        raise ValueError("Missing or invalid blockchain / transaction hash")
    try:
        timestamp = datetime.fromtimestamp(
            float(raw.get("timestamp", transaction.get("timestamp"))), UTC
        )
    except (KeyError, ValueError, TypeError, OverflowError, OSError) as exc:
        raise ValueError("Missing or invalid transaction timestamp") from exc
    groups = defaultdict(list)
    summaries = defaultdict(list)
    for item in raw.get("amounts", []):
        summaries[str(item.get("symbol", "")).upper()].append(item)
    for sub in transaction.get("sub_transactions", []):
        symbol = str(sub.get("symbol", "")).upper()
        kind = str(sub.get("transaction_type", "transfer")).lower()
        if kind not in {"transfer", "mint", "burn"}:
            continue
        groups[(symbol, kind)].append(sub)
    if not groups:
        kind = raw.get("transaction_type", "transfer")
        if kind not in {"transfer", "mint", "burn"}:
            raise ValueError("Unsupported transaction type")
        for symbol in summaries:
            groups[(symbol, kind)] = []
    result = []
    for (symbol, kind), subs in groups.items():
        if not re.fullmatch(r"[A-Z0-9]{1,16}", symbol):
            raise ValueError("Invalid asset symbol")
        movements = {}
        for sub in subs:
            for side, key in (("in", "inputs"), ("out", "outputs")):
                for item in sub.get(key, []):
                    address = str(item.get("address") or "").strip()
                    if not address:
                        continue
                    if len(address) > 200:
                        raise ValueError("Address is too long")
                    canonical = address_key(chain, address)
                    custom = labels.get((chain, canonical))
                    owner = custom[0] if custom else owner_name(item.get("owner"))
                    exchange = custom[1] if custom else exchange_for(owner)
                    key_tuple = (canonical, side)
                    prior = movements.get(key_tuple)
                    amount = decimal(item.get("amount"))
                    balance = decimal(item["balance"]) if item.get("balance") is not None else None
                    if prior:
                        prior["amount"] += amount
                        if balance is not None:
                            prior["balance"] = balance
                    else:
                        movements[key_tuple] = {
                            "address": address,
                            "address_key": canonical,
                            "side": side,
                            "amount": amount,
                            "balance": balance,
                            "owner": owner,
                            "exchange": exchange,
                            "custom": bool(custom),
                        }
        records = list(movements.values())
        side_in = [m for m in records if m["side"] == "in"]
        side_out = [m for m in records if m["side"] == "out"]
        single_kind = sum(1 for s, _ in groups if s == symbol) == 1
        summary = summaries.get(symbol, []) if single_kind else []
        chosen = side_in if kind == "burn" else side_out
        amount = sum((decimal(a.get("amount")) for a in summary), Decimal(0))
        if not amount:
            amount = sum((m["amount"] for m in chosen), Decimal(0))
        exact_amount = sum((m["amount"] for m in chosen), Decimal(0))
        # Summaries may round token amounts. Prefer full decimal address values
        # only when they reconcile; otherwise retain the initiator summary so
        # Bitcoin change or unrelated movements are not counted as a transfer.
        if (
            amount
            and exact_amount
            and abs(amount - exact_amount) <= max(Decimal("0.000001"), amount * Decimal("0.00000001"))
        ):
            amount = exact_amount
        value = sum((decimal(a.get("value_usd")) for a in summary), Decimal(0))
        if not value:
            prices = [
                decimal(s.get("unit_price_usd")) for s in subs if s.get("unit_price_usd") is not None
            ]
            if prices:
                value = amount * prices[-1]
        if not amount:
            continue

        def party(side, top_key):
            names = {m["owner"] for m in side}
            exchanges = {m["exchange"] for m in side}
            # For UTXO change / mixed ownership, retain ambiguity instead of assigning
            # a whole transaction to the one recognised exchange address.
            if len(names) > 1:
                return "Mixed / Unknown", None
            if side and all(m["custom"] for m in side):
                return next(iter(names)), next(iter(exchanges)) if len(exchanges) == 1 else None
            top = owner_name(raw.get(top_key)) if len(groups) == 1 else "Unknown Wallet"
            if top.lower() not in {"unknown", "unknown wallet"}:
                return top, exchange_for(top)
            if side:
                return next(iter(names)), next(iter(exchanges)) if len(exchanges) == 1 else None
            return top, exchange_for(top)

        sender, from_exchange = party(side_in, "from")
        receiver, to_exchange = party(side_out, "to")
        if kind != "transfer":
            flow = kind
        elif from_exchange and from_exchange == to_exchange:
            flow = "internal"
        elif from_exchange and to_exchange:
            flow = "exchange_transfer"
        elif to_exchange:
            flow = "inflow"
        elif from_exchange:
            flow = "outflow"
        else:
            flow = "transfer"
        stable = None
        if symbol in STABLECOINS:
            stable = (
                kind
                if kind in {"mint", "burn"}
                else ("exchange_inflow" if flow in {"inflow", "exchange_transfer"} else "transfer")
            )
        result.append(
            ParsedEvent(
                chain,
                tx_hash,
                timestamp,
                symbol,
                kind,
                amount,
                value,
                sender,
                receiver,
                from_exchange,
                to_exchange,
                flow,
                stable,
                records,
            )
        )
    if not result:
        raise ValueError("No supported non-zero asset amounts")
    return result


def attention_score(
    event: ParsedEvent, historical_values: list[float], dormant: bool = False
) -> tuple[int, dict]:
    magnitude = min(35, max(0, round((math.log10(max(float(event.value_usd), 1)) - 4) * 10)))
    flow = 20 if event.flow in {"inflow", "exchange_transfer"} else 10 if event.flow == "outflow" else 0
    supply = 15 if event.symbol in STABLECOINS and event.tx_type in {"mint", "burn"} else 0
    activity = 15 if dormant else 0
    percentile = None
    unusual = 0
    if len(historical_values) >= 20:
        percentile = sum(value <= float(event.value_usd) for value in historical_values) / len(
            historical_values
        )
        unusual = round(15 * percentile)
    if event.flow == "internal":
        flow = 0
    components = {
        "amount": magnitude,
        "exchange_flow": flow,
        "stablecoin_supply": supply,
        "observed_dormancy": activity,
        "amount_percentile": unusual,
    }
    return min(100, sum(components.values())), {
        "model": "heuristic-v1",
        "components": components,
        "history_samples": len(historical_values),
        "percentile": percentile,
        "calibrated": False,
        "observed_dormancy": dormant,
        "meaning": "Attention priority, not market risk probability. History covers collected alerts only.",
    }


def matches(rule, event: ParsedEvent, score: int) -> bool:
    return bool(
        rule.enabled
        and (rule.include_internal or event.flow != "internal")
        and (rule.min_usd is None or event.value_usd >= rule.min_usd)
        and (rule.min_amount is None or event.amount >= rule.min_amount)
        and (not rule.symbols or event.symbol in rule.symbols)
        and (not rule.tx_types or event.tx_type in rule.tx_types)
        and (not rule.flows or event.flow in rule.flows)
        and (
            not rule.exchanges
            or event.from_exchange in rule.exchanges
            or event.to_exchange in rule.exchanges
        )
        and score >= rule.min_score
    )
