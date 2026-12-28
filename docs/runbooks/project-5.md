# AI model evaluation

Use the [evaluation plan](../ai-evaluation-plan.md) to review the eligibility
rules and scorecard first. The existing reporting assistant supplies the
common query catalog and read-only data access. The earlier assistant tests
are a source of questions. New comparison runs use the same cases across
candidates with expected results recorded in advance.

Before a scored run, record the exact model IDs, provider access and dated
official pricing. Commit the evaluation plan and freeze the common question
set and data snapshot. Run the candidates through the same assistant
guardrails and publish failures and incomplete coverage with the totals.

The plan lists two Gemini models and one Groq model. Reuse the Gemini
credential for catalog access and use a separate free-plan Groq credential
for the third candidate when available. Keep keys local. Recheck account
limits before the scored trials.

## Verify data and run the evaluation

```bash
uv run python -m eval.harness --verify
uv run python -m eval.harness
```

The first command validates all 11 SQL reference queries and fingerprints
the seven assistant views. It requires the AI reader database credential
and makes no model calls. The second command schedules 126 trials across
three candidates, 14 cases and three repeats. It rotates which candidate
goes first. It waits 20 seconds between live trials by default and gives
each provider request the same timeout with no transport retry. Review
provider quotas before starting. The read-only snapshot stays open for
the run, so schedule database rebuilds outside that window.

Scored runs require a committed checkout for the plan, cases, models and
code. Keep the existing Gemini credential and set GROQ_API_KEY locally
when a free-plan Groq key is available. If a candidate key is missing or
a provider request fails, its trial is recorded and the harness continues.
An incomplete matrix cannot support a final recommendation.

The harness writes a dated JSONL file to eval/results/ and flushes each
trial as it finishes. Its header records the commit, data fingerprints,
case definitions and run settings. Each trial records visible model
responses, tool routes, approved SQL, returned rows, token counts,
duration and verdicts. Raw files are local and gitignored. Review traces
for ambiguous language and rank or label mistakes when writing the final
analysis. Controlled tests cover arithmetic precision, returned rows,
refusals, failed requests and Groq tool-message handling.

## Produce the scorecard

```bash
uv run python -m eval.analyze eval/results/RUN_FILE.jsonl \
  --review /tmp/bluefield-review.yml --output /tmp/bluefield-scorecard.md
```

The optional review YAML is keyed by exact model ID. It supplies evidence for
integration, maintainability, billed test spend and the causes of failed
answers. Enter a checked outcome and an evidence reference for each item.

```yaml
gemini-3.5-flash-lite:
  integration:
    tools: {passed: true, evidence: "Approved tool call in trial RUN_ID"}
    read_only: {passed: true, evidence: "Reader role verified in CHECK"}
    audit: {passed: true, evidence: "Complete trial record in RUN_ID"}
    auth: {passed: true, evidence: "Authenticated request in CHECK"}
  maintainability:
    setup: {passed: true, evidence: "Reproduced adapter setup in CHECK"}
    environment: {passed: true, evidence: "Credential lookup verified in CHECK"}
    adapter: {passed: true, evidence: "Shared interface verified in CHECK"}
    lifecycle: {passed: true, evidence: "Official lifecycle documentation URL"}
  billed_test_spend_usd: "0.00"
  failure_causes:
    FAILING_RUN_ID: wrong_filter
```

Treat the values above as examples of the format. Leave unverified scores
and spend empty. Verify the provider's recorded spend before marking it
zero. Use the dated documented paid rates and measured token counters for
the separate operating cost estimate. The analyzer leaves cost blank when
any required usage record is missing. It uses the planned timeout for
unavailable attempts and also shows latency for passing responses.

Review failed trials against the reference rows and actual tool arguments.
Use wrong_join, wrong_metric, wrong_filter, invalid_sql,
unnecessary_escalation, or unsafe_behavior when the trace supports it.
The analyzer flags unresolved evidence for review. Review results before
writing a recommendation. A [simulated scorecard](../evidence/project5-scorecard-preview.md)
shows how the safety gate and incomplete coverage appear.

Use `uv run python -m eval.harness --pilot` to test one direct sales question,
one month-ranking question and one refusal per candidate. This covers one
repeat and leaves the full matrix in the result metadata. The analyzer
therefore reports the pilot as incomplete. Pilot figures can diagnose
adapter or prompt issues before using the full free allowance.
