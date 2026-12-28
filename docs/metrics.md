# Department metrics for fictional Bluefield data

Monthly measures use invoice dates in `marts.sales_lines`. The previous
period is the preceding calendar month. The limits below are demo assumptions.
Equality does not cross a limit.

| Measure | Calculation | Proposed alert |
| --- | --- | --- |
| revenue_usd | Sum of net invoiced amounts | Under $30,000 |
| invoices | Count of distinct invoice IDs | Under 40 |
| units_sold | Sum of invoiced quantities | Under 500 |
| gross_margin_pct | 100 × total gross margin divided by total revenue, rounded to one decimal place | Under 30% |

The remaining measures describe a single balance date. A historical report
shows that date separately. It cannot infer past balances from today's values.

| Measure | Source and meaning | Proposed alert |
| --- | --- | --- |
| overdue_usd | marts.kpi_summary.overdue_receivables sums outstanding balances past their due date | Over $10,000 |
| items_to_reorder | marts.kpi_summary.items_below_reorder counts products at or below the reorder level | Over 10 |
| out_of_stock | Count of products marked Out of stock in marts.inventory_status | Over 0 |

An empty product can also count toward reordering. Do not add these counts.
An undefined margin or missing comparison is shown as null.

## Reading a finding

A strict threshold breach is a warning, even if the value improved.
Other changes are informational. Unchanged values within limits and unknown
current values are omitted. Relative change is the difference divided by
the absolute previous value, expressed as a percentage. A zero or missing
baseline leaves this percentage empty. A rise from zero still has a direction.

The ranking query in reports/findings.py returns up to three contributors
moving in the same direction as the overall change. It ranks by absolute
change, then by label. New and disappearing groups count. Revenue and
distinct invoice counts use territories. Units and margin use product groups.
For margin, each group's contribution is its gross profit divided by total
company revenue in that month. The difference is in percentage points.
Contributors indicate where a change occurred. They cannot establish its cause.
