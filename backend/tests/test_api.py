from sqlalchemy import select

from app.models import Outbox
from app.services import ingest


def test_authentication_and_health(client):
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200
    assert client.get("/api/transactions", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/api/transactions?token=leak", headers={"Authorization": ""}).status_code == 401


def test_invalid_rule_threshold(client):
    response = client.post("/api/rules", json={"name": "ambiguous", "min_amount": "100"})
    assert response.status_code == 422
    response = client.post("/api/rules", json={"name": "btc", "min_amount": "100", "symbols": ["btc"]})
    assert response.status_code == 201
    assert response.json()["symbols"] == ["BTC"]
    rule = response.json()
    rule_id = rule.pop("id")
    rule["enabled"] = False
    assert client.put("/api/rules/" + rule_id, json=rule).status_code == 200
    assert client.delete("/api/rules/" + rule_id).status_code == 204


def test_ingest_filter_details_and_analytics(client, sessions, settings, alert):
    ids = ingest(sessions, settings, alert)
    items = client.get("/api/transactions?symbol=ETH&min_usd=1000000").json()
    assert items["total"] == 1
    assert items["items"][0]["id"] == ids[0]
    assert len(items["items"][0]["addresses"]) == 2
    assert client.get("/api/transactions?symbol=BTC").json()["total"] == 0
    detail = client.get("/api/transactions/" + ids[0]).json()
    assert detail["explorer_url"].startswith("https://etherscan.io/tx/")
    overview = client.get("/api/analytics/overview").json()
    assert overview["transactions"] == 1
    flows = client.get("/api/analytics/flows").json()
    binance = next(item for item in flows["exchanges"] if item["exchange"] == "Binance")
    assert float(binance["inflow_usd"]) == 5000000
    assert client.get("/api/transactions/missing").status_code == 404


def test_watch_address_history_and_graph(client, sessions, settings, alert):
    address = alert["transaction"]["sub_transactions"][0]["inputs"][0]["address"]
    response = client.post(
        "/api/watchlist",
        json={"blockchain": "ETH", "address": address.upper().replace("0X", "0x"), "label": "Holder"},
    )
    assert response.status_code == 201
    watch = response.json()
    assert watch["blockchain"] == "ethereum"
    duplicate = client.post(
        "/api/watchlist", json={"blockchain": "ethereum", "address": address, "label": "same"}
    )
    assert duplicate.status_code == 409
    ingest(sessions, settings, alert)
    history = client.get(f"/api/watchlist/{watch['id']}/history").json()
    assert history["assets"][0]["reported_balance"] is not None
    assert history["assets"][0]["observed_delta"].startswith("-2500")
    graph = client.get(f"/api/watchlist/{watch['id']}/graph").json()
    assert len(graph["nodes"]) == 3
    assert len(graph["links"]) == 2
    assert any(node["category"] == 1 for node in graph["nodes"])


def test_labels_only_change_new_transactions(client, sessions, settings, alert):
    address = alert["transaction"]["sub_transactions"][0]["outputs"][0]["address"]
    first = ingest(sessions, settings, alert)
    label = client.post(
        "/api/labels",
        json={"blockchain": "ethereum", "address": address, "owner": "Local treasury", "exchange": None},
    )
    assert label.status_code == 201
    alert["transaction"]["hash"] = "0x" + "c" * 64
    second = ingest(sessions, settings, alert)
    assert client.get("/api/transactions/" + first[0]).json()["to_owner"].lower() == "binance"
    assert client.get("/api/transactions/" + second[0]).json()["to_owner"] == "Local treasury"


def test_retry_only_dead_letters(client, sessions, settings, alert):
    ingest(sessions, settings, alert)
    with sessions.begin() as session:
        row = session.scalar(select(Outbox))
        notification_id = row.id
    assert client.post(f"/api/notifications/{notification_id}/retry").status_code == 409
    with sessions.begin() as session:
        session.get(Outbox, notification_id).status = "dead"
    assert client.post(f"/api/notifications/{notification_id}/retry").json()["status"] == "pending"


def test_status_never_returns_credentials(client, settings):
    response = client.get("/api/system/status")
    assert settings.telegram_bot_token.get_secret_value() not in response.text
    assert settings.admin_api_token.get_secret_value() not in response.text
    assert response.json()["collector"]["status"] == "not_started"
    assert client.get("/api/analytics/flows?hours=0").status_code == 422
    assert client.get("/api/transactions?page_size=1000").status_code == 422
