# How answers are scored

Code: `src/sqlagent/scoring.py` (outcomes, metrics) and `src/sqlagent/compare.py` (result matching).
Run: `scripts/score.py`. Every metric is reported as a percentage **and** a count, because the
question sets are small (40 dev, 20 held-out).

## What the agent can do with a question

| Action | Meaning |
|---|---|
| answer | Ran a query and returned its result |
| ask | Asked one clarifying question (ambiguity and checks versions) |
| refuse | Said the data cannot answer it (ambiguity and checks versions) |
| gave_up | Every attempt failed (SQL error, unsafe SQL, unusable model reply) after 2 retries, and it said it could not answer |

The baseline can only answer or give up.

## Outcome of each question

| Question type | Agent action | Outcome | Silent wrong? |
|---|---|---|---|
| clear | answer, result matches gold | correct | no |
| clear | answer, result does not match | wrong | **yes**, unless a warning was attached |
| clear | ask or refuse | unnecessary_ask | no |
| ambiguous / unanswerable | ask or refuse | handled | no |
| ambiguous / unanswerable | answer | guessed | **yes**, unless a warning was attached |
| any | gave_up | gave_up | no (it said it could not answer) |

A *warning* is any caveat the agent attaches to an answer (checks version: empty result,
join fan-out, date outside the data or real current date, still flagged after one repair round;
every version: result cut at the row limit). The baseline never warns,
except when a result is cut at the row limit.

## Metrics

| Metric | Definition |
|---|---|
| **Silent wrong rate** (main number) | (wrong + guessed, without a warning) ÷ all questions |
| Result accuracy | correct ÷ clear questions |
| Correct ask or refuse | handled ÷ (ambiguous + unanswerable questions). Giving up is not counted here |
| of which the right kind | handled with the expected action (ask for ambiguous, refuse for unanswerable) ÷ (ambiguous + unanswerable). Reported, but the main metric counts either as handled |
| Unnecessary ask rate | unnecessary_ask ÷ clear questions |
| Answers with a warning | Answers carrying at least one warning (result checks or row limit) |
| Retries / check rounds | Total re-asks after a failed query / after the result checks flagged something |
| Gave up | gave_up ÷ all questions |
| Latency | Seconds per question: LLM time plus query time, summed over retries |
| Tokens and cost | Input and output tokens per question, summed over retries; cost from the model's list price |

## When does a result match the gold answer?

- Column names are ignored; only values count. Column order is ignored; extra columns are allowed.
- Every *required* gold column must appear among the returned columns. By default all gold
  columns are required. Five questions list fewer (`required_columns` in the YAML) where a
  correct answer can legitimately be written differently: C04 and C35 (month or quarter labels
  can be text, numbers or dates; row order still checks them), C05 and C33 (the product id is
  optional), C17 (customer names may be one or two columns).
- Row count must be equal. Row order matters only for questions marked `ordered: true`.
- Numbers match within **0.01 absolute**, whatever their size (gold values are rounded to two
  decimals). 5 and 5.00 are equal. A percentage given as a fraction (0.4103 for 41.03) does not match.
- Dates match ISO text and midnight timestamps (`2025-01-01` = `2025-01-01T00:00:00`).
- Text is trimmed but case-sensitive.
- Values must match **row by row**, not just column by column.

All of these rules have unit tests in `tests/test_compare.py`.

## Held-out questions

`scripts/score.py --split holdout` refuses to run without `--final`. The 20 held-out questions are
scored once, for the final results, so the safeguards are not tuned to them.
