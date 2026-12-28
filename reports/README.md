# Preview department reports

Use the reporting database after the pipeline has built the marts. Run
`uv sync --locked` and configure the existing REPORTING_READER_PASSWORD locally.
Choose a month with invoices and use its first day.

```bash
uv run python -m reports.metrics finance --month 2026-10-01
uv run python -m reports.metrics sales --month 2026-10-01
uv run python -m reports.metrics operations --month 2026-10-01
```

The read-only command prints JSON with a validated definition and a list
of readings. Decimal values use strings to preserve precision. A separate
log line on standard error identifies the run. Check the basis and date
before comparing readings. See the [metric guide](../docs/metrics.md).

If the selected month is empty, check the pipeline dates. If a snapshot is
missing, check the KPI build. For configuration errors check the department
name, metric names, schedule and one limit per metric in definitions/.
Run `uv run pytest -q tests/test_report_metrics.py` for fixture checks.

The proposed schedule is the first day of each month at 08:00 UTC. Mailpit
and Slack are planned channels. Finance is marked for approval. This stage
only computes values. No reports are scheduled or sent and no AI key is needed.

## Investigate changes

Use the same database setup as the preview. Each run reads one consistent
snapshot. Choose a department to check its configured limits and compare
monthly totals. Run the separate examples command to check illustrative
events without writing any records.

```bash
uv run python -m reports.findings sales --month 2026-10-01
uv run python -m reports.findings finance --month 2026-10-01
uv run python -m reports.findings operations --month 2026-10-01
uv run python -m reports.findings examples
uv run pytest -q tests/test_report_findings.py
```

Check illustrative_examples before using a result. Only the examples command
sets it to true. It runs a self-contained query with fictional rows in memory.
For a department report, check both period and basis. Current balances may
cross a limit but cannot show a monthly change without archived balances.
An empty findings list means no comparable change or limit breach was found.
Consult the preview to distinguish missing history from unchanged values.
See [rules](../docs/metrics.md) and [results](../docs/evidence/project4-metrics.md).

## Preview the summary

```bash
uv run python -m reports.narrative sales --month 2026-10-01
uv run python -m reports.narrative sales --month 2026-10-01 --plain
```

The first command uses the existing Gemini configuration from the reporting
assistant. The plain command needs only the reporting database. Each returns
the demo report, findings and a summary field. A null summary means the
factual report is ready to use on its own.

The model selects up to three comparable changes and chooses from approved
management questions. The program checks those selections and renders the
sentences from the findings. After an invalid selection it requests one
correction. After a second invalid response or a provider failure, the
program logs the reason and returns the factual report. This command prepares
a preview for later delivery.

## Produce HTML and PDF

Use the [delivery runbook](../docs/runbooks/project-4.md) to prepare a
preview, deliver it to Mailpit or configure an authorized Slack upload.
