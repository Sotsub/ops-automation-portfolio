"""Compare or update stock for a mapped ERPNext item and Shopify location."""

import argparse
import time
from contextlib import contextmanager
from decimal import Decimal
from email.utils import parsedate_to_datetime
from uuid import uuid4

import httpx
from dotenv import dotenv_values

from erp.client import ErpClient
from erp.seed_data import WAREHOUSE
from pipeline.db import connect
from shared.config import Settings
from shared.logging import get_logger, new_run_id

VARIANTS = """
query InventoryComparison($search: String!) {
  productVariants(first: 50, query: $search) {
    pageInfo { hasNextPage }
    nodes {
      sku
      inventoryItem {
        id
        tracked
        inventoryLevels(first: 50) {
          pageInfo { hasNextPage }
          nodes {
            location { id }
            quantities(names: ["available"]) { quantity }
          }
        }
      }
    }
  }
}
"""


def compare_stock(erp, shopify, token, sku, location_id):
    bins = erp.get_list(
        "Bin",
        fields=["actual_qty", "reserved_qty"],
        filters=[["item_code", "=", sku], ["warehouse", "=", WAREHOUSE]],
    )
    if len(bins) != 1:
        raise ValueError(f"Expected one stock record for {sku} at {WAREHOUSE}.")
    stock = bins[0]
    available = max(
        Decimal(0), Decimal(str(stock["actual_qty"])) - Decimal(str(stock["reserved_qty"]))
    )
    if available != available.to_integral_value():
        raise ValueError("Shopify requires a whole inventory quantity.")
    search = sku.replace("\\", "\\\\").replace('"', '\\"')
    response = shopify.post(
        "/admin/api/2026-10/graphql.json",
        headers={"X-Shopify-Access-Token": token},
        json={"query": VARIANTS, "variables": {"search": f'sku:"{search}"'}},
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise ValueError("Shopify rejected the inventory query. Check the app permissions.")
    variants = payload["data"]["productVariants"]
    items = [row["inventoryItem"] for row in variants["nodes"] if row["sku"] == sku]
    if variants["pageInfo"]["hasNextPage"] or len(items) != 1 or not items[0]["tracked"]:
        raise ValueError("Expected one exact Shopify SKU match with inventory tracking enabled.")
    levels = items[0]["inventoryLevels"]
    quantities = [
        qty["quantity"]
        for level in levels["nodes"]
        if level["location"]["id"] == location_id
        for qty in level["quantities"]
    ]
    if levels["pageInfo"]["hasNextPage"] or len(quantities) != 1:
        raise ValueError("Expected one Shopify inventory level at the mapped location.")
    return quantities[0], int(available), items[0]["id"]


SET_QUANTITY = """
mutation SetStock($input: InventorySetQuantitiesInput!, $key: String!) {
  inventorySetQuantities(input: $input) @idempotent(key: $key) {
    inventoryAdjustmentGroup { changes { name delta } }
    userErrors { code message }
  }
}
"""


def update_stock(settings, shopify, token, location_id, sku, item_id, current, target):
    request_id = str(uuid4())
    with connect(settings) as conn:
        with conn.transaction():
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ops.sync_audit (
                    request_id uuid PRIMARY KEY,
                    shop_domain text NOT NULL,
                    sku text NOT NULL,
                    location_id text NOT NULL,
                    before_quantity integer NOT NULL,
                    target_quantity integer NOT NULL,
                    status text NOT NULL,
                    created_at timestamptz NOT NULL DEFAULT now()
                )
            """)
            conn.execute(
                "INSERT INTO ops.sync_audit "
                "(request_id, shop_domain, sku, location_id, "
                "before_quantity, target_quantity, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, 'pending')",
                (request_id, settings.shopify_shop_domain, sku, location_id, current, target),
            )
        response = shopify.post(
            "/admin/api/2026-10/graphql.json",
            headers={"X-Shopify-Access-Token": token},
            json={
                "query": SET_QUANTITY,
                "variables": {
                    "key": request_id,
                    "input": {
                        "name": "available",
                        "reason": "correction",
                        "referenceDocumentUri": f"bluefield://inventory/{request_id}",
                        "quantities": [
                            {
                                "inventoryItemId": item_id,
                                "locationId": location_id,
                                "quantity": target,
                                "changeFromQuantity": current,
                            }
                        ],
                    },
                },
            },
        )
        response.raise_for_status()
        payload = response.json()
        result = (payload.get("data") or {}).get("inventorySetQuantities") or {}
        errors = payload.get("errors") or result.get("userErrors")
        applied = not errors and bool(result.get("inventoryAdjustmentGroup"))
        with conn.transaction():
            conn.execute(
                "UPDATE ops.sync_audit SET status = %s WHERE request_id = %s",
                ("applied" if applied else "rejected", request_id),
            )
        if not applied:
            codes = ", ".join(
                e.get("code") or e.get("extensions", {}).get("code", "UNKNOWN")
                for e in errors or []
            )
            raise ValueError(f"Shopify did not confirm the inventory adjustment. {codes}")


def retry_delay(header, interval):
    try:
        seconds = float(header)
    except (TypeError, ValueError):
        try:
            seconds = parsedate_to_datetime(header).timestamp() - time.time()
        except (ValueError, TypeError, AttributeError):
            seconds = 0
    return max(interval, seconds)


def run_schedule(check, interval, sleep=time.sleep):
    while True:
        logger = get_logger("sync.inventory", new_run_id())
        delay = interval
        try:
            check()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if interval is None or (status != 429 and status < 500):
                raise
            delay = retry_delay(exc.response.headers.get("Retry-After"), interval)
            logger.warning("Inventory check deferred", extra={"status": status, "delay": delay})
        except httpx.TransportError:
            if interval is None:
                raise
            logger.warning("Connection interrupted", extra={"delay": delay})
        else:
            logger.info("Inventory check completed")
        if interval is None:
            return
        sleep(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sku")
    parser.add_argument("--location-id", required=True, help="numeric Shopify location ID")
    parser.add_argument(
        "--apply", action="store_true", help="write the verified quantity to Shopify"
    )
    parser.add_argument("--interval-seconds", type=int, help="repeat after each completed check")
    args = parser.parse_args()
    if args.interval_seconds is not None and args.interval_seconds < 1:
        parser.error("--interval-seconds must be positive")
    try:
        run_schedule(lambda: sync_once(args), args.interval_seconds)
    except ValueError as exc:
        parser.exit(1, f"Review needed: {exc}\n")


@contextmanager
def clients(settings):
    client_id = dotenv_values(".env").get("SHOPIFY_CLIENT_ID")
    if not all(
        (
            settings.shopify_shop_domain,
            settings.shopify_client_secret,
            client_id,
            settings.erpnext_api_key,
            settings.erpnext_api_secret,
        )
    ):
        raise ValueError("Configure the Shopify and ERPNext credentials in .env.")
    with (
        ErpClient(
            settings.erpnext_url,
            settings.erpnext_api_key.get_secret_value(),
            settings.erpnext_api_secret.get_secret_value(),
            timeout=15,
        ) as erp,
        httpx.Client(base_url=f"https://{settings.shopify_shop_domain}", timeout=15) as shopify,
    ):
        response = shopify.post(
            "/admin/oauth/access_token",
            json={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": settings.shopify_client_secret.get_secret_value(),
            },
        )
        response.raise_for_status()
        yield erp, shopify, response.json()


def sync_once(args):
    settings = Settings()
    location_id = f"gid://shopify/Location/{args.location_id}"
    with clients(settings) as (erp, shopify, auth):
        current, target, item_id = compare_stock(
            erp, shopify, auth["access_token"], args.sku, location_id
        )
        if args.apply and current != target:
            if "write_inventory" not in auth["scope"].split(","):
                raise ValueError("Shopify has not granted write_inventory.")
            update_stock(
                settings,
                shopify,
                auth["access_token"],
                location_id,
                args.sku,
                item_id,
                current,
                target,
            )
            current, _, _ = compare_stock(erp, shopify, auth["access_token"], args.sku, location_id)
            if current != target:
                raise ValueError("Shopify stock changed again after the update.")
    print(
        f"{args.sku} at Shopify location {args.location_id}: "
        f"{current} available, ERPNext target {target}."
    )


if __name__ == "__main__":
    main()
