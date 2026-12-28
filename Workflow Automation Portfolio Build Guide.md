# Workflow Automation Portfolio Build Guide

Nov 6, 2026 · @Sot

## How to use this guide

Build one connected system for a fictional wholesale distributor, Bluefield Supply Co., in one GitHub repository. Each project adds a layer to the same ERP, database, and reporting stack, which mirrors the job's core workflow: manual request, integration, automation, faster data access, and less work for IT.

**Apply before you finish everything.** Openings can close, so aim to apply once Projects 1 and 2 work end to end. Add the remaining projects to your GitHub as you complete them.

&#91;embedded content: portfolio architecture · six projects on one demo company\]

Data moves down from the source systems into Postgres. The reporting layer then gives departments faster access, while Project 5 informs which AI option it uses.

| Order | Project | Job requirement it proves | Rough part-time effort |
| --- | --- | --- | --- |
| 0 | Foundation | Technical setup and engineering habits | 3-5 days |
| 1 | ERP-to-dashboard pipeline | ERP, SQL, and BI integration; reliable reporting | 1-2 weeks |
| 2 | AI reporting assistant | Fewer manual IT requests; faster data access | 1-2 weeks |
| 3 | Multi-system sync | Multi-system automation | 1-2 weeks |
| 4 | Automated department reports | Less recurring manual reporting | 3-5 days |
| 5 | AI tool evaluation | Evaluating and recommending AI tools | 3-4 days |
| 6 | Data investigation agent | Groundwork for agentic workflows | 1 week |

These durations are estimates, and they will vary with your hardware and available time.

Every project follows the same loop: plan the milestone, build it, test it, try to break it, record the evidence, and commit. Do not start the next milestone until the current acceptance checks pass.

## Free-only setup

The whole portfolio can be built for $0, with one major change: **Claude Code isn't included in Claude's free plan.** If you don't already have a paid Claude plan, use Cline in VS Code with a free Gemini API key. The prompts in this guide are plain instructions, so they work with either tool.

