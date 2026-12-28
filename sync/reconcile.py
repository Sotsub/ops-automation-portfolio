"""Reconcile recent demo orders and current inventory with the two live systems."""

import argparse
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from pipeline.db import connect
from shared.config import Settings
from shared.logging import get_logger, new_run_id
from sync.inventory import clients, compare_stock

SKU = "BSC-CHM-001"
LOCATION = "gid://shopify/Location/89325076666"
ORDERS = """
query RecentOrders($filter: String!, $cursor: String) {
 orders(first: 50, after: $cursor, query: $filter, sortKey: CREATED_AT) {
  nodes { legacyResourceId cancelledAt displayFulfillmentStatus
          currentTotalPriceSet { shopMoney { amount currencyCode } } }
  pageInfo { hasNextPage endCursor }
 }
}
"""
SCHEMA = """
CREATE TABLE IF NOT EXISTS ops.reconciliation_results (
 shop text NOT NULL, days integer NOT NULL, kind text NOT NULL, reference text NOT NULL,
 shopify_value text, erp_value text, checked_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(shop, days, kind, reference)
)
"""


def orders(client, token, start, end):
    cursor = None
    rows = {}
    while True:
        params = {"filter": f"created_at:>='{start}' created_at:<'{end}'", "cursor": cursor}
        response = client.post(
            "/admin/api/2026-10/graphql.json",
            headers={"X-Shopify-Access-Token": token},
            json={"query": ORDERS, "variables": params},
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("errors"):
            raise ValueError("Shopify order query failed. Check read_orders and API limits.")
        page = payload["data"]["orders"]
        for row in page["nodes"]:
            rows[str(row["legacyResourceId"])] = row
        info = page["pageInfo"]
        if not info["hasNextPage"]:
            return rows
        if not info["endCursor"] or info["endCursor"] == cursor:
            raise ValueError("Incomplete Shopify pagination")
        cursor = info["endCursor"]


def differences(remote, local, current, target, threshold):
    for ref in sorted(remote.keys() | local.keys()):
        if ref not in local:
            yield ("missing_erp", ref, "present", None)
            continue
        if ref not in remote:
            yield ("missing_shopify", ref, None, local[ref]["name"])
            continue
        order, draft = remote[ref], local[ref]
        money = order["currentTotalPriceSet"]["shopMoney"]
        if money["currencyCode"] != draft["currency"] or Decimal(money["amount"]) != Decimal(
            str(draft["grand_total"])
        ):
            yield (
                "total",
                ref,
                f"{money['amount']} {money['currencyCode']}",
                f"{draft['grand_total']} {draft['currency']}",
            )
        status = (
            "cancelled"
            if order["cancelledAt"]
            else "fulfilled"
            if order["displayFulfillmentStatus"] == "FULFILLED"
            else "open"
        )
        erp_status = (
            "cancelled"
            if draft["docstatus"] == 2
            else "fulfilled"
            if draft["per_delivered"] == 100
            else "open"
        )
        if status != erp_status:
            yield ("status", ref, status, erp_status)
    if abs(current - target) > threshold:
        yield ("stock", SKU, str(current), str(target))


def run(days=30, threshold=0):
    if not 1 <= days <= 59 or threshold < 0:
        raise ValueError("Choose 1–59 days and a nonnegative stock threshold")
    settings = Settings()
    shop = settings.shopify_shop_domain
    log = get_logger("sync.reconcile", new_run_id())
    with connect(settings) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 3))", (shop,))
        end = datetime.now(UTC).replace(microsecond=0)
        start = (end - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0)
        with clients(settings) as (erp, client, auth):
            token = auth["access_token"]
            remote = orders(client, token, start.isoformat(), end.isoformat())
            sales = erp.get_list(
                "Sales Order",
                fields=[
                    "name",
                    "po_no",
                    "grand_total",
                    "currency",
                    "docstatus",
                    "per_delivered",
                    "transaction_date",
                ],
                filters=[["po_no", "like", shop + ":%"]],
            )
            local = {}
            for row in sales:
                ref = row["po_no"].removeprefix(shop + ":")
                if ref not in remote and not str(start.date()) <= row["transaction_date"] <= str(
                    end.date()
                ):
                    continue
                if ref in local:
                    raise ValueError("Duplicate ERPNext Shopify reference")
                local[ref] = row
            current, target, _ = compare_stock(erp, client, token, SKU, LOCATION)
        findings = list(differences(remote, local, current, target, threshold))
        conn.execute(SCHEMA)
        conn.execute(
            "DELETE FROM ops.reconciliation_results WHERE shop=%s AND days=%s", (shop, days)
        )
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO ops.reconciliation_results "
                "(shop,days,kind,reference,shopify_value,erp_value) VALUES (%s,%s,%s,%s,%s,%s)",
                [(shop, days, *f) for f in findings],
            )
        counts = conn.execute(
            "SELECT kind,count(*) FROM ops.reconciliation_results "
            "WHERE shop=%s AND days=%s GROUP BY kind ORDER BY kind",
            (shop, days),
        ).fetchall()
    log.info(
        "Reconciliation complete",
        extra={"shopify_orders": len(remote), "erp_orders": len(local), "counts": dict(counts)},
    )
    lines = [
        f"Bluefield demo · {days} days · "
        + (", ".join(f"{k} {n}" for k, n in counts) or "All matched")
    ]
    for kind, ref, a, b in findings[:20]:
        path = f"products?query={SKU}" if kind == "stock" else f"orders/{ref}"
        if kind == "missing_shopify":
            url = f"{settings.erpnext_url}/app/sales-order/{b}"
        else:
            url = f"https://{shop}/admin/{path}"
        lines.append(f"<{url}|{ref}> {kind} · Shopify {a} / ERP {b}")
    return {"text": "\n".join(lines)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--threshold", type=int, default=0)
    args = parser.parse_args()
    print(run(args.days, args.threshold)["text"].splitlines()[0])
