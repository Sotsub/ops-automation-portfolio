# Department previews on 28 December 2026

All three [preview commands](../../reports/README.md) read the fictional
Postgres marts using reporting_reader. The selected month was October 2026.

| Measure | September | October |
| --- | ---: | ---: |
| Gross margin | 31.9% | 32.7% |
| Revenue | $53,429.63 | $28,779.19 |
| Distinct invoices | 67 | 42 |
| Units | 1,845 | 1,022 |

The separate 28 December snapshot showed $24,185.89 overdue, 11 products
at or below their reorder levels and 5 out of stock. These balances cannot
establish the timing of earlier stockouts or overdue changes.

The full suite passed 275 tests with a Starlette test client deprecation
warning. Ruff lint and formatting checks passed.

## Change detection on 28 December 2026

[Connected sales output](project4-sales.json) from run 8d74d9a967504a04a5ad7354f9538f59
shows revenue down 46.14%, below the proposed $30,000 floor. Invoices fell
37.31% but stayed above 40. Southwest contributed the largest decline on both
measures at $8,592.44 and eight invoices. Finance and operations also ran
against the marts. Margin rose from 31.9% to 32.7% and unit sales fell 44.61%.

[Illustrative output](project4-illustrative.json) from run 5a37dc0644754621b691cf011baa00ba
uses separate examples. South / Paper went from zero to four out-of-stock
products in March. June revenue rose 50% while margin fell from 40% to 20%.
September overdue balances rose from $3,000 to $13,000, led by Education.

These events verify the rules only. The existing ERP seed lacks the requested
regional stock history and the marts lack historical overdue balances.
Connected May and June revenue actually fell from $50,654.89 to $19,969.98.
The original data was preserved. No discount campaign can be inferred.

After adding the five findings tests, 280 tests passed with the existing
test client warning. Lint and formatting checks passed.

## Checked summary on 28 December 2026

Live Gemini run 68b10930e1ce476abbdb06f70c259056 selected both October sales
changes and one approved management question. The preview rendered the
September to October revenue movement from $53,429.63 to $28,779.19 and
the invoice movement from 67 to 42. The full suite passed 287 tests with
the existing test client warning. Controlled tests verified the correction
attempt and plain fallback.

## Report delivery on 28 December 2026

The October sales report rendered as HTML and PDF with the live Sales
Overview dashboard link. PDF text extraction showed the demo label,
September and October figures, reporting table build time and chart labels.
Mailpit accepted the PDF in run 0c34fe8cdd7f4ba192a16cdfaf3f37e8.
Run b65d58d09f2b487893a01563f9428885 recognized the existing delivery.
A Mailpit search returned one matching message. The Slack upload flow was
verified with an HTTP test double. The full suite passed 291 tests with
the existing test client warning.

## Monthly workflow on 28 December 2026

n8n imported the inactive BluefieldMonthly workflow successfully. Its export
matches the three department definitions at 08:00 UTC on the first day of
each month. The authenticated report endpoint queried the live Postgres
database for October sales. Run af26ce9e62ed4e5c9b2d66ce3803a7ac found the
previously delivered report and returned already_sent. An unauthenticated
request received 401.

Controlled tests verified stale source data, the posted-preview requirement,
approval of the matching saved report and separate API statuses for stale and
failed jobs. Running the n8n alert code in Node grouped stale data, generation
or delivery failure and request failure in one alert. The workflow remains
inactive while Slack destinations and credentials are configured. The first
scheduled execution and live finance approval remain to be observed.

Finance and operations PDFs also rendered from the connected demo database.
The full suite passed 297 tests with the existing test client warning.
Ruff lint and formatting and git diff whitespace checks passed.

### Live October approval follow-up

The finance PDF reached the Slack review channel. The October finance record
shows the preview sent, a recorded approval, and final Mailpit delivery.
Mailpit returned exactly one October finance email. October sales and
operations are also marked sent. The demo invoice history still ends in
October 2026, so scheduled delivery awaits a period with invoice data.
