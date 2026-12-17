# Project 3 — Webhook verification evidence

On 2026-12-08 the offline suite passed 213 tests, including 16 Shopify webhook cases.
The fixtures cover valid deliveries, modified request bytes, invalid signatures, missing delivery
IDs, unexpected shops or topics, and malformed order payloads. Ruff lint and format checks passed.
The 48 existing integration tests were deselected. Live Shopify and ERPNext verification is pending.

On 2026-12-10 the offline suite passed 218 tests. The live Postgres check sent two simultaneous
requests with the same signed delivery ID. Both returned HTTP 204 and one row retained the original
request bytes. A separate local Uvicorn run replayed a fictional order twice using `sync.replay`
and confirmed the same result. Both checks cleaned up their test rows. A real Shopify delivery
and ERPNext Sales Order creation are pending.

On 2026-12-15 the Bluefield Ops development store delivered `orders/create` and `orders/updated`
to the Codespaces HTTPS endpoint. Postgres stored both for order ID `8863954141370`. The update
arrived before the create. ERPNext Sales Order creation remains pending.

A live Bluefield Ops development-store test stored one `orders/create` and one
`orders/updated` delivery for Shopify order ID `8863954141370`. The update followed
an order tag edit. The temporary Codespaces receiver port was returned to private after
verification. Writing the stored order to ERPNext remains pending.