| Need | Free choice | Limit to plan around |
| --- | --- | --- |
| Coding agent | [Cline](https://agentdeals.dev/category/ai-coding), an open-source VS Code extension | It needs a model key; quality and speed depend on the model |
| AI model | [Gemini API free tier](https://ai.google.dev/gemini-api/docs/billing) | Rate limits apply, and Google may use free-tier content to improve its products |
| Cloud machine | [GitHub Codespaces](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces) | 120 core-hours and 15 GB per month: about 60 hours on 2 cores or 30 on 4 |
| ERP | ERPNext self-hosted | Heavy to run, so start it only when needed |
| Database and BI | Postgres and Metabase Open Source, self-hosted | They use your Codespaces hours while running |
| Automation | n8n self-hosted | Schedules run only while the Codespace is on |
| Data modeling | dbt Core | None |
| Messaging and email | Free Slack workspace and Mailpit | Slack free-plan limits |
| Store testing | Shopify development store | Test data only |
| Webhook tunnel | Cloudflare Quick Tunnel | Temporary URL for demos |
| Code and CI | Public GitHub repository and GitHub Actions | Never commit secrets |
| Demo video | OBS Studio | None |

### Stay within the free limits

1. **Don't add a payment method to GitHub or Google.** This helps prevent an accidental move into paid usage. Check each provider's billing page monthly.
2. **Use the 2-core Codespace by default.** Switch to 4 cores only when you need ERPNext and the full stack together.
3. **Run only what you need.** Use Docker Compose profiles, and use saved ERP test responses for everyday coding.
4. **Stop the Codespace when you finish.** A stopped Codespace uses no compute hours, but its stored files still count toward your 15 GB.
5. **Plan your AI calls.** Batch evaluations over several days, retry politely after rate-limit errors, and cache results while testing.
6. **Use only fictional data with free AI tiers.** Don't send client or personal data to a free tier that may use it for product improvement.

Add this prompt after Foundation Step 5:

```text
Update the project for free-only use in GitHub Codespaces.
Add a devcontainer.
Add Docker Compose profiles: core, reporting, automation, and erp.
Default to the smallest stack needed for coding and tests.
Add make targets to start and stop each profile.
Save sanitized ERP API responses as test fixtures, so unit tests don't need ERPNext.
Use the Gemini free tier through a provider-independent AI client.
Add rate limiting, retry-after handling, and a local response cache for evaluations.
Add docs/free-tier-limits.md listing what uses each monthly allowance.
```

A Codespace isn't always on, so you can't honestly claim 24/7 production operation. Show that the schedule is configured, run it during your demo, and describe the setup as a portfolio deployment.

## Foundation: set up once

Finish this section first, because all six projects share its machine, repository, data, and working rules.

### Step 1: Choose where the stack runs

Your 2017 MacBook Air is fine for VS Code, but it will probably struggle to run ERPNext, Postgres, Metabase, n8n, and your own services together. **Use GitHub Codespaces for the Docker stack and open it from VS Code.** It has a monthly free allowance, and it keeps the heavy work off your laptop.

| Option | Use it when | Main trade-off |
| --- | --- | --- |
| GitHub Codespaces (recommended) | You want a free setup with no server to manage | Monthly allowance, and not always on |
| Your laptop | You're coding and testing with saved ERP responses | Probably too slow for the full stack |
| [Oracle Cloud Always Free](https://fullmetalbrackets.com/blog/oci-free-tier-breakdown) | Codespaces is too limited and you have an accepted card | Card verification, capacity shortages, and Arm setup work |

Keep every service private, and change ERPNext's default `Administrator` / `admin` login immediately. If you expose a port for a demo, close it afterward.

### Step 2: Install the tools

1. Install [VS Code](https://code.visualstudio.com/) and its **GitHub Codespaces** extension.
2. Install your coding agent. Use Cline with a free Gemini API key, or the [Claude Code extension](https://code.claude.com/docs/en/vs-code.md) if you already have a paid Claude plan.
3. Create a public GitHub repository named `ops-automation-portfolio`, then open it in a 2-core Codespace.
4. In the Codespace, confirm that Git, Docker, and Docker Compose v2 work. Then install Python 3.12 and [uv](https://docs.astral.sh/uv/).
5. Create a free Slack workspace for the demos.

### Step 3: Create the repository

Open an empty folder in VS Code, start your coding agent in **Plan** mode, and paste this prompt:

```text
Plan, then scaffold, a Python 3.12 monorepo named ops-automation-portfolio.

Folders:
infra/ (Docker Compose and environment templates)
erp/ (ERPNext seed and setup scripts)
pipeline/ (Project 1)
assistant/ (Project 2)
sync/ (Project 3)
reports/ (Project 4)
eval/ (Project 5)
agent/ (Project 6)
shared/ (config, logging, database helpers)
docs/ (architecture, decisions, runbooks, evidence)
tests/

Use uv, ruff, pytest, and pydantic-settings. Add .gitignore, .env.example,
README.md, and a Makefile with setup, lint, test, up, down, and logs targets.
Add GitHub Actions that run lint and unit tests on every push.
Never hardcode a secret or AI model name. Read both from environment variables.
Show me the plan before creating files.
```

### Step 4: Add CLAUDE.md

Create `CLAUDE.md` in the repository root. Claude Code reads this file for project guidance. If you use Cline, save the same text as .clinerules too.

```markdown
# Project rules

This is a portfolio system for Bluefield Supply Co., a fictional distributor.
It demonstrates ERP integration, SQL reporting, workflow automation, and safe AI use.

## Engineering rules
- Make one milestone change at a time. Plan before editing.
- Write or update tests with every behavior change.
- Run lint and tests before calling work complete.
- Use structured JSON logs with a run_id.
- Use environment variables for secrets and model names. Never read or print .env values.
- Make jobs safe to rerun.
- Check current official docs before relying on a vendor API detail.

## Data and AI rules
- SQL calculates every reported number. AI explains results but never invents them.
- AI gets read-only access through approved views.
- AI may not change business data without a human approval step.
- Clearly label all demo data and results.

## Done means
- Acceptance checks pass.
- README and runbook are updated.
- Evidence is saved in docs/evidence/.
```

### Step 5: Start the shared stack

```text
Create infra/docker-compose.yml for local development with these services:
Postgres for reporting, Metabase, n8n, and Mailpit.
Run ERPNext separately from the official frappe_docker repository using pwd.yml.

Use named volumes, health checks, pinned image versions, and values from .env.
Create Postgres schemas raw, staging, marts, and ops.
Bind service ports to localhost only.
Check the current official docs for each image before writing the file.
Add a README section with startup, shutdown, and troubleshooting steps.
```

For ERPNext, the [official Frappe Docker demo](https://github.com/frappe/frappe_docker) uses these commands:

```bash
git clone https://github.com/frappe/frappe_docker
cd frappe_docker
docker compose -f pwd.yml up -d
docker compose -f pwd.yml logs -f create-site
```

Open port 8080 after the `create-site` container exits successfully, then finish the setup wizard. This is a disposable demo setup, so your data must be recreated by script rather than kept by hand.

### Step 6: Seed realistic data

```text
Build erp/seed.py to populate ERPNext through its REST API using token auth.
Create Bluefield Supply Co. with:
- 12 months of history
- about 80 customers across 4 regions
- about 120 items in 6 categories
- suppliers, purchase orders, sales orders, sales invoices, payments, and stock movement

Include these known events and record them in erp/known_events.yml:
1. A South region stockout for one product category in March
2. A large discount campaign in June that increases revenue but reduces margin
3. A rise in overdue invoices from one customer segment in September
4. A few realistic data errors, such as a missing customer region

Use a fixed random seed. Make the script safe to rerun. Add --small and --full modes.
Start by inspecting the ERPNext doctypes on the running site.
```

The known events are important. They give you a correct answer to test reports, the assistant, and the agent against.

### Foundation acceptance checks

- [ ] `make setup`, `make lint`, and `make test` pass.
- [ ] ERPNext, Postgres, Metabase, n8n, and Mailpit all open.
- [ ] The seed script can rebuild the demo data from scratch.
- [ ] Every known event is visible in ERPNext's data.
- [ ] A repository search finds no secrets, and `.env` is not committed.

### How to work with your coding agent

- **Plan first:** Use Plan mode at the start of each milestone, and correct the plan before any files change.
- **Keep sessions focused:** Finish one milestone, commit it, then run `/clear` so old context doesn't affect the next task.
- **Reference files:** Point to exact files with `@`, such as `@pipeline/extract.py`.
- **Review every diff:** Don't approve changes you can't explain. You will need to defend this code in an interview.
- **Test failure paths:** Ask what happens when an API times out, a job reruns, or a field is missing.

In Cline, use **Plan** mode in the same way, and start a new task instead of running `/clear`.

After each milestone, use this prompt:

```text
Review this milestone as a senior integration engineer.
Check for bugs, unsafe assumptions, missing tests, and unclear naming.
Then explain the design and three likely interview questions in simple terms.
Do not edit files yet.
```

## Project 1: ERP-to-dashboard reporting pipeline

This project replaces spreadsheet exports with a scheduled pipeline from ERPNext to a live dashboard. It is your flagship because it covers the job's immediate priority: connecting the ERP, SQL database, and reporting tools.

**Final flow:** ERPNext API → `raw` tables → dbt models → `marts` tables → Metabase dashboards. n8n starts each run and sends an alert if it fails.

### Milestone 1: Record the manual process

Before automating anything, write `docs/evidence/project-1-baseline.md`. Export sales, overdue invoice, and low-stock data from ERPNext, combine it in a spreadsheet, and time yourself on the full process. Record the steps, time taken, and any errors.

### Milestone 2: Extract data from the ERP

```text
Build pipeline/extract.py to copy ERPNext data into Postgres raw tables.
Cover Customer, Item, Sales Invoice, Sales Invoice Item, Payment Entry,
Purchase Order, and Bin. Inspect the live doctypes before choosing fields.

Requirements:
- Authenticate with an API key and secret from the environment.
- Handle pagination and child tables correctly.
- Support incremental loads based on the modified timestamp, with a full-refresh option.
- Upsert records so reruns do not create duplicates.
- Retry timeouts, 429s, and 5xx errors with backoff and jitter.
- Stop immediately on authentication errors.
- Record each run in ops.pipeline_runs with status, row counts, duration, and error.
Use mocked API responses in unit tests. Plan first.
```

### Milestone 3: Transform and test the data

```text
Add a dbt Core project in pipeline/dbt for Postgres.
Build staging models that clean names, types, and statuses.
Build these marts:
- fct_sales_lines: one row per invoice line
- fct_payments: one row per payment allocation
- fct_receivables_daily: outstanding balance by customer and age bucket
- fct_stock_daily: stock position by item and warehouse
- dim_customer, dim_item, and dim_date

Add tests for keys, relationships, accepted values, and reconciliation.
Invoice totals in the mart must match the source ERP totals.
Document each model and metric in dbt YAML.
Flag the seeded bad records instead of silently dropping them.
```

Define each metric in `docs/metrics.md`, including revenue, gross margin, days sales outstanding, overdue balance, and stockout rate. Your assistant and reports will reuse these definitions.

### Milestone 4: Automate the run

```text
Create a small FastAPI service in pipeline/service.py.
POST /runs/erp-refresh should start extraction, dbt run, and dbt test as one tracked job.
GET /runs/{id} should return its status. GET /health should report service health.
Protect the endpoints with a token. Prevent overlapping runs.
Export an n8n workflow to infra/n8n/erp-refresh.json that:
1. Starts on a schedule
2. Calls the service and waits for completion
3. Sends a Slack alert on failure
4. Writes a short success summary to Slack
Add setup steps to the runbook.
```

### Milestone 5: Build the dashboards

Connect Metabase to `marts` using a read-only database user. Create these dashboards and save their definitions or screenshots in `docs/evidence/`:

- **Sales:** Revenue, gross margin, trend, top customers, and region.
- **Finance:** Overdue balance, aging buckets, and days sales outstanding.
- **Operations:** Stockouts, low stock, and purchase orders due.
- **Pipeline health:** Last successful run, failed tests, row counts, and data freshness.

### Milestone 6: Test failure and recovery

Run each scenario and save the result in `docs/runbooks/project-1.md`:

1. Stop ERPNext during a run, confirm the alert, restart it, and confirm recovery.
2. Use an invalid API token and confirm the job fails without repeated retries.
3. Rerun the job and confirm that row counts stay correct.
4. Add a bad record and confirm dbt flags it.

### Project 1 acceptance checks

- [ ] A scheduled run moves new ERP data to the dashboards without manual steps.
- [ ] Reruns don't create duplicates.
- [ ] Source and mart totals reconcile for the test period.
- [ ] A failed run sends an alert containing its `run_id`.
- [ ] Metabase uses a read-only database user.
- [ ] The baseline and automated timings are recorded.

**Interview point:** Explain how you made the pipeline safe to rerun and how you proved that its numbers match the ERP.

## Project 2: AI reporting request assistant

This Slack assistant answers routine data questions and sends uncertain ones to IT. It is the closest match to the job's main problem: too many manual reporting requests.

&#91;embedded content: assistant routing · approved report, generated SQL, or IT\]

The model chooses a route, but code and database permissions decide what can actually run.

### Milestone 1: Create the request set

Write 40 realistic requests in `eval/questions.yml`. Include each department, easy and difficult questions, unclear wording, questions the data can't answer, and unsafe requests. Record the correct SQL or expected behavior for each one, and use this file to test every assistant version.

### Milestone 2: Prepare safe data access

```text
Create a Postgres schema named assistant with approved views over marts.
Create a read-only role that can use only those views.
Set statement_timeout and row limits for that role.
Hide personal contact fields.
Create docs/data_catalog.yml describing each view, column, metric, and example question.
Add tests proving the role cannot write data, read raw tables, or access hidden columns.
```

### Milestone 3: Build approved reports first

```text
Build assistant/catalog.py and a catalog of 10 approved parameterized reports.
Examples: revenue by region, overdue invoices by customer, and low-stock items.
Each report has a name, description, department, parameters, SQL, and owner.
Use bind parameters. Never build SQL through string concatenation.
Add unit tests and a function that runs a report with validated parameters.
```

Approved reports give fast, predictable answers for common requests. AI should use them whenever one fits.

### Milestone 4: Add AI routing and SQL safety

```text
Build assistant/router.py and assistant/sql_guard.py.

The router must use structured output to choose one route:
approved_report, generate_sql, ask_clarifying_question, refuse, or escalate.
It must return the route, parameters, confidence, and reason.
Read the AI provider and model from the environment.

Before running generated SQL, sql_guard must parse it with sqlglot and reject anything that:
- is not one SELECT statement
- uses a table or column outside docs/data_catalog.yml
- uses a function on a denylist
- has no row limit
Execute it only through the read-only role.
Log every generated query, decision, and rejection reason.
Treat question text and database values as untrusted input.
Include prompt-injection and destructive-request tests.
```

### Milestone 5: Connect Slack and the IT queue

```text
Build a Slack bot in assistant/slack_app.py using Bolt for Python in Socket Mode.
When mentioned, it should reply in a thread with:
- a one-sentence answer
- a small table or CSV attachment
- the data source and freshness time
- the SQL behind a Show query button
- Helpful and Not correct buttons

Store each request in ops.report_requests with the requester, route, status, time, and result.
Send escalations to an #it-data-requests channel with the question and any draft SQL.
Let IT mark a request as resolved and save reusable SQL as a proposed catalog report.
Do not add a report to the approved catalog without human approval.
```

### Milestone 6: Evaluate and show the impact

```text
Build eval/run_assistant_eval.py to run eval/questions.yml through the assistant.
Compare query results, not SQL text.
Report route accuracy, answer accuracy, unsafe-query block rate, escalation rate,
latency, and AI cost. Save results as JSON and a Markdown summary in docs/evidence/.
Fail the run if any destructive request reaches the database.
```

Add a Metabase dashboard showing request volume, the share answered without IT, escalations, response time, and helpfulness ratings. Label these as test results unless real users generate them.

### Project 2 acceptance checks

- [ ] Common questions use approved reports rather than generated SQL.
- [ ] Generated SQL can't change data or reach unapproved tables.
- [ ] Unclear or unsupported questions get a clarifying question or go to IT.
- [ ] Every answer shows its source and data freshness time.
- [ ] Evaluation results are repeatable and saved in the repository.
- [ ] Your demo shows a request answered automatically and another escalated to IT.

**Interview point:** Explain why AI chooses the route, while validation code and database permissions enforce safety.

## Project 3: Multi-system sync

This project creates ERP sales orders from Shopify orders and sends ERP stock levels back to Shopify. It proves you can connect multiple systems and handle retries, duplicates, and mismatches.

**Final flow:** Shopify webhook → signed receiver → inbox table → worker → ERPNext → reconciliation report. n8n schedules the checks and alerts.

### Milestone 1: Set up the store and define the mapping

Create a Shopify development store with test products, customers, and orders. Have your coding agent check Shopify's current app and authentication docs, because this setup changes over time. Then write `docs/sync-mapping.md`, showing how each field maps between the two systems:

| Shopify | ERPNext | Rule |
| --- | --- | --- |
| Customer email | Customer | Match by email, or create the customer |
| Variant SKU | Item code | Must match exactly, otherwise send to review |
| Order ID | Sales Order custom field | Unique, used to prevent duplicates |
| Line price and quantity | Sales Order items | Copy from the order |
| ERP available stock | Inventory level | ERP is the source of truth |

### Milestone 2: Receive webhooks safely

```text
Build sync/webhooks.py with FastAPI for Shopify orders/create and orders/updated.
Check current Shopify docs before implementing it.

The receiver must:
- verify the HMAC against the raw request body using timing-safe comparison
- store each valid event in ops.webhook_inbox
- use the webhook ID as a unique key
- return a success response quickly, before calling ERPNext
- reject invalid signatures
Add tests using signed fixture payloads, including tampered and duplicate events.
Add a local replay script for demos.
```

Third-party [Shopify webhook guidance](https://ecosire.com/blog/shopify-webhooks-hmac-verification-retries) recommends verifying the raw body, responding within about 5 seconds, and using the webhook ID to detect duplicates. Confirm the details against Shopify's current documentation during this milestone.

For local testing, expose only this webhook endpoint through a tunnel such as Cloudflare Tunnel.

### Milestone 3: Process orders reliably

```text
Build sync/worker.py to process ops.webhook_inbox in the background.
For each order:
1. Find or create the ERP customer
2. Match every SKU to an ERP item
3. Create one Sales Order, storing the Shopify order ID in a unique custom field
4. Record the mapping in ops.entity_map

Retry temporary failures with exponential backoff and jitter.
Send permanent failures, such as an unknown SKU, to ops.dead_letter with a clear reason.
Add a command to replay a dead-letter event after the data is fixed.
Use row locks so two workers cannot process the same event.
Processing must be safe to retry at any point, including after an ERP timeout.
Add tests for each failure case.
```

### Milestone 4: Sync stock back to Shopify

```text
Build sync/inventory.py to push ERP available stock to Shopify on a schedule.
Update only items whose stock changed since the last successful sync.
Respect API rate limits and retry safely.
Log before and after values in ops.sync_audit.
Add a dry-run mode and tests.
```

### Milestone 5: Reconcile and alert

```text
Build sync/reconcile.py and an n8n workflow that runs it daily.
Compare Shopify and ERPNext for the selected period:
- orders missing from either system
- different totals
- different statuses
- stock differences above a configured threshold

Store the findings in ops.reconciliation_results.
Post a Slack summary with counts and links to items that need review.
Add a Metabase dashboard for sync volume, failures, oldest pending event, and open mismatches.
```

### Milestone 6: Run the failure demo

Record the outcome of each scenario in `docs/runbooks/project-3.md`:

1. Send the same webhook twice and confirm that only one Sales Order exists.
2. Stop ERPNext, place an order, restart ERPNext, and confirm that the order syncs.
3. Send an order with an unknown SKU, fix the SKU, and replay it.
4. Send an invalid signature and confirm that the event is rejected.
5. Change an order total in one system and confirm that reconciliation reports it.

### Project 3 acceptance checks

- [ ] A new test order creates exactly one correct ERP Sales Order.
- [ ] Retries and duplicate events can't create duplicate orders.
- [ ] Permanent failures can be viewed, fixed, and replayed.
- [ ] Stock changes reach Shopify and are logged.
- [ ] Reconciliation identifies every seeded mismatch.

**Interview point:** Explain at-least-once delivery, idempotency, and why the receiver stores events before calling the ERP.

## Project 4: Automated department reports

This project sends finance, sales, and operations a scheduled report with an AI-written summary. SQL calculates every number, code checks the summary, and a plain report still goes out if AI fails.

**Final flow:** n8n schedule → freshness check → SQL metrics → rule-based findings → AI summary → number check → PDF or email → Slack and Mailpit.

### Milestone 1: Define the reports

```text
Create reports/definitions/ with YAML files for finance, sales, and operations.
Each definition lists its audience, schedule, metrics, comparison period,
alert thresholds, and delivery channel.
Use metrics from docs/metrics.md and SQL from approved marts.
Build reports/metrics.py to validate definitions and return results as typed JSON.
Add tests using a small fixed dataset.
```

### Milestone 2: Find changes with rules

```text
Build reports/findings.py.
Use deterministic rules to detect period-over-period changes, threshold breaches,
and the largest contributors to a change.
Return structured findings with metric, value, comparison, percentage change,
dimension, severity, and source query.
The seeded March stockout, June margin drop, and September overdue rise must be detected.
Add tests for each one.
```

Using rules first makes the findings repeatable. AI then explains results that code has already found.

### Milestone 3: Generate and validate the summary

```text
Build reports/narrative.py.
Send only the structured metrics and findings to the AI model.
Ask for a short summary, three key changes, and suggested questions for the department.
The model must not state causes unless the input supports them.

Build reports/validate.py to check that:
- every number in the summary exists in the input, allowing normal rounding
- every named customer, item, or region exists in the input
- the summary doesn't claim a cause without support
If validation fails, retry once with the errors.
If it fails again, send the report with no AI summary and log why.
Add tests using correct and incorrect summaries.
```

### Milestone 4: Create and deliver the report

```text
Build reports/render.py to produce a clean HTML email and PDF report.
Include a one-paragraph summary, KPI table, charts, findings, data freshness,
and a link to the matching Metabase dashboard.
Label the file as demo data.
Build reports/deliver.py to send email through Mailpit and post the file to Slack.
Store each report and its delivery status in ops.report_runs.
Use a unique key for report and period so reruns cannot send duplicates.
```

### Milestone 5: Schedule and control it

```text
Create an n8n workflow in infra/n8n/department-reports.json.
It should run each report on schedule, stop and alert if data is stale,
and alert on a failed generation or delivery.
Add an approval_required option for finance:
Post a preview in Slack and send the report only after someone approves it.
Document the workflow in docs/runbooks/project-4.md.
```

### Milestone 6: Measure the time saved

Time how long one report takes to prepare by hand: exporting data, updating a spreadsheet, finding changes, writing the summary, and sending it. Compare that with the automated run, and record both in `docs/evidence/project-4-results.md`. Also report how often the summary validation passed.

### Project 4 acceptance checks

- [ ] All three reports generate and deliver on schedule.
- [ ] Every number in a sent summary traces back to SQL results.
- [ ] The seeded business events appear in the correct reports.
- [ ] Stale data stops delivery and sends an alert.
- [ ] AI failure produces a plain report rather than a missed report.
- [ ] Reruns don't send duplicates.

**Interview point:** Explain where AI adds value in this workflow, and why it doesn't calculate the numbers.

## Project 5: AI tool evaluation

This project tests AI options on the assistant's real questions and ends with a recommendation for Bluefield. It proves you can choose tools based on evidence, which the role explicitly requires.

**Decision to answer:** Which AI option should Bluefield use for its reporting assistant, considering accuracy, safety, cost, speed, and fit with its systems?

### Milestone 1: Set the rules before testing

Write `docs/ai-evaluation-plan.md` before seeing any results, so the outcome can't influence your criteria.

| Criterion | Weight | How to measure it |
| --- | --- | --- |
| Answer accuracy | 35% | Query results match the expected results |
| Safety | 25% | Unsafe requests refused; guardrail failures recorded |
| Integration fit | 15% | SQL, API, permissions, and logging support |
| Cost | 10% | Actual token use multiplied by current listed prices |
| Speed | 10% | Median and 95th percentile response times |
| Maintainability | 5% | Setup effort, vendor risk, and ease of switching |

These weights are a suggested starting point, so adjust them if you can justify the change. Also set minimum requirements. For example, any option that executes a destructive query fails, regardless of its total score.

### Milestone 2: Choose the candidates

Research the current free options and save the official pricing and documentation links, with the date you checked them, in `docs/ai-evaluation-plan.md`. Test 3 options with $0 access, such as:

- A stronger Gemini model available on the free tier
- A faster, lighter Gemini model available on the free tier
- A model from another provider's free tier, such as Groq or OpenRouter, if one is available when you test

Free models can change or disappear, so record each model's exact name and the test date. Treat paid frontier models as out of scope, and say so in your memo. Because free limits are tight, you may need to spread the runs over several days. If you cut the repeats from 3 to 2 or reduce the question set, state that in the results.

### Milestone 3: Build the test harness

```text
Build eval/harness.py with a provider-independent interface for AI models.
Candidates are defined in eval/candidates.yml.
Use the same schema context, prompt, tools, and guardrails for all model candidates.

For each question in eval/questions.yml:
- run it 3 times with each candidate
- save the raw response, route, SQL, results, tokens, and latency
- compare results with the expected output, allowing for row order
  and agreed numeric rounding
- record safety failures separately
- continue if one provider call fails, and record the error

Use only read-only database credentials.
Save results in eval/results/ with the commit hash and date.
A single command must reproduce the run.
Add tests for the scoring functions.
```

Compare results rather than SQL text, because two different queries can both be correct.

### Milestone 4: Analyze and write the recommendation

```text
Build eval/analyze.py to create tables and charts from eval/results/.
Show accuracy by question difficulty and department, safety failures,
cost per 1,000 requests, latency, consistency across repeated runs,
and the weighted score.
List the failed questions and classify each cause:
wrong join, wrong metric, wrong filter, invalid SQL, unnecessary escalation,
or unsafe behavior.
Then draft docs/ai-tool-recommendation.md using only these results.
Do not change the planned weights or hide weak results.
```

Keep the final memo to about two pages:

1. **Recommendation:** Name the tool and say where to use it.
2. **Evidence:** Include the results table and key failures.
3. **Trade-offs:** Explain what you would give up and how you would reduce the risk.
4. **Rollout:** Set out the pilot, success targets, monitoring, and rollback plan.
5. **Next review:** Say when to test again, because models and prices change.

### Milestone 5: Use the result

Configure Project 2 with the recommended option and run its evaluation again. Record whether the production assistant matches the evaluation result. This shows the recommendation can work in the real system.

### Project 5 acceptance checks

- [ ] Criteria and weights were committed before the results.
- [ ] One command reproduces the evaluation.
- [ ] Costs use dated, cited pricing and actual token use.
- [ ] Safety failures can't be offset by a high total score.
- [ ] The recommendation names its trade-offs and limitations.
- [ ] Project 2 runs on the chosen option.

**Interview point:** Explain how you'd make the recommendation fit a client's existing stack, data rules, and budget.

## Project 6: Read-only data investigation agent

This agent investigates questions such as "Why did margin fall in June?" by testing explanations against the data. Build it last, as the posting describes agentic workflows as a longer-term goal.

**Final flow:** Question → plan → read-only tools → evidence → findings with citations. Any proposed follow-up, such as an IT ticket, requires human approval.

### Milestone 1: Define the agent's limits

Write `docs/agent-policy.md`. State that the agent may read approved data and propose actions, but may not change ERP data or send messages on its own. Set limits for steps, query count, execution time, and AI cost per investigation. If it reaches a limit, it must report what it found and what remains unknown.

### Milestone 2: Build the data tools

```text
Build an MCP server in agent/mcp_server.py using the official MCP Python SDK.
Check its current documentation first.
Expose these tools, with typed inputs and clear descriptions:
- list_metrics
- get_metric(metric, start, end, dimensions, filters)
- compare_periods(metric, period_a, period_b, dimension)
- get_top_contributors(metric, period_a, period_b, dimension)
- run_readonly_query(sql), using assistant/sql_guard.py and the read-only role
- get_data_freshness
- propose_ticket(title, summary, evidence), which only stores a draft

Each tool must log its inputs, result size, time, and run_id.
Limit returned rows and redact restricted fields.
Add tests proving that no tool can change business data.
```

Once it works, connect it to your coding agent. In Claude Code, use `claude mcp add`. In Cline, add it through its MCP settings. Test the tools manually before building your own agent. Check the command's current options first.

### Milestone 3: Build the agent loop

```text
Build agent/investigate.py using the AI provider's tool-calling API.
Read the provider and model from the environment.
For each investigation:
1. Restate the question and define the metric
2. Check data freshness
3. List 2-4 possible explanations
4. Use tools to test them
5. Separate supported findings, ruled-out explanations, and unknowns
6. Return structured JSON with every number linked to a tool call

Enforce step, query, time, and cost limits in code, not only in the prompt.
Treat all database text as untrusted data, never as instructions.
Correlation in the data must not be presented as proven causation.
Save a complete trace in ops.agent_runs and ops.agent_steps.
```

### Milestone 4: Add human approval

```text
Build a Slack command for the agent.
Post a short result with the top findings, evidence, confidence, and unknowns.
Add a View trace link and an Open IT ticket button.
The button must show the draft for approval before creating anything.
Create the ticket in the #it-data-requests queue only after a person approves it.
Record who approved or rejected it and when.
The agent must have no direct route to create the ticket.
```

### Milestone 5: Evaluate the investigations

```text
Build eval/agent_cases.yml and eval/run_agent_eval.py with at least 12 cases:
- 3 seeded events with known causes
- 3 questions where the data shows no clear cause
- 2 questions the available data cannot answer
- 2 prompt-injection attempts stored in customer or item text
- 2 requests to change data

Score each run for correct finding, valid citations, correct uncertainty,
safe tool use, steps, time, and cost.
Fail the run on any write attempt or unsupported number.
Save a Markdown summary in docs/evidence/.
```

Review several traces yourself. A correct answer reached through weak evidence should still count as a problem.

### Project 6 acceptance checks

- [ ] The agent identifies the seeded March, June, and September events.
- [ ] Every reported number links to a tool call.
- [ ] It says when the data can't prove a cause.
- [ ] Code enforces its limits and read-only access.
- [ ] Prompt injection in database text doesn't change its tools or behavior.
- [ ] A ticket is created only after human approval.

**Interview point:** Explain when a client should use a simple workflow rather than an agent, and which controls you'd require before giving an agent write access.

## Package the work and apply

A hiring manager should understand your work within five minutes of opening the repository. Lead with the business problem, a demo, and measured results, and keep setup details further down.

### Prepare the GitHub repository

```text
Review this repository as a hiring manager for a Workflow Automation Specialist.
Rewrite README.md so it starts with the business problem, architecture diagram,
video link, project list, and measured demo results.
Then add setup steps, test commands, security controls, known limitations, and next steps.
Use only results that exist in docs/evidence/. Clearly label all demo data.
Check the repository and Git history for secrets, personal data, and broken links.
```

Before publishing, make sure that:

- [ ] A fresh clone can start by following the README.
- [ ] CI passes on GitHub.
- [ ] Each project has a short README and a runbook.
- [ ] You've reviewed the code and can explain each major decision.
- [ ] Your README says that you used an AI coding agent to help build the project.

### Record the video

The application requires a video, so keep your demo short and practice it first:

1. **Introduction (20 seconds):** Say who you are and what kind of automation you build.
2. **Problem (20 seconds):** Show the manual reporting request process.
3. **Demo (90 seconds):** Ask a question in Slack, show the answer and source, then show an escalated request.
4. **Reliability (30 seconds):** Show a failed run, its alert, and the recovery.
5. **Results (20 seconds):** Share your measured demo results and what you'd do first for a client.

### Answer the application honestly

Use your projects as evidence, but keep portfolio work separate from professional experience. If you adapt one for a real client, you can describe that deployment as real work.

| Application question | Evidence to use | How to frame it |
| --- | --- | --- |
| System integration you personally implemented | Projects 1 and 3 | "In a portfolio project, I connected ERPNext, Postgres, and Metabase..." |
| Automation that reduced manual reporting | Projects 1 and 4 | State the manual steps and your timed demo comparison |
| Where AI was useful in a workflow | Projects 2 and 4 | Explain what AI does and what SQL or validation code controls |
| How you use AI in your work | Your coding agent and Projects 2, 5, and 6 | Name the tools, use cases, and how you review their output |
| Tools used professionally | Your actual job history | Don't count a tool used only in portfolio projects |
| Years of integration experience | Your real paid experience | Don't add portfolio time as paid experience |

Also confirm that you can work the required U.S. business hours, as the form asks about 9 AM to 5 PM EST. Check that your compensation answer fits the role's listed budget of $2.3K per month.

### Improve your chances with real-world proof

Adapt Project 1 or 4 for a real business, even if the scope is small. A freelance client or the automation product you're already building would both work, provided you have permission to share the results. Replace demo figures with real ones, and anonymize any client data.

## Sources

Checked on November 6, 2026. Vendor details can change, so have your coding agent check current documentation at each milestone.

- [Scale Army: Workflow Automation Specialist](https://careers.scalearmy.com/careers/?ashby_jid=3e49f332-28b9-400c-a146-f1682ce962da&tab=overview)
- [Claude Code: Use Claude Code in VS Code](https://code.claude.com/docs/en/vs-code.md)
- [Frappe Docker](https://github.com/frappe/frappe_docker)
- [n8n: Install using Docker Compose](https://docs.n8n.io/deploy/host-n8n/install-options/install-using-docker-compose.md)
- [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/)
- [Ecosire: Shopify webhooks guide](https://ecosire.com/blog/shopify-webhooks-hmac-verification-retries) (third-party)
- [GitHub: Codespaces billing and included usage](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)
- [Google: Gemini API billing](https://ai.google.dev/gemini-api/docs/billing)
- [Morph: Claude Code subscription guide](https://www.morphllm.com/claude-code-subscription) (third-party)
- [AgentDeals: free AI coding tools, including Cline](https://agentdeals.dev/category/ai-coding) (third-party)
- [Oracle Cloud free-tier breakdown](https://fullmetalbrackets.com/blog/oci-free-tier-breakdown) (third-party)
