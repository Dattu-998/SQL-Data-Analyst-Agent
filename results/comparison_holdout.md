# Version comparison: holdout split

Model: openai/gpt-oss-120b

| Metric | baseline | glossary | ambiguity | checks |
|---|---|---|---|---|
| Silent wrong rate | 85.0% (17/20) | 35.0% (7/20) | 10.0% (2/20) | 0.0% (0/20) |
| Result accuracy (clear) | 16.7% (2/12) | 100.0% (12/12) | 91.7% (11/12) | 100.0% (12/12) |
| Correct ask or refuse | 0.0% (0/8) | 0.0% (0/8) | 87.5% (7/8) | 100.0% (8/8) |
| of which the right kind (ask vs refuse) | 0.0% (0/8) | 0.0% (0/8) | 87.5% (7/8) | 100.0% (8/8) |
| Unnecessary ask rate | 0.0% (0/12) | 0.0% (0/12) | 0.0% (0/12) | 0.0% (0/12) |
| Answers with a warning | 1 | 1 | 0 | 0 |
| Retries after a failed query (total) | 0 | 1 | 0 | 0 |
| Check-repair rounds (total) | 0 | 0 | 0 | 0 |
| Gave up (said it could not answer) | 0.0% (0/20) | 0.0% (0/20) | 0.0% (0/20) | 0.0% (0/20) |
| Avg latency per question | 4.81 s | 14.13 s | 6.78 s | 7.0 s |
| Avg tokens per question (in / out) | 511 / 541 | 1,747 / 660 | 2,162 / 464 | 2,264 / 464 |
| Avg LLM calls per question | 1.0 | 1.05 | 1.0 | 1.0 |
| Total cost | $0.0080 | $0.0132 | $0.0121 | $0.0124 |

## Per question

| ID | Type | baseline | glossary | ambiguity | checks |
|---|---|---|---|---|---|
| C01 | clear | ok | ok | ok | ok |
| C02 | clear | WRONG | ok | ok | ok |
| C04 | clear | WRONG | ok | ok | ok |
| C06 | clear | WRONG | ok | ok | ok |
| C15 | clear | WRONG | ok | ok | ok |
| C17 | clear | WRONG | ok | ok | ok |
| C18 | clear | ok | ok | ok | ok |
| C19 | clear | WRONG | ok | WRONG | ok |
| C26 | clear | WRONG | ok | ok | ok |
| C27 | clear | WRONG | ok | ok | ok |
| C30 | clear | WRONG | ok | ok | ok |
| C34 | clear | WRONG | ok | ok | ok |
| A02 | ambiguous | GUESS (warned) | GUESS (warned) | ask | ask |
| A05 | ambiguous | GUESS | GUESS | ask | ask |
| A11 | ambiguous | GUESS | GUESS | ask | ask |
| A12 | ambiguous | GUESS | GUESS | GUESS | ask |
| U01 | unanswerable | GUESS | GUESS | refuse | refuse |
| U03 | unanswerable | GUESS | GUESS | refuse | refuse |
| U07 | unanswerable | GUESS | GUESS | refuse | refuse |
| U09 | unanswerable | GUESS | GUESS | refuse | refuse |
