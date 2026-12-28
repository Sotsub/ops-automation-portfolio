# Project 4 results

## October sales timing on 28 December 2026

Both paths used the same September and October sales data and delivered a
labelled PDF to the local Mailpit inbox. The comparison reproduced revenue
of $53,429.63 and $28,779.19, 67 and 42 invoices, and the Southwest decline
of $8,592.44. The two benchmark messages used separate subjects from the
normal report and left its delivery record alone.

| Path | Measured time | What the clock covered |
| --- | ---: | --- |
| Manual walkthrough, total elapsed | 55.49 s | Exported an independent CSV, composed spreadsheet formulas, attempted to open them in Calc, computed the comparison in a separate CSV, wrote a summary, rendered the PDF and sent it |
| Manual walkthrough, command execution only | 1.27 s | Export, independent calculation, summary formatting, PDF rendering and send. Excludes interaction and the failed Calc attempt |
| Automated, fresh build | 7.69 s | Read the database, calculated findings, requested and checked the AI selection, rendered the full report and sent it |
| Automated, generation through the PDF | 7.67 s | The same fresh build up to the start of delivery |

LibreOffice Writer was available, while LibreOffice Calc was absent.
The separate comparison script computed the figures used in the manually
written summary, and the CSV can be opened in a spreadsheet. The elapsed
difference was 47.80 seconds in this session. It includes environment
troubleshooting and provides no estimate of the time a manager would save.
The automated run produced the full report with charts and review questions.
The manual walkthrough produced a shorter report. This comparison excludes
schedule wait time and finance review time.

## Observed AI validation

| Fresh model run | Accepted summary | Evidence |
| --- | --- | --- |
| October sales preview | Yes | 68b10930e1ce476abbdb06f70c259056 |
| October operations scheduled preview | No | e13f4ef7fe0141e58e9402ddb8ffcd84. Two rejected responses. Mailpit still received the factual report |
| October sales benchmark | Yes | 7f3fe5879f1a4a0890ed1843aec6dce8 |

Two of the three traceable runs produced an accepted summary. One used the
factual fallback. This small observed sample excludes reruns that reused a
saved PDF and tests that used a simulated model.

The connected October approval exercise verified all three Mailpit
deliveries, one finance Slack preview, recorded human approval and duplicate
protection. The first calendar-triggered execution awaits invoice data for
the requested month. The stockout, margin decline and overdue growth examples
remain separately labelled fixtures.
