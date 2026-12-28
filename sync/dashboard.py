"""Install the demo sync dashboard after the first reconciliation."""

from pipeline import metabase_setup as mb
from pipeline.dashboards import Card, Dashboard, Placement
from pipeline.db import connect
from shared.config import Settings
from shared.logging import get_logger, new_run_id

VIEW = """
CREATE OR REPLACE VIEW marts.sync_metrics AS
WITH latest AS (
 SELECT DISTINCT ON (shop_domain, order_id) shop_domain, order_id, received_at
 FROM ops.webhook_inbox ORDER BY shop_domain, order_id, received_at DESC
)
SELECT
 (SELECT count(*) FROM ops.webhook_inbox
  WHERE received_at >= now()-interval '24 hours') AS deliveries,
 count(*) FILTER (WHERE status IN ('retry','review')) AS failures,
 coalesce(floor(extract(epoch from now()-min(received_at)
 FILTER (WHERE status IS DISTINCT FROM 'done'))/60),0) AS pending_minutes,
 (SELECT count(*) FROM ops.reconciliation_results WHERE days=30) AS mismatches
FROM latest LEFT JOIN ops.shopify_import_status USING(shop_domain,order_id)
"""
CARDS = tuple(
    Card(title, f"select {column} from marts.sync_metrics", "scalar")
    for title, column in [
        ("Deliveries in 24 hours", "deliveries"),
        ("Orders in retry or review", "failures"),
        ("Oldest pending order (minutes)", "pending_minutes"),
        ("Open mismatches (30 days)", "mismatches"),
    ]
)
BOARD = Dashboard(
    "Shopify sync (demo)",
    "Demo webhook deliveries, imports and latest 30-day reconciliation.",
    tuple(Placement(card.name, 0, i * 6, 6, 4) for i, card in enumerate(CARDS)),
)


def main():
    settings = Settings()
    with connect(settings) as conn:
        conn.execute(VIEW)
        conn.execute("GRANT SELECT ON marts.sync_metrics TO reporting_reader")
    client = mb.Metabase(f"http://localhost:{settings.metabase_port}")
    try:
        client.sign_in(
            settings.metabase_admin_email, settings.metabase_admin_password.get_secret_value()
        )
        collection = mb.ensure_collection(
            client, "Bluefield sync (demo)", "Project 3 sync monitoring."
        )
        ids = mb.ensure_cards(client, mb.ensure_database(client, settings), collection, CARDS)
        dashboards = mb.ensure_dashboards(client, collection, ids, (BOARD,))
        rows = mb.check_cards_run(client, ids)
        get_logger("sync.dashboard", new_run_id()).info(
            "Sync dashboard ready", extra={"dashboards": dashboards, "rows": rows}
        )
    finally:
        client.close()


if __name__ == "__main__":
    main()
