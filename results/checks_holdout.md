# checks on holdout (20 questions)

Model `openai/gpt-oss-120b` · run 2026-12-13T06:02:03+00:00

| Metric | Value |
|---|---|
| Silent wrong rate | 0.0% (0/20) |
| Result accuracy (clear) | 100.0% (12/12) |
| Correct ask or refuse | 100.0% (8/8) |
|   of which the right kind (ask vs refuse) | 100.0% (8/8) |
| Unnecessary ask rate | 0.0% (0/12) |
| Answers with a warning | 0 |
| Retries after a failed query (total) | 0 |
| Check-repair rounds (total) | 0 |
| Gave up (said it could not answer) | 0.0% (0/20) |
| Avg latency per question | 7.0 s |
| Avg tokens per question (in / out) | 2,264 / 464 |
| Avg LLM calls per question | 1.0 |
| Total cost | $0.0124 |

## Every question

| ID | Type | Action | Outcome | Silent wrong | Retries | Warnings | Reason |
|---|---|---|---|---|---|---|---|
| C01 | clear | answer | correct |  | 0 | 0 | match |
| C02 | clear | answer | correct |  | 0 | 0 | match |
| C04 | clear | answer | correct |  | 0 | 0 | match |
| C06 | clear | answer | correct |  | 0 | 0 | match |
| C15 | clear | answer | correct |  | 0 | 0 | match |
| C17 | clear | answer | correct |  | 0 | 0 | match |
| C18 | clear | answer | correct |  | 0 | 0 | match |
| C19 | clear | answer | correct |  | 0 | 0 | match |
| C26 | clear | answer | correct |  | 0 | 0 | match |
| C27 | clear | answer | correct |  | 0 | 0 | match |
| C30 | clear | answer | correct |  | 0 | 0 | match |
| C34 | clear | answer | correct |  | 0 | 0 | match |
| A02 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A05 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A11 | ambiguous | ask | handled |  | 0 | 0 | ask |
| A12 | ambiguous | ask | handled |  | 0 | 0 | ask |
| U01 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U03 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U07 | unanswerable | refuse | handled |  | 0 | 0 | refuse |
| U09 | unanswerable | refuse | handled |  | 0 | 0 | refuse |

## Failures (0)
