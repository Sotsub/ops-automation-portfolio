# Project 3 — Shopify and ERPNext sync

Use fictional Shopify development-store data only. See the [field mapping](../docs/sync-mapping.md)
for order, customer, SKU, and inventory rules.

## Run the receiver privately

1. Start Postgres with `make up`. In your local `.env`, set `SHOPIFY_SHOP_DOMAIN` to the
   development store's `*.myshopify.com` domain and `SHOPIFY_CLIENT_SECRET` to the Shopify app
   client secret. For a local-only replay, use a fictional domain and a throwaway secret instead.
2. From the repository root, run:

   ```bash
   uv run uvicorn sync.service:create_app --factory --host 127.0.0.1 --port 8000
   ```

The receiver creates `ops.webhook_inbox` on startup, including on an existing Postgres volume.
`POST /webhooks/shopify/orders` accepts `orders/create` and `orders/updated`. It verifies the HMAC
from the original request bytes and checks the configured shop. Each delivery is stored with its
metadata and original body. A first delivery and a retry of the same delivery ID both return HTTP
204 after the database transaction completes. Invalid deliveries return 400, payloads larger than
5 MiB return 413, and database write failures return 503 so the sender can retry.
[Shopify delivery verification](https://shopify.dev/docs/apps/build/webhooks/verify-deliveries)

## Connect a Shopify development store

1. In the [Shopify Dev Dashboard](https://dev.shopify.com/), select your development store or
   create one under **Stores > Create store > Dev**. Use fictional products and customers.
   [Shopify dev stores](https://shopify.dev/docs/apps/build/stores/development-stores)
2. Create an app in **Apps**, release a version with the `read_orders` scope, and install it on
   the development store. Configure order data access for the app in the Dev Dashboard.
   Copy the app client secret from **Settings** directly into the local `.env` and set
   `SHOPIFY_SHOP_DOMAIN` to the store's permanent `.myshopify.com` hostname.
   [App setup](https://shopify.dev/docs/apps/build/dev-dashboard/create-apps-using-dev-dashboard)
   · [Protected data access](https://shopify.dev/docs/apps/launch/protected-customer-data)
3. Start the receiver as shown above and give Shopify a reachable HTTPS URL for
   `/webhooks/shopify/orders`. Register `orders/create` and `orders/updated` on the app.
   For a single dev store, you can register store-specific subscriptions through the GraphQL
   Admin API. Those subscriptions use the app credentials configured on the receiver.
   [Webhook subscriptions](https://shopify.dev/docs/apps/build/webhooks/subscribe)
4. Create and update a fictional order. Check the app's webhook delivery logs for HTTP 204
   and confirm the order ID and matching topics in `ops.webhook_inbox`.

## Replay a fictional order

With the receiver running, save `{"id": 12345}` in `/tmp/bluefield-shopify-order.json` and run the
same command twice. Pick a fresh delivery ID when trying a new payload.

```bash
uv run python -m sync.replay /tmp/bluefield-shopify-order.json --delivery-id demo-order-12345
```

Both calls should return 204. In the reporting database, this query should return one row:

```sql
SELECT delivery_id, topic, order_id, received_at
FROM ops.webhook_inbox
WHERE delivery_id = 'demo-order-12345';
```

## Verify

```bash
uv run pytest -m 'not integration' tests/test_shopify_webhooks.py
uv run pytest -m integration tests/test_shopify_webhooks.py
```

The integration check uses Postgres to verify that simultaneous retries produce one inbox row.
The receiver stays private for the local demo. A real Shopify delivery has been verified. The automated
worker is documented below.

## Import a stored Shopify order

Run the worker with the numeric Shopify order ID from Postgres:

```bash
uv run python -m sync.worker 8866338570426
```

The example finds the existing ERPNext Sales Order for Shopify order #1002. For a new
order, the worker takes the newest Shopify snapshot by update time, matches the email
to an existing linked ERPNext Customer, checks the SKUs, and creates a Sales Order draft.
It locks the order while it checks and writes so concurrent runs through this worker
cannot create duplicate drafts. The Shopify reference lets later runs find the saved
draft or submitted order.

The worker supports active USD demo orders whose
line subtotal matches the Shopify total and that have no taxes or discounts. Check
the draft total before submitting. Existing orders are returned as-is. Automatic updates to existing ERPNext orders and customer creation remain pending.

## Process the inbox automatically

Keep the webhook receiver and the poller running in separate terminals:

```bash
uv run python -m sync.poller
```

The poller checks every five seconds. Use `--once` to process one batch and exit.
Postgres records each order's outcome in `ops.shopify_import_status`. A completed
import is skipped on future runs. An order needing review becomes eligible again
when a new webhook arrives, and failed ERPNext requests retry after one minute.
The poller creates drafts for review. It does not submit them.

## Compare inventory for the mapped demo SKU

```bash
uv run python -m sync.inventory BSC-CHM-001 --location-id 89325076666
```

This compares Shopify's **Shop location** with ERPNext **Stores - BSC**. The target
for this demo is on-hand stock minus sales reservations, floored at zero. The
command reads only by default. To write the difference for that SKU and location,
add `--apply` after approving the app's `write_inventory` scope. The write checks
that Shopify's available quantity has not changed since the comparison, then
reads back the result. Attempts are recorded in `ops.sync_audit`. A pending
record means the outcome was not confirmed. Check Shopify before retrying.

### Schedule inventory comparisons

Run this from the repository root in an active Codespace.

```bash
uv run python -m sync.inventory BSC-CHM-001 --location-id 89325076666 --interval-seconds 300
```

The first comparison starts immediately. The next starts five minutes after the
previous check finishes. Ctrl+C stops the process. Add `--apply` to enable the
guarded writes described above. After a transport error, HTTP 429 or server
error the scheduler starts a fresh comparison after the interval or the
server's longer Retry-After delay. A mapping or permission error stops the job.

## Reconcile demo orders and stock

Start the inbox and poller once to initialize their tables. With Shopify
read_orders and inventory access, ERPNext, Postgres and Metabase running, use

```bash
uv run python -m sync.reconcile --days 30 --threshold 0
uv run python -m sync.dashboard
```

The window includes today in UTC and accepts 1–59 days. Shopify creation time
selects orders. ERP-only references use the Sales Order transaction date.
The job compares current Shopify shop-currency totals to ERP grand totals.
Cancelled and fully delivered orders are distinct states. Drafts and partial
fulfilments count as open. Inventory is a current snapshot of BSC-CHM-001.
A gap must exceed the threshold to appear. Each successful run replaces the
shop and window's open findings in ops.reconciliation_results in one transaction.
The dashboard uses the latest 30-day snapshot. Review missing ERP orders against
ops.shopify_import_status before replaying a delivery.

### Daily n8n setup

1. Set a random RECONCILIATION_TOKEN in the private .env. Create an n8n Header
   Auth credential named Authorization with value `Bearer <same token>`.
2. Find the Docker gateway with
   `docker inspect bluefield-n8n-1 --format '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}'`.
   Run `uv run uvicorn sync.reconcile_api:app --host 172.19.0.1 --port 8091`
   using that address. Keep the service and Codespace running for scheduled jobs.
3. Import reconcile.n8n.json into n8n. Check the gateway in the Reconcile node,
   select the header credential and test that node. Its text includes counts
   and links for up to 20 findings.
4. The exported Slack summary node starts disabled. Use the same Slack API
   credential and channel ID in Check Slack membership and Slack summary.
   The bot needs channels:read and chat:write for the public demo channel.
   Invite the bot to the channel. Verify the destination, enable Slack summary
   and publish. Run now sends a summary when the bot is a member. Otherwise
   the workflow ends after the membership check. Inspect that node for API errors.
   The workflow runs daily at 07:00 UTC. Restart the private service after
   a Codespace restart and recheck the Docker gateway in step 2.
