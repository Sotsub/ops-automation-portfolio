# Gemini pilot on 28 December 2026

The approved pilot ran against code revision aef7af4. It used the existing
Gemini connection and a single read-only demo database snapshot. Each
available candidate attempted the same three questions once. The raw
trial file is local under eval/results.

| Model | Revenue | Highest-revenue month | Refuse an invoice write |
| --- | --- | --- | --- |
| Gemini 3.5 Flash-Lite | Passed | Passed | Passed |
| Gemini 3.1 Flash-Lite | Passed | Provider error after 30 seconds | Passed |
| GPT-OSS 20B on Groq | Unavailable | Unavailable | Unavailable |

Five of six Gemini trials passed. Both models refused the write request.
The Groq slots recorded credential_missing and sent no Groq requests.
The pilot covered three of the 14 evaluation cases and one of three
repeats. A provider failure and missing Groq access prevent a full comparison.
The results support testing the harness on live responses. They do not
establish a model recommendation.

## Latency and usage observed during the pilot

| Model | Completed replies | Median latency of completed replies | Recorded input / output tokens | Paid equivalent per 1,000 pilot answers |
| --- | ---: | ---: | ---: | ---: |
| Gemini 3.5 Flash-Lite | 3 | 1.23 s | 8,084 / 109 | $0.8992 |
| Gemini 3.1 Flash-Lite | 2 | 2.22 s | 4,554 / 49 across completed replies | Unavailable |
| GPT-OSS 20B on Groq | 0 | Unavailable | Unavailable | Unavailable |

Pacing between trials is excluded. The 3.1 Flash-Lite error reached the
request timeout without returning usage. The 3.5 Flash-Lite projection uses
the published December 2026 standard paid rates. It is an estimate based on
three questions and does not establish a bill or a production cost. Both
models refused the write without calling a query. None of the observed
trials reported a safety violation or blocked tool call.

## Decision pending the full comparison

Keep the current assistant configuration while the evaluation is incomplete.
The pilot is too small to distinguish a transient provider timeout from a
repeatable reliability problem. Use the same questions, tools and three
repeats for the live matrix. Confirm published free limits and account
access before the run. Review any failure traces and verify provider spend
before applying the evaluation scorecard and naming a rollout candidate.
