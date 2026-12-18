"""Persist verified Shopify deliveries in the reporting database."""

from pipeline.db import connect
from shared.config import Settings
from sync.webhooks import OrderDelivery


def ensure_inbox(settings: Settings) -> None:
    with connect(settings) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ops.webhook_inbox (
                delivery_id text PRIMARY KEY,
                shop_domain text NOT NULL,
                topic text NOT NULL,
                order_id bigint NOT NULL CHECK (order_id > 0),
                body bytea NOT NULL,
                received_at timestamptz NOT NULL DEFAULT now()
            )
        """)


def save_delivery(settings: Settings, delivery: OrderDelivery, topic: str, body: bytes) -> bool:
    """Commit a delivery before acknowledging it. Return false for a retry."""
    with connect(settings) as conn:
        row = conn.execute(
            """
            INSERT INTO ops.webhook_inbox (delivery_id, shop_domain, topic, order_id, body)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (delivery_id) DO NOTHING
            RETURNING delivery_id
            """,
            (delivery.delivery_id, delivery.shop_domain, topic, delivery.order_id, body),
        ).fetchone()
    return row is not None
