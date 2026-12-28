# Project 3 recovery checks

Run `uv run pytest -q tests/integration/test_sync_recovery.py` with the reporting
Postgres service available. The test uses an isolated fictional shop, removes
its own rows at the end and uses a controlled ERP client. It exercises the
real receiver, inbox, worker and poller.

## Observations on 2026-12-28

| Scenario | Result |
| --- | --- |
| Duplicate | Two replays of a completed demo delivery returned 204. Both logged duplicate=true. Postgres held one delivery. Live ERPNext had the same single active order before and after. |
| Outage | The simulated connection failure left the import in retry. Moving its timestamp back 61 seconds allowed the next poll to process it after recovery. |
| Unknown SKU | After recovery the unknown item entered review. A newer signed update with the corrected SKU created one simulated draft. Replaying it kept one draft. |
| Invalid signature | The receiver returned 400. Only the valid delivery entered the test inbox. |
| Total mismatch | Changing a simulated draft from USD 12 to USD 13 produced exactly one total finding. |

The live duplicate check used receiver runs abd57b6e29e341ada5911dc3c595f46d
and c9ec52fdf0f54b55be31f646c005f436.

## Connected demo follow-up

Shopify order access was read-only. We used signed samples from an existing
order under isolated fictional shop names. These checks cover the receiver
through live ERPNext. A new Shopify checkout was outside this exercise.

1. After the frontend interruption, the saved import was still in retry.
   With ERPNext running again, a manual poll of that same inbox entry created
   one draft. The original process ended before its output was collected,
   so unattended recovery time is unknown.
2. In a separate sample, product code DEMO-UNKNOWN went to review with no
   draft. Sending the corrected product code in a newer signed update created
   one draft. Both exercises removed their temporary drafts and inbox and
   status rows after checking the references.
3. On unsubmitted SAL-ORD-2026-00620 a temporary USD 1 discount reduced
   USD 10.23 to USD 9.23. Reconciliation found one wrong total. We removed
   the discount, read back USD 10.23 and reconciled again. Only the original
   missing order remained. See [run IDs](../evidence/project3-reconciliation.md).

For a retry, check ERPNext availability and allow at least one minute before
polling. For review, correct the source data and send a newer delivery with
the same order ID and a new delivery ID. Check the order reference before
any manual intervention to avoid creating a second order.
