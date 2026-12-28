# Department report delivery

Install LibreOffice Writer and start Postgres, Metabase and Mailpit.
Use the Sales Overview dashboard for sales and the Cash and Inventory
dashboard for finance or operations. Copy its actual URL from Metabase.

```bash
uv run python -m reports.deliver sales --month 2026-10-01 \
  --dashboard http://localhost:3000/dashboard/2 --output /tmp/bluefield-reports \
  --mailpit
```

Open Mailpit on port 8025 and search for sales-2026-10. Open the PDF
attachment or use the matching file in the output directory. Drop the
delivery flag for an HTML and PDF preview. Add --plain for a preview without
AI. A preview is saved by department and month. Later deliveries use that
saved version, including its link, summary and figures.

The default delivery limit is 48 hours since the reporting tables were
built. Run the existing pipeline if the limit has elapsed. The report
shows the actual calculation period and snapshot dates alongside that
build time. Refresh the upstream ERP extraction when it is behind.

For Slack, grant the app the files:write scope, reinstall it if scopes
changed and invite it to the report channel. Provide its bot token in
BLUEFIELD_SLACK_BOT_TOKEN using the process secret store. Add
--slack-channel with the intended channel ID after delivery is authorized.
The separate Slack reconciliation workflow uses its own credentials.
Finance requires approval through the command below.

If delivery returns sending or review, check the exact period in
ops.report_runs and verify its receipt in the destination. Mark the channel
sent when receipt is confirmed. Return it to pending only when the
destination confirms that it did not receive the report. An available
pending channel can be sent independently of one that already completed.

## Schedule and alerts

1. Set DEPARTMENT_REPORTS_TOKEN in the private .env. Generate an independent
   random token with `openssl rand -hex 32`. Put the same value in an n8n
   Header Auth credential with header name Authorization and value
   `Bearer <token>`. Use the credential picker in Run report.
2. Set DEPARTMENT_REPORTS_SALES_DASHBOARD and DEPARTMENT_REPORTS_CASH_DASHBOARD
   to the two actual Metabase URLs. Define DEPARTMENT_REPORTS_FINANCE_PREVIEW_CHANNEL
   for the reviewers and BLUEFIELD_SLACK_BOT_TOKEN for the app. Add the optional
   DEPARTMENT_REPORTS_SLACK_CHANNEL only when final Slack delivery is approved.
   The app needs files:write and access to each file destination.
3. Start the private service on the Docker gateway. Find the address using
   `docker inspect bluefield-n8n-1 --format '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}'`.
   For example, run `uv run uvicorn reports.schedule_api:app --host 172.19.0.1 --port 8092`.
   Keep the service running with n8n and restart it after a Codespace restart.
4. Open n8n on port 5678. Use the staged Bluefield monthly department reports
   workflow if present. Otherwise import infra/n8n/department-reports.json.
   Update the Run report URL to the current gateway and choose the Header Auth
   credential. In Slack alert select the authorized channel and Slack credential.
   That credential needs chat:write and channel access.
5. For a manual test in this dataset, temporarily set month in Departments to
   the string `2026-10-01`. Manual testing can send a preview or a report to
   configured destinations. Review them first. Run the workflow, check the
   report status in Run report, then reset month to null before publishing.
6. Publish only after the manual checks pass and destinations are authorized.
   The workflow uses 08:00 UTC on the first day of each month. Its default
   period is the previous calendar month. The seed ends in October 2026.
   The first current calendar run requires newer demo invoices. A month with
   no invoices produces a failed-generation alert. For a backfill, use an
   explicitly selected completed month and reset it afterward.

The private service checks the newest source load and the KPI table build
time before posting a preview or delivering a report. A stale report stops
before any send. Other department requests can still finish. n8n groups stale
data, generation and delivery failures, and unreachable service errors in one
Slack alert, then marks the execution failed. A plain report can still be
delivered when optional AI fails. The report client bounds model request time
to keep delivery moving when the provider is slow.

## Finance approval

The finance PDF goes to the review channel marked PREVIEW. Its Slack message
includes the saved report ID. Review the figures, dates, and recipient, then
run the exact command from the Slack message on the trusted Codespace shell.

```bash
uv run python -m reports.approve --month 2026-10-01 --report-id REPORT_ID
```

The command checks freshness and matches the month and saved ID to a
successfully posted preview. It records the operator and approval time before
delivery. The scheduler credential has access to report runs only. The final
delivery reuses the saved PDF and follows the same duplicate protection.
Running a schedule again before approval only checks the preview status.

Reference [n8n Schedule Trigger](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.scheduletrigger/),
[n8n HTTP Request](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.httprequest/),
and [Slack file uploads](https://docs.slack.dev/messaging/working-with-files/).

See [the timing and validation results](../evidence/project-4-results.md) for
the October comparison and the observed factual fallback rate.
