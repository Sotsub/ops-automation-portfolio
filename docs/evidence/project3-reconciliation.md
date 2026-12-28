# Demo reconciliation on 2026-12-28

The 30-day comparison found four Shopify orders and three ERPNext orders.
The missing ERP order matched a review entry in ops.shopify_import_status.
BSC-CHM-001 showed 7 available against a target of 48. Shopify lacked
write_inventory, so the command exited before creating an audit entry.

A second run from the n8n container reached the private endpoint with a
temporary credential and received HTTP 200. Run e690fecd7a2a47f58590a7f33cf1b20d
returned the same two findings. The temporary server then stopped.
The four Metabase questions each returned one row. Workflow publication and Slack delivery are pending.

## After store approval at 10:48 UTC

Shopify granted write_inventory. The guarded update for BSC-CHM-001 at
location 89325076666 changed availability from 7 to 48. Shopify readback
matched ERPNext. Postgres recorded request 9b722681-969a-4824-8c5b-6556c9626d2a
as applied. Repeating the command with --apply left the audit rows identical.

Reconciliation run 1dc57fb81611475ab3c93d48148d1216 cleared the stock gap.
The 30-day snapshot contained four Shopify orders, three ERPNext orders
and one missing ERPNext order.

## Daily workflow activation

On 2026-12-28 the n8n manual trigger reached the private service with HTTP 200.
Run b56afad4ca344ad1ad69222490b10592 returned one missing ERPNext order.
The published Bluefield daily reconciliation workflow registered one scheduled
trigger at 07:00 UTC after n8n restarted. A request without authorization
returned HTTP 401. Slack delivery is disabled pending a credential and channel.
The first scheduled execution still needs verification.

## Slack delivery on 2026-12-28

The workflow skipped posting while the bot was outside the channel. After
the invitation, Slack confirmed membership. Manual n8n execution 9 succeeded
at 11:50 UTC and Slack acknowledged one summary in #operations-alerts.
The 30-day check reported one missing ERPNext order. The daily workflow
was active with one trigger for 07:00 UTC. The first timed run is pending.

## Recovery on 28 December 2026

The [recovery log](../runbooks/project-3.md) distinguishes simulations from
connected checks. Receiver runs c5483b6e2c834daaacb2b2fd9c09ddc3 and
336bde318a76486fa99a2bdd33a62012 covered the unknown and corrected product.
Reconciliation 77464fd536f64d14b24dd5937782d2a3 found one total difference
and one missing ERP order. After restoration, 654baf6f14814725bacb66b1ae0693f3
found only the missing order. Both compared four Shopify and three ERP orders.
