from copy import deepcopy
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.domain import address_key, attention_score, exchange_for, explorer_url, matches, normalize


def test_official_nested_schema(alert):
    (event,) = normalize(alert)
    assert event.tx_hash == alert["transaction"]["hash"]
    assert event.amount == Decimal("2500")
    assert event.value_usd == Decimal("5000000")
    assert event.flow == "inflow"
    assert event.to_exchange == "Binance"
    assert len(event.movements) == 2
    assert event.movements[1]["balance"] == Decimal("10000")


def test_internal_exchange_movements(alert):
    alert["from"] = "Binance"
    alert["transaction"]["sub_transactions"][0]["inputs"][0]["owner"] = "binance"
    (event,) = normalize(alert)
    assert event.flow == "internal"
    assert event.from_exchange == event.to_exchange


def test_hack_wallet_is_not_exchange():
    assert exchange_for("Binance Hack 2026") is None
    assert exchange_for("Binance") == "Binance"
    assert exchange_for("OKEx") == "OKX"


def test_mixed_utxo_ownership_is_not_assumed(alert):
    alert["transaction"]["sub_transactions"][0]["outputs"].append(
        {"address": "0x" + "3" * 40, "amount": "1", "owner": "unknown wallet"}
    )
    (event,) = normalize(alert)
    assert event.to_owner == "Mixed / Unknown"
    assert event.to_exchange is None
    assert event.flow == "transfer"


def test_custom_labels_override_owner(alert):
    key = ("ethereum", "0x" + "2" * 40)
    (event,) = normalize(alert, {key: ("Treasury", None)})
    assert event.to_owner == "Treasury"
    assert event.to_exchange is None


def test_multi_asset_mint_and_burn_do_not_collapse(alert):
    alert["amounts"] = []
    original = alert["transaction"]["sub_transactions"][0]
    for kind in ["mint", "burn"]:
        extra = deepcopy(original)
        extra.update(symbol="USDT", transaction_type=kind, unit_price_usd="1")
        alert["transaction"]["sub_transactions"].append(extra)
    events = normalize(alert)
    assert len(events) == 3
    assert len({e.event_key for e in events}) == 3
    assert {e.stablecoin_event for e in events if e.symbol == "USDT"} == {"mint", "burn"}


def test_case_sensitive_address_networks():
    assert address_key("ethereum", "0xABCD") == "0xabcd"
    assert address_key("bitcoin", "bc1ABCD") == "bc1abcd"
    assert address_key("bitcoin", "1AbC") != address_key("bitcoin", "1abc")
    assert address_key("solana", "AbCdEf") == "AbCdEf"
    assert address_key("tron", "TXAbCd") == "TXAbCd"


def test_rules_are_and_conditions_and_internal_is_excluded(alert):
    (event,) = normalize(alert)
    rule = SimpleNamespace(
        enabled=True,
        include_internal=False,
        min_usd=Decimal("1000000"),
        min_amount=Decimal("1000"),
        symbols=["ETH"],
        tx_types=["transfer"],
        flows=["inflow"],
        exchanges=["Binance"],
        min_score=20,
    )
    assert matches(rule, event, 50)
    assert not matches(rule, event, 10)
    rule.symbols = ["BTC"]
    assert not matches(rule, event, 50)
    rule.symbols = []
    event.flow = "internal"
    assert not matches(rule, event, 50)


def test_attention_history_is_explicitly_uncalibrated(alert):
    (event,) = normalize(alert)
    score, details = attention_score(event, [10.0] * 25, dormant=True)
    assert 0 <= score <= 100
    assert details["calibrated"] is False
    assert details["history_samples"] == 25
    assert details["components"]["observed_dormancy"] == 15
    assert details["percentile"] == 1
    _, cold = attention_score(event, [], dormant=False)
    assert cold["percentile"] is None


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-1", "1e30"])
def test_bad_amounts_rejected(alert, value):
    alert["amounts"][0]["amount"] = value
    with pytest.raises(ValueError):
        normalize(alert)


def test_explorer_unknown_chain_and_safe_hash():
    assert explorer_url("newchain", "abc") is None
    assert explorer_url("ethereum", "bad?x=1").endswith("bad%3Fx%3D1")


def test_full_decimal_amount_is_used_when_summary_rounds(alert):
    alert["amounts"][0]["amount"] = "2500.12345679"
    for side in ("inputs", "outputs"):
        alert["transaction"]["sub_transactions"][0][side][0]["amount"] = "2500.123456789123456789"
    (event,) = normalize(alert)
    assert event.amount == Decimal("2500.123456789123456789")


def test_event_identity_survives_missing_address_details(alert):
    (full,) = normalize(alert)
    alert["transaction"]["sub_transactions"] = []
    (summary,) = normalize(alert)
    assert full.event_key == summary.event_key
