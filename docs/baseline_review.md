# Baseline review (dev split, 40 questions)

Run 2026-12-05 with `openai/gpt-oss-120b` on Groq, temperature 0, reasoning effort medium.
Full per-question output: `results/baseline_dev.md` and `.json`. Reproduce with
`.venv\Scripts\python scripts\score.py`.

| Metric | Value |
|---|---|
| Silent wrong rate | 90.0% (36/40) |
| Result accuracy (clear) | 16.7% (4/24) |
| Correct ask or refuse | 0.0% (0/16) |
| Unnecessary ask rate | 0.0% |
| Gave up | 0.0% |
| Avg latency | 6.0 s |
| Avg tokens (in / out) | 512 / 517 |
| Total cost (estimate) | $0.016 |

Every query ran on the first try (1.0 LLM calls per question): no SQL errors. All failures are
queries that run and return a plausible number, which is exactly the "silent wrong" case.

## Ambiguous and unanswerable (16/16 guessed)

Expected: the baseline has no way to ask or refuse, so it answers everything. These are the
questions the ambiguity check (and the refusal path) must fix in Milestone 3–4.

## Clear questions: 20 wrong, by cause

Causes found by reading each query against the glossary (`docs/glossary.md`). Most failures have
more than one.

| Cause | Questions | Count |
|---|---|---|
| Cancelled orders not excluded | every failed question that reads `orders` | 18 |
| Test accounts not excluded | all but C09, C29 | 18 |
| Revenue minus refunds (glossary: refunds are not subtracted from revenue) | C03 C05 C10* C13† C16 C20 C24 C25 C35† | 9 |
| Shipping fees added to revenue (glossary: revenue excludes shipping) | C03 C12 C13† C16 C20 C25 C32 C35† | 8 |
| "Active customer" taken as "not a test account" (glossary: ordered in the last 90 days before the as-of date) | C09 C29 | 2 |
| `current_date` instead of the as-of date 2025-12-31 (returned 0) | C25 | 1 |
| Join fan-out: returns joined to order items, shipping summed per item | C13 C16 C24 | 3 |

\* C10 uses returns correctly (it is a return rate); its error is the missing filters.
† Net revenue does subtract refunds; there the errors are shipping, filters and fan-out.

Questions that need nothing from the glossary were answered correctly: C07 (cancelled orders),
C11 (refunds by reason), C23 (inactive products), C28 (days to return).

## What this says for the safeguards

- **Glossary** should fix most of the clear failures: the two filters, the revenue definition, the
  active-customer definition and the as-of date are all written down there and the baseline never
  sees it. Expect the largest single gain from this one.
- **Result checks** can catch C25 (zero revenue for a period with orders) and fan-out (totals
  larger than the order-level total).
- **Ambiguity check** is the only thing that can move the 16 ambiguous/unanswerable guesses.
- **Answer receipt** does not change values, but it shows the filters used, so a reader could
  spot the missing test/cancelled filters.
