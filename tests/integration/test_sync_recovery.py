"""Exercise the receiver, Postgres inbox and poller with a controlled ERP client."""

import base64
import hmac
import json
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from pipeline.db import connect
from shared.config import Settings
from sync.poller import CREATE_STATE, process_batch
from sync.reconcile import differences
from sync.service import create_app
from sync.worker import import_order

pytestmark = pytest.mark.integration


class DemoERP:
    def __init__(self):
        self.online = False
        self.drafts = []

    def get_list(self, doctype, filters):
        if not self.online:
            raise httpx.ConnectError("Demo ERP unavailable")
        if doctype == "Sales Order":
            return [d for d in self.drafts if d["po_no"] == filters[0][2]]
        if doctype == "Contact":
            return [{"name": "Demo Contact"}]
        assert doctype == "Item"
        return [{"name": "DEMO"}] if filters[0][2] == "DEMO" else []

    def get_doc(self, doctype, name):
        return {"links": [{"link_doctype": "Customer", "link_name": "Demo Customer"}]}

    def insert(self, doc):
        draft = dict(doc, name="SO-DEMO", grand_total=12, docstatus=0, per_delivered=0)
        self.drafts.append(draft)
        return draft


def test_recovery_sequence():
    shop = f"{uuid4().hex}.invalid"
    secret = uuid4().hex
    settings = Settings(shopify_shop_domain=shop, shopify_client_secret=secret)
    erp = DemoERP()

    with TestClient(create_app(settings)) as client, connect(settings) as conn:
        conn.autocommit = True
        conn.execute(CREATE_STATE)

        def deliver(version, sku, key=secret):
            body = json.dumps(
                {
                    "id": 42,
                    "email": "demo@example.invalid",
                    "currency": "USD",
                    "created_at": "2026-01-01T00:00:00Z",
                    "updated_at": f"2026-01-0{version}T00:00:00Z",
                    "total_tax": "0",
                    "total_discounts": "0",
                    "total_price": "12",
                    "line_items": [{"sku": sku, "quantity": 2, "price": "6"}],
                }
            ).encode()
            signature = base64.b64encode(hmac.digest(key.encode(), body, "sha256")).decode()
            return client.post(
                "/webhooks/shopify/orders",
                content=body,
                headers={
                    "X-Shopify-Hmac-Sha256": signature,
                    "X-Shopify-Shop-Domain": shop,
                    "X-Shopify-Topic": "orders/create" if version == 1 else "orders/updated",
                    "X-Shopify-Webhook-Id": f"{shop}-{version}",
                },
            ).status_code

        def poll():
            process_batch(settings, erp)
            return conn.execute(
                "SELECT status FROM ops.shopify_import_status WHERE shop_domain=%s", (shop,)
            ).fetchone()[0]

        try:
            assert deliver(3, "DEMO", "wrong") == 400
            assert deliver(1, "UNKNOWN") == deliver(1, "UNKNOWN") == 204
            assert conn.execute(
                "SELECT count(*) FROM ops.webhook_inbox WHERE shop_domain=%s", (shop,)
            ).fetchone() == (1,)
            assert poll() == "retry"
            erp.online = True
            conn.execute(
                "UPDATE ops.shopify_import_status SET checked_at=now()-interval '61 seconds' "
                "WHERE shop_domain=%s",
                (shop,),
            )
            assert poll() == "review"
            assert not erp.drafts
            assert deliver(2, "DEMO") == 204
            assert poll() == "done"
            assert deliver(2, "DEMO") == 204
            assert poll() == "done"
            assert "already exists" in import_order(settings, erp, 42)
            assert len(erp.drafts) == 1
            draft = erp.drafts[0]
            assert draft["po_no"] == f"{shop}:42"
            assert draft["items"][0]["item_code"] == "DEMO"
            remote = {
                "cancelledAt": None,
                "displayFulfillmentStatus": "UNFULFILLED",
                "currentTotalPriceSet": {"shopMoney": {"amount": "12", "currencyCode": "USD"}},
            }
            assert not list(differences({"42": remote}, {"42": draft}, 48, 48, 0))
            draft["grand_total"] = 13
            assert list(differences({"42": remote}, {"42": draft}, 48, 48, 0)) == [
                ("total", "42", "12 USD", "13 USD")
            ]
        finally:
            conn.execute("DELETE FROM ops.shopify_import_status WHERE shop_domain=%s", (shop,))
            conn.execute("DELETE FROM ops.webhook_inbox WHERE shop_domain=%s", (shop,))
