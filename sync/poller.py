"""Poll the Shopify inbox and record ERPNext import outcomes."""

import argparse
import time
from decimal import InvalidOperation

import httpx
import psycopg

from erp.client import ErpClient, ErpError
from pipeline.db import connect
from shared.config import Settings
from sync.worker import NeedsReview, import_order

CREATE_STATE = """
CREATE TABLE IF NOT EXISTS ops.shopify_import_status (
    shop_domain text NOT NULL,
    order_id bigint NOT NULL,
    delivery_id text NOT NULL,
    status text NOT NULL CHECK (status IN ('done', 'review', 'retry')),
    detail text NOT NULL,
    checked_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (shop_domain, order_id)
)
"""

PENDING = """
WITH latest AS (
    SELECT DISTINCT ON (order_id) order_id, delivery_id, received_at
    FROM ops.webhook_inbox
    WHERE shop_domain = %(shop)s
    ORDER BY order_id, received_at DESC, delivery_id DESC
)
SELECT latest.order_id, latest.delivery_id
FROM latest
LEFT JOIN ops.shopify_import_status AS state
    ON state.shop_domain = %(shop)s AND state.order_id = latest.order_id
WHERE state.status IS NULL
   OR (state.status <> 'done' AND latest.delivery_id <> state.delivery_id)
   OR (state.status = 'retry' AND state.checked_at <= now() - interval '1 minute')
ORDER BY latest.received_at, latest.order_id
LIMIT 20
"""

SAVE_STATUS = """
INSERT INTO ops.shopify_import_status (shop_domain, order_id, delivery_id, status, detail)
VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (shop_domain, order_id) DO UPDATE SET
    delivery_id = EXCLUDED.delivery_id, status = EXCLUDED.status,
    detail = EXCLUDED.detail, checked_at = now()
"""


def process_batch(settings, erp):
    shop = settings.shopify_shop_domain
    with connect(settings) as conn:
        with conn.transaction():
            conn.execute(CREATE_STATE)
        # A session lock lets each result commit separately while one poller owns the shop.
        locked = conn.execute(
            "SELECT pg_try_advisory_lock(hashtextextended(%s, 1))", (shop,)
        ).fetchone()
        if not locked[0]:
            return
        orders = conn.execute(PENDING, {"shop": shop}).fetchall()
        conn.commit()
        for order_id, delivery_id in orders:
            try:
                status, detail = "done", import_order(settings, erp, order_id)
            except NeedsReview as exc:
                status, detail = "review", str(exc)
            except (InvalidOperation, KeyError, TypeError, ValueError):
                status, detail = "review", "Shopify payload is incomplete or invalid."
            except (ErpError, httpx.TransportError):
                status, detail = "retry", "ERPNext request failed."
            with conn.transaction():
                conn.execute(SAVE_STATUS, (shop, order_id, delivery_id, status, detail))
            print(f"Shopify order {order_id}: {status}. {detail}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="process one batch and exit")
    args = parser.parse_args()
    settings = Settings()
    if not (
        settings.shopify_shop_domain and settings.erpnext_api_key and settings.erpnext_api_secret
    ):
        parser.exit(2, "Configure the Shopify domain and ERPNext credentials in .env.\n")
    with ErpClient(
        settings.erpnext_url,
        settings.erpnext_api_key.get_secret_value(),
        settings.erpnext_api_secret.get_secret_value(),
        timeout=15,
    ) as erp:
        while True:
            try:
                process_batch(settings, erp)
            except psycopg.OperationalError:
                if args.once:
                    parser.exit(1, "Postgres connection failed.\n")
                print("Postgres connection failed. Retrying in 5 seconds.", flush=True)
            if args.once:
                return
            time.sleep(5)


if __name__ == "__main__":
    main()
