"""HTTP entry point for Shopify order webhook deliveries."""

from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from shared.config import Settings, get_settings
from shared.logging import get_logger, new_run_id
from sync.inbox import ensure_inbox, save_delivery
from sync.webhooks import InvalidWebhook, verify_order_webhook

ORDER_TOPICS = frozenset({"orders/create", "orders/updated"})
MAX_BODY_BYTES = 5 * 1024 * 1024


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else get_settings()
    shop = (settings.shopify_shop_domain or "").strip()
    secret = settings.shopify_client_secret
    if not shop or secret is None or not secret.get_secret_value().strip():
        raise ValueError("Set SHOPIFY_SHOP_DOMAIN and SHOPIFY_CLIENT_SECRET before starting")
    client_secret = secret.get_secret_value()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await run_in_threadpool(ensure_inbox, settings)
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.post("/webhooks/shopify/orders", status_code=204)
    async def receive_order(request: Request) -> Response:
        topic = request.headers.get("x-shopify-topic", "")
        if topic not in ORDER_TOPICS:
            return Response(status_code=400)

        payload = bytearray()
        try:
            async for chunk in request.stream():
                if len(payload) + len(chunk) > MAX_BODY_BYTES:
                    return Response(status_code=413)
                payload.extend(chunk)
        except ClientDisconnect:
            return Response(status_code=400)

        body = bytes(payload)
        try:
            delivery = verify_order_webhook(
                body, request.headers, client_secret=client_secret, shop_domain=shop, topic=topic
            )
        except InvalidWebhook:
            return Response(status_code=400)

        log = get_logger(__name__, new_run_id(), settings.log_level)
        try:
            inserted = await run_in_threadpool(save_delivery, settings, delivery, topic, body)
        except psycopg.Error as error:
            log.error("Webhook inbox write failed", extra={"error_type": type(error).__name__})
            return Response(status_code=503)
        log.info("Shopify delivery acknowledged", extra={"topic": topic, "duplicate": not inserted})
        return Response(status_code=204)

    return app
