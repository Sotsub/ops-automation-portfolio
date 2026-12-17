"""Create an ERPNext Sales Order draft from a stored Shopify order."""

import argparse
import json
from datetime import datetime
from decimal import Decimal, InvalidOperation

import httpx

from erp.client import ErpClient, ErpError
from erp.seed_data import COMPANY, WAREHOUSE
from pipeline.db import connect
from shared.config import Settings


class NeedsReview(ValueError):
    """The order needs a decision before it can be imported."""


def existing_order(erp, reference):
    matches = erp.get_list(
        "Sales Order", filters=[["po_no", "=", reference], ["docstatus", "!=", 2]]
    )
    if len(matches) > 1:
        raise NeedsReview("Multiple ERPNext orders use this Shopify reference.")
    return matches[0]["name"] if matches else None


def draft_order(erp, order, reference):
    if order.get("currency") != "USD" or order.get("cancelled_at"):
        raise NeedsReview("Only active USD demo orders are supported.")
    email = ((order.get("customer") or {}).get("email") or order.get("email") or "").strip().lower()
    if not email:
        raise NeedsReview("Shopify did not include a customer email.")
    contacts = erp.get_list("Contact", filters=[["email_id", "=", email]])
    customers = {
        link["link_name"]
        for entry in contacts
        for link in erp.get_doc("Contact", entry["name"]).get("links", [])
        if link["link_doctype"] == "Customer"
    }
    if len(customers) != 1:
        raise NeedsReview("The email must match exactly one linked ERPNext Customer.")

    items = []
    subtotal = Decimal(0)
    date = datetime.fromisoformat(order["created_at"]).date().isoformat()
    for line in order.get("line_items", []):
        sku, quantity = line.get("sku"), line.get("quantity")
        if not sku or type(quantity) is not int or quantity < 1:
            raise NeedsReview("Each order line needs a SKU and a positive whole quantity.")
        if line.get("current_quantity", quantity) != quantity:
            raise NeedsReview("An order line was removed or partially refunded.")
        matches = erp.get_list("Item", filters=[["name", "=", sku], ["disabled", "=", 0]])
        if not any(item["name"] == sku for item in matches):
            raise NeedsReview(f"No active ERPNext item matches SKU {sku}.")
        rate = Decimal(line["price"])
        if not rate.is_finite() or rate < 0:
            raise NeedsReview("Invalid line price.")
        subtotal += rate * quantity
        items.append(
            {
                "item_code": sku,
                "qty": quantity,
                "rate": str(rate),
                "delivery_date": date,
                "warehouse": WAREHOUSE,
            }
        )
    adjustments = ("total_tax", "total_discounts")
    if (
        not items
        or any(Decimal(order[key]) != 0 for key in adjustments)
        or Decimal(order["total_price"]) != subtotal
        or Decimal(order.get("current_total_price", order["total_price"])) != subtotal
    ):
        raise NeedsReview("Order totals, taxes, shipping, or discounts need reconciliation.")

    return {
        "doctype": "Sales Order",
        "company": COMPANY,
        "customer": customers.pop(),
        "transaction_date": date,
        "delivery_date": date,
        "po_no": reference,
        "po_date": date,
        "currency": "USD",
        "ignore_pricing_rule": 1,
        "set_warehouse": WAREHOUSE,
        "taxes_and_charges": "",
        "taxes": [],
        "items": items,
    }, subtotal


def import_order(settings, erp, order_id):
    shop = settings.shopify_shop_domain
    reference = f"{shop}:{order_id}"
    with connect(settings) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (reference,))
        rows = conn.execute(
            "SELECT body FROM ops.webhook_inbox WHERE shop_domain = %s AND order_id = %s "
            "ORDER BY received_at DESC, delivery_id DESC",
            (shop, order_id),
        )
        orders = [json.loads(body) for (body,) in rows]
        if not orders:
            raise NeedsReview("No stored delivery matches this Shopify order ID.")
        if name := existing_order(erp, reference):
            return f"ERPNext Sales Order {name} already exists."
        order = max(orders, key=lambda payload: datetime.fromisoformat(payload["updated_at"]))
        doc, expected_total = draft_order(erp, order, reference)
        try:
            saved = erp.insert(doc)
        except (ErpError, httpx.TransportError):
            if name := existing_order(erp, reference):
                raise NeedsReview(
                    f"ERPNext saved {name} during a failed request. Verify its total."
                ) from None
            raise
        name = saved["name"]
        if Decimal(str(saved["grand_total"])) != expected_total:
            raise NeedsReview(f"Draft {name} was saved but its ERPNext total differs from Shopify.")
        return f"Created ERPNext draft {name}."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("order_id", type=int, help="numeric Shopify order ID from Postgres")
    args = parser.parse_args()
    settings = Settings()
    if not (
        settings.shopify_shop_domain and settings.erpnext_api_key and settings.erpnext_api_secret
    ):
        parser.exit(2, "Configure the Shopify domain and ERPNext credentials in .env.\n")
    try:
        with ErpClient(
            settings.erpnext_url,
            settings.erpnext_api_key.get_secret_value(),
            settings.erpnext_api_secret.get_secret_value(),
        ) as erp:
            print(import_order(settings, erp, args.order_id))
    except NeedsReview as exc:
        parser.exit(1, f"Review needed: {exc}\n")
    except (InvalidOperation, KeyError, TypeError, ValueError):
        parser.exit(1, "Review needed: Shopify payload is incomplete or invalid.\n")
    except (ErpError, httpx.TransportError):
        parser.exit(1, "ERPNext request failed. Check ERPNext before retrying.\n")


if __name__ == "__main__":
    main()
