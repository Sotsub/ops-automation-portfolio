"""Verify Shopify order deliveries before they reach the sync workflow."""

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping
from dataclasses import dataclass


class InvalidWebhook(ValueError):
    """The delivery failed authentication or does not match the configured subscription."""


@dataclass(frozen=True)
class OrderDelivery:
    delivery_id: str
    shop_domain: str
    order_id: int


def verify_order_webhook(
    body: bytes,
    headers: Mapping[str, str],
    *,
    client_secret: str,
    shop_domain: str,
    topic: str,
) -> OrderDelivery:
    """Verify the original bytes and extract the identifiers needed by the sync workflow."""
    if not client_secret.strip() or not shop_domain.strip() or not topic.strip():
        raise ValueError("Shopify client secret, shop domain and topic are required")

    headers = {name.lower(): value for name, value in headers.items()}
    try:
        signature = base64.b64decode(headers.get("x-shopify-hmac-sha256", ""), validate=True)
    except ValueError:
        raise InvalidWebhook("Invalid Shopify signature") from None
    expected = hmac.digest(client_secret.encode(), body, hashlib.sha256)
    if not hmac.compare_digest(signature, expected):
        raise InvalidWebhook("Invalid Shopify signature")

    delivery_id = headers.get("x-shopify-webhook-id", "").strip()
    if not delivery_id:
        raise InvalidWebhook("Missing Shopify delivery ID")
    if headers.get("x-shopify-shop-domain", "").lower() != shop_domain.lower():
        raise InvalidWebhook("Unexpected Shopify shop domain")
    if headers.get("x-shopify-topic") != topic:
        raise InvalidWebhook("Unexpected Shopify topic")

    try:
        payload = json.loads(body.decode("utf-8"))
    except ValueError:
        raise InvalidWebhook("Invalid Shopify order payload") from None
    order_id = payload.get("id") if isinstance(payload, dict) else None
    if type(order_id) is not int or not 0 < order_id <= 2**63 - 1:
        raise InvalidWebhook("Invalid Shopify order ID")

    return OrderDelivery(delivery_id, shop_domain.lower(), order_id)
