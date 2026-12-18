import asyncio
import base64
import hashlib
import hmac
from uuid import uuid4

import httpx
import psycopg
import pytest

from pipeline.db import connect
from shared.config import Settings
from sync import service
from sync.webhooks import InvalidWebhook, OrderDelivery, verify_order_webhook

SECRET = "fictional-test-secret"
SHOP = "bluefield-demo.myshopify.com"
TOPIC = "orders/paid"
BODY = b'{ "id": 12345 }'


def signed_headers(body: bytes) -> dict[str, str]:
    signature = hmac.new(SECRET.encode(), body, hashlib.sha256).digest()
    return {
        "X-Shopify-Hmac-Sha256": base64.b64encode(signature).decode(),
        "x-shopify-Webhook-ID": "demo-delivery",
        "X-Shopify-Shop-Domain": SHOP,
        "x-shopify-topic": TOPIC,
    }


def verify(body: bytes, headers: dict[str, str]) -> OrderDelivery:
    return verify_order_webhook(body, headers, client_secret=SECRET, shop_domain=SHOP, topic=TOPIC)


def test_verifies_original_bytes_and_case_insensitive_headers():
    assert verify(BODY, signed_headers(BODY)) == OrderDelivery("demo-delivery", SHOP, 12345)


def test_rejects_body_with_same_json_but_different_bytes():
    with pytest.raises(InvalidWebhook, match="signature"):
        verify(b'{"id":12345}', signed_headers(BODY))


@pytest.mark.parametrize(
    ("header", "value", "error"),
    [
        ("X-Shopify-Hmac-Sha256", None, "signature"),
        ("X-Shopify-Hmac-Sha256", "é", "signature"),
        ("X-Shopify-Hmac-Sha256", "%%%", "signature"),
        ("x-shopify-Webhook-ID", None, "delivery ID"),
        ("X-Shopify-Shop-Domain", "different.myshopify.com", "shop domain"),
        ("x-shopify-topic", "orders/cancelled", "topic"),
    ],
)
def test_rejects_invalid_headers(header, value, error):
    headers = signed_headers(BODY)
    if value is None:
        del headers[header]
    else:
        headers[header] = value
    with pytest.raises(InvalidWebhook, match=error):
        verify(BODY, headers)


@pytest.mark.parametrize(
    "body",
    [b"not JSON", b"\xff", b"[]", b"{}", b'{"id":true}', b'{"id":0}', b'{"id":"12345"}'],
)
def test_rejects_signed_payloads_without_valid_order_id(body):
    with pytest.raises(InvalidWebhook, match="payload|order ID"):
        verify(body, signed_headers(body))


def test_requires_configured_secret():
    with pytest.raises(ValueError, match="client secret"):
        verify_order_webhook(
            BODY, signed_headers(BODY), client_secret="", shop_domain=SHOP, topic=TOPIC
        )


URL = "/webhooks/shopify/orders"


def receiver_headers(body=BODY, topic="orders/create"):
    return signed_headers(body) | {"x-shopify-topic": topic}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def receiver(monkeypatch):
    writes = []

    def save(settings, delivery, topic, body):
        created = not writes
        writes.append((delivery, topic, body))
        return created

    async def run_inline(function, *args):
        return function(*args)

    monkeypatch.setattr(service, "run_in_threadpool", run_inline)
    monkeypatch.setattr(service, "save_delivery", save)
    settings = Settings(_env_file=None, shopify_shop_domain=SHOP, shopify_client_secret=SECRET)
    transport = httpx.ASGITransport(app=service.create_app(settings))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, writes


@pytest.mark.parametrize("topic", ["orders/create", "orders/updated"])
@pytest.mark.anyio
async def test_receiver_acknowledges_original_bytes(receiver, topic):
    client, writes = receiver
    response = await client.post(URL, headers=receiver_headers(topic=topic), content=BODY)
    assert response.status_code == 204
    assert response.content == b""
    assert writes == [(OrderDelivery("demo-delivery", SHOP, 12345), topic, BODY)]


@pytest.mark.anyio
async def test_receiver_rejects_tampering_and_unsubscribed_topic(receiver):
    client, writes = receiver
    tampered = await client.post(URL, headers=receiver_headers(), content=BODY + b" ")
    assert tampered.status_code == 400
    unsubscribed = await client.post(URL, headers=signed_headers(BODY), content=BODY)
    assert unsubscribed.status_code == 400
    assert writes == []


@pytest.mark.anyio
async def test_receiver_rejects_oversized_body(receiver, monkeypatch):
    client, writes = receiver
    monkeypatch.setattr(service, "MAX_BODY_BYTES", len(BODY) - 1)
    response = await client.post(URL, headers=receiver_headers(), content=BODY)
    assert response.status_code == 413
    assert writes == []


@pytest.mark.anyio
async def test_receiver_returns_retryable_status_when_database_write_fails(receiver, monkeypatch):
    client, _ = receiver

    def unavailable(*args):
        raise psycopg.OperationalError("database unavailable")

    monkeypatch.setattr(service, "save_delivery", unavailable)
    response = await client.post(URL, headers=receiver_headers(), content=BODY)
    assert response.status_code == 503


@pytest.mark.integration
@pytest.mark.anyio
async def test_concurrent_retries_persist_one_delivery():
    settings = Settings(shopify_shop_domain=SHOP, shopify_client_secret=SECRET)
    delivery_id = str(uuid4())
    headers = receiver_headers() | {"x-shopify-Webhook-ID": delivery_id}
    service.ensure_inbox(settings)
    try:
        transport = httpx.ASGITransport(app=service.create_app(settings))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            responses = await asyncio.gather(
                client.post(URL, headers=headers, content=BODY),
                client.post(URL, headers=headers, content=BODY),
            )
        assert [response.status_code for response in responses] == [204, 204]
        with connect(settings) as conn:
            rows = conn.execute(
                """
                SELECT shop_domain, topic, order_id, body
                FROM ops.webhook_inbox WHERE delivery_id = %s
                """,
                (delivery_id,),
            ).fetchall()
        assert rows == [(SHOP, "orders/create", 12345, BODY)]
    finally:
        with connect(settings) as conn:
            conn.execute("DELETE FROM ops.webhook_inbox WHERE delivery_id = %s", (delivery_id,))
