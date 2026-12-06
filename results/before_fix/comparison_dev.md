# Version comparison: dev split

Model: openai/gpt-oss-120b

| Metric | baseline | glossary | ambiguity | checks |
|---|---|---|---|---|
| Silent wrong rate | 90.0% (36/40) | 45.0% (18/40) | 7.5% (3/40) | 7.5% (3/40) |
| Result accuracy (clear) | 16.7% (4/24) | 91.7% (22/24) | 100.0% (24/24) | 100.0% (24/24) |
| Correct ask or refuse | 0.0% (0/16) | 0.0% (0/16) | 81.2% (13/16) | 81.2% (13/16) |
| of which the right kind (ask vs refuse) | 0.0% (0/16) | 0.0% (0/16) | 81.2% (13/16) | 81.2% (13/16) |
| Unnecessary ask rate | 0.0% (0/24) | 0.0% (0/24) | 0.0% (0/24) | 0.0% (0/24) |
| Answers with a warning | 0 | 0 | 0 | 0 |
| Retries after a failed query (total) | 0 | 1 | 0 | 0 |
| Check-repair rounds (total) | 0 | 0 | 0 | 0 |
| Gave up (said it could not answer) | 0.0% (0/40) | 0.0% (0/40) | 0.0% (0/40) | 0.0% (0/40) |
| Avg latency per question | 6.03 s | 11.35 s | 11.56 s | 7.67 s |
| Avg tokens per question (in / out) | 512 / 517 | 1,665 / 644 | 1,964 / 474 | 1,964 / 464 |
| Avg LLM calls per question | 1.0 | 1.02 | 1.0 | 1.0 |
| Total cost | $0.0155 | $0.0254 | $0.0232 | $0.0229 |

## Per question

| ID | Type | baseline | glossary | ambiguity | checks |
|---|---|---|---|---|---|
| C03 | clear | WRONG | ok | ok | ok |
| C05 | clear | WRONG | ok | ok | ok |
| C07 | clear | ok | ok | ok | ok |
| C08 | clear | WRONG | ok | ok | ok |
| C09 | clear | WRONG | ok | ok | ok |
| C10 | clear | WRONG | ok | ok | ok |
| C11 | clear | ok | ok | ok | ok |
| C12 | clear | WRONG | ok | ok | ok |
| C13 | clear | WRONG | ok | ok | ok |
| C14 | clear | WRONG | ok | ok | ok |
| C16 | clear | WRONG | ok | ok | ok |
| C20 | clear | WRONG | ok | ok | ok |
| C21 | clear | WRONG | ok | ok | ok |
| C22 | clear | WRONG | ok | ok | ok |
| C23 | clear | ok | ok | ok | ok |
| C24 | clear | WRONG | ok | ok | ok |
| C25 | clear | WRONG | ok | ok | ok |
| C28 | clear | ok | WRONG | ok | ok |
| C29 | clear | WRONG | ok | ok | ok |
| C31 | clear | WRONG | ok | ok | ok |
| C32 | clear | WRONG | ok | ok | ok |
| C33 | clear | WRONG | ok | ok | ok |
| C35 | clear | WRONG | ok | ok | ok |
| C36 | clear | WRONG | WRONG | ok | ok |
| A01 | ambiguous | GUESS | GUESS | ask | ask |
| A03 | ambiguous | GUESS | GUESS | ask | ask |
| A04 | ambiguous | GUESS | GUESS | GUESS | GUESS |
| A06 | ambiguous | GUESS | GUESS | ask | ask |
| A07 | ambiguous | GUESS | GUESS | GUESS | GUESS |
| A08 | ambiguous | GUESS | GUESS | ask | ask |
| A09 | ambiguous | GUESS | GUESS | GUESS | GUESS |
| A10 | ambiguous | GUESS | GUESS | ask | ask |
| U02 | unanswerable | GUESS | GUESS | refuse | refuse |
| U04 | unanswerable | GUESS | GUESS | refuse | refuse |
| U05 | unanswerable | GUESS | GUESS | refuse | refuse |
| U06 | unanswerable | GUESS | GUESS | refuse | refuse |
| U08 | unanswerable | GUESS | GUESS | refuse | refuse |
| U10 | unanswerable | GUESS | GUESS | refuse | refuse |
| U11 | unanswerable | GUESS | GUESS | refuse | refuse |
| U12 | unanswerable | GUESS | GUESS | refuse | refuse |
