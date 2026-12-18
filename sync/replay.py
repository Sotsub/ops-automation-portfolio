"""Send a signed fictional order payload to the local webhook receiver."""

import argparse
import base64
import hmac
from pathlib import Path
from uuid import uuid4

import httpx

from shared.config import get_settings
from sync.service import ORDER_TOPICS


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path, help="Path to a fictional Shopify order JSON file")
    parser.add_argument("--topic", choices=sorted(ORDER_TOPICS), default="orders/create")
    parser.add_argument("--delivery-id", default=None, help="Reuse an ID to replay a delivery")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    settings = get_settings()
    if not settings.shopify_shop_domain or not settings.shopify_client_secret:
        parser.error("Set SHOPIFY_SHOP_DOMAIN and SHOPIFY_CLIENT_SECRET first")

    body = args.payload.read_bytes()
    secret = settings.shopify_client_secret.get_secret_value().encode()
    signature = base64.b64encode(hmac.digest(secret, body, "sha256")).decode()
    delivery_id = args.delivery_id or str(uuid4())
    response = httpx.post(
        f"http://127.0.0.1:{args.port}/webhooks/shopify/orders",
        headers={
            "Content-Type": "application/json",
            "X-Shopify-Hmac-Sha256": signature,
            "X-Shopify-Shop-Domain": settings.shopify_shop_domain.strip(),
            "X-Shopify-Topic": args.topic,
            "X-Shopify-Webhook-Id": delivery_id,
        },
        content=body,
        timeout=10,
        trust_env=False,
    )
    print(f"Delivery {delivery_id} returned HTTP {response.status_code}")
    return 0 if response.status_code == 204 else 1


if __name__ == "__main__":
    raise SystemExit(main())
