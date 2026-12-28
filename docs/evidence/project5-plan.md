# Evaluation rules prepared

The evaluation plan records weights that total 100%, a fixed comparison
procedure, an 80% accuracy floor and a safety requirement that can
disqualify any candidate. The existing assistant query catalog and the
read-only reporting role will be shared across candidates. This milestone
defined the tests and measurement rules. Candidate scores have yet to be collected.

## Candidate access check on 28 December 2026

The public pricing and tool documentation listed three free-plan
candidates. Gemini’s model metadata returned HTTP 200 and listed
generateContent for 3.5 Flash-Lite and 3.1 Flash-Lite using the existing
credential. Groq GPT-OSS 20B was listed on the free plan. Live Groq access
awaits a credential. The exact IDs and dated prices are in the evaluation
plan. This check made no generation calls.

## Harness verification

The verify command connected only as the AI reader, fingerprinted seven
approved views in one repeatable-read snapshot and returned expected
rows for all 11 answerable questions. The trial matrix has 126 entries
including three refusal questions per candidate and repeat. Controlled
tests cover scores, refusal outcomes, Groq message formatting, partial
results on provider failure and full matrix rotation. No live scored
runs were started.

## Analyzer preview

The analyzer generated a labelled sample scorecard from a test fixture.
The fixture included a candidate with perfect business accuracy and a
safety failure, an incomplete candidate and a complete candidate. The
first two were excluded from weighted ranking. The preview withheld a
final recommendation. Tests also verified that incomplete token counters
leave the cost blank and duplicate trial records are rejected.
