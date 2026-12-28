from fastapi.testclient import TestClient

from sync import reconcile_api
from sync.reconcile import differences


def test_all_mismatch_types_and_threshold():
    remote = {
        "cancelledAt": "2026-01-01",
        "displayFulfillmentStatus": "UNFULFILLED",
        "currentTotalPriceSet": {"shopMoney": {"amount": "12.01", "currencyCode": "USD"}},
    }
    local = {
        "grand_total": 12,
        "currency": "USD",
        "docstatus": 0,
        "per_delivered": 0,
        "name": "DRAFT",
    }
    rows = list(differences({"1": remote, "2": remote}, {"1": local, "3": local}, 7, 48, 40))
    assert [row[0] for row in rows] == [
        "total",
        "status",
        "missing_erp",
        "missing_shopify",
        "stock",
    ]
    assert not list(
        differences({"1": remote}, {"1": dict(local, grand_total=12.01, docstatus=2)}, 7, 48, 41)
    )


def test_endpoint_requires_configured_secret(monkeypatch):
    monkeypatch.setenv("RECONCILIATION_TOKEN", "test-secret")
    monkeypatch.setattr(reconcile_api, "run", lambda: {"text": "demo"})
    client = TestClient(reconcile_api.app)
    assert client.post("/reconcile").status_code == 401
    assert client.post("/reconcile", headers={"Authorization": "Bearer test-secret"}).json() == {
        "text": "demo"
    }
    monkeypatch.setenv("RECONCILIATION_TOKEN", "")
    assert client.post("/reconcile", headers={"Authorization": "Bearer "}).status_code == 401
