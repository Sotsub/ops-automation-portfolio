"""Compare available stock for a mapped ERPNext item and Shopify location."""

import argparse
from decimal import Decimal

import httpx
from dotenv import dotenv_values

from erp.client import ErpClient
from erp.seed_data import WAREHOUSE
from shared.config import Settings

VARIANTS = """
query InventoryComparison($search: String!) {
  productVariants(first: 50, query: $search) {
    pageInfo { hasNextPage }
    nodes {
      sku
      inventoryItem {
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
    return quantities[0], int(available)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sku")
    parser.add_argument("--location-id", required=True, help="numeric Shopify location ID")
    args = parser.parse_args()
    settings = Settings()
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
        parser.exit(2, "Configure the Shopify and ERPNext credentials in .env.\n")
    location_id = f"gid://shopify/Location/{args.location_id}"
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
        try:
            current, target = compare_stock(
                erp, shopify, response.json()["access_token"], args.sku, location_id
            )
        except ValueError as exc:
            parser.exit(1, f"Review needed: {exc}\n")
    print(
        f"{args.sku} at Shopify location {args.location_id}: "
        f"{current} available, ERPNext target {target}."
    )


if __name__ == "__main__":
    main()
