# Shopify and ERPNext field mapping

This mapping is for Bluefield Supply Co. and uses fictional development-store data. Confirm the
store, sample payloads, and ERPNext field setup before testing a live delivery.

| Shopify source | ERPNext destination | Rule |
| --- | --- | --- |
| Customer email | Customer and linked Contact | Match one customer by normalized email. Create a customer and contact when there is no match and the required details are present. Send missing or ambiguous matches to review. |
| Order ID and shop domain | Sales Order external reference | Store a unique reference based on the shop and order ID. Look it up before creating an order and after an ambiguous write failure. |
| Variant SKU | Sales Order item code | Require an exact match to an existing ERPNext Item. Send unknown or missing SKUs to review before writing the order. |
| Line quantity and unit price | Sales Order item quantity and rate | Use the order currency and preserve decimal prices. Verify discounts, tax, shipping, and totals against a test order before submitting Sales Orders. |
| Inventory item and location | ERPNext Item and Warehouse | Map the Shopify location to a configured ERPNext warehouse. Use ERPNext as the source of truth for available stock and confirm the availability calculation before enabling stock updates. |

Use `orders/create` and `orders/updated` for the receiver. The existing `orders/paid` fixture tests
the verifier's configurable topic. Shopify can deliver updates out of order. When implementing the
worker, compare the order's update timestamp before applying a change. Verify the payload fields
against the development store's subscription API version. [Shopify webhook behavior](https://shopify.dev/docs/apps/build/webhooks)

The receiver will verify the signature against the original request body and persist the delivery
before acknowledging it. Use the webhook delivery ID to deduplicate inbox entries. Use the shop and
order ID to identify a Sales Order across distinct deliveries. [Shopify delivery verification](https://shopify.dev/docs/apps/build/webhooks/verify-deliveries)
