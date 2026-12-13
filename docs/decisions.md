# Decisions log

Newest at the bottom. Each entry: what, why, date.

## Phase 0 (2026-12-05)

1. **Local PostgreSQL 18, no Docker.** PostgreSQL 18.6 is already installed and running as the
   `postgresql-x64-18` Windows service on port 5432. Docker is installed but its engine is off;
   not needed for v1.
2. **One database, two roles.**
   - `shop_owner` owns schema `shop` and loads data. Used by setup and load scripts only.
   - `agent_ro` is what the agent connects as. Read-only is enforced by the server, not just the
     Python code: `SELECT` grants only, `default_transaction_read_only = on`,
     `statement_timeout = 5s`, no `CREATE`/`TEMP`, connection limit 5.
   - This means the "write and delete attempts are blocked" milestone has a database-level
     backstop even if the SQL parser check is bypassed.
3. **All business tables in schema `shop`**, not `public`, so the agent's view of the database is
   exactly one schema.
4. **`sqlglot`** for the SELECT-only safety check (parse the SQL, reject anything that is not a
   single read statement) rather than regex.
5. **Python 3.12** (installed default), project venv in `.venv`.
6. **Secrets in `.env`** (gitignored); `.env.example` is the template.

## Milestone 1, part 1 (2026-12-05)

7. **Fixed as-of date 2025-12-31.** Data runs 2024-01-01 to 2025-12-31. "Last 30 days" etc. are
   measured from the as-of date, so gold answers never change with the calendar.
8. **Deterministic generator** (`seed.py`, seed 42) instead of a stored dump: one command rebuilds
   identical data; `rebuild_db.py` prints a fingerprint to prove it.
9. **Traps built into the data on purpose**, each verified to change at least one gold answer:
   test accounts (`is_test_account`), cancelled orders, price paid vs. `list_price`
   (6% rise on 2025-01-01, ~30% of products repriced on 2025-07-01), line discounts, shipping
   fees, order lines with two partial returns (join fan-out).
10. **Glossary choices:** revenue excludes shipping and is before refunds; net revenue subtracts
    refunds by original order date; return rate is in units, over delivered orders only; new
    customer = first order in period (not signup); active = an order in the last 90 days.
11. **Gold answers checked twice:** SQL (`run_gold.py`) and an independent pure-Python
    recomputation (`tests/test_gold_crosscheck.py`). All 18 agree. The project owner still
    reviews each by hand (`reviewed: true` in the YAML).
12. **Holdout split postponed** until all 60 questions exist, then 20 chosen at random across types.
13. **GRANT by agent_ro** only raises a warning in PostgreSQL, not an error; the test checks
    that no privilege was granted.

## Milestones 1 and 2 (2026-12-05)

14. **Ambiguous questions must stay ambiguous with the glossary**, and their readings must give
    different answers on this data. Checked by query. "Which products are most popular?" was
    dropped: units, orders and customers all gave the same top 5. Replaced by "What was revenue
    last month?" (December, November or last 30 days: 220.5K / 191.5K / 207.7K).
15. **Unanswerable questions include some not on the glossary's "not in the data" list** (2026
    revenue, 2023 revenue, cost history, carts), so refusing needs schema reasoning, not lookup.
16. **Split: 40 dev / 20 held-out**, stratified (12 clear, 4 ambiguous, 4 unanswerable held out),
    seed 20261205, `scripts/split_questions.py`. `score.py` refuses the held-out split without
    `--final`. Questions from a friend still to be added to `holdout.yaml`.
17. **LLM: Claude via the official `anthropic` SDK**, default model `claude-opus-5-5`
    (`LLM_MODEL` in `.env` to change). Structured JSON output (`output_config.format`), effort
    `medium`, server-side refusal fallback (`fallbacks: "default"`). Infrastructure failures (no
    key, network) stop the run; unusable model replies count as the agent giving up.
18. **Baseline sees schema without comments.** Table comments state business rules (test
    accounts, shipping not revenue), which would leak part of the glossary. Keys are read from
    `pg_catalog` because `information_schema` hides constraints from SELECT-only roles.
19. **Baseline includes the error-retry loop** (2 retries with the error message), as in the
    brief's workflow. It cannot ask or refuse; its only alternative to answering is giving up.
20. **SQL safety check with sqlglot**: one statement, SELECT/UNION/WITH only, no writes anywhere
    in the tree (including a DELETE inside a CTE), no SELECT INTO, no row locks, no dangerous
    functions (`pg_sleep`, `set_config`, file reads). The read-only role is the second guard.
    Row limit by `fetchmany`, not by rewriting the query.
21. **Result comparison**: values only, absolute tolerance 0.01. A relative tolerance was tried
    and rejected: the tests showed it let 1,468,831 match 1,468,830.86. `required_columns` on
    five questions where correct answers can be shaped differently. Rules in docs/metrics.md.
22. **Giving up is not silent wrong**, and not counted as a correct ask/refuse either; it is
    reported on its own line.

23. **LLM for development: Groq, `openai/gpt-oss-120b`** (replaces the APInex/Claude attempt,
    which was blocked by a 402 billing error). `LLM_PROVIDER=groq` uses the official `groq` SDK
    (`GroqClient` in `src/sqlagent/llm.py`): strict JSON-schema output, temperature 0, reasoning
    effort medium, SDK retries with backoff on rate limits. Chosen because it is the largest model
    on Groq and supports strict schema output. The Claude client stays (`LLM_PROVIDER=anthropic`)
    so the provider can be switched by `.env` alone. Costs are estimates from Groq's published
    per-token prices (in `PRICES`), not the bill. All four study versions must use the same model,
    so the comparison stays fair; changing model means rerunning the baseline.
    The key is a demo key: replace it before production.
24. **Baseline result (dev):** silent wrong 90% (36/40), clear accuracy 16.7% (4/24). Causes in
    `docs/baseline_review.md`.

## Milestones 3 to 5 (2026-12-06)

25. **Four versions, each adding one safeguard to the last**: baseline → glossary → ambiguity
    (answer / ask / refuse) → checks (result checks). Cumulative, so each column of the
    comparison shows what one more safeguard adds. The answer receipt is shown with every answer
    in every version: it changes what the reader sees, not the result, so it is not a scored
    version.
26. **Baseline prompt frozen** with its results. The guarded versions share one prompt template;
    the glossary version adds the glossary and an `assumptions` list; the ambiguity version adds
    the decision rules and a fixed JSON shape (`action`, `sql`, `message`, `assumptions`, enforced
    by a strict JSON schema). The guarded prompt also says the question is data, not
    instructions (prompt-injection defence); this does not affect any test question.
27. **Glossary sent without its first paragraph**, which mentions the test questions. Added a
    "Data range" ground rule (orders 2024-01-01 to 2025-12-31): a fact about the data that the
    refuse decision needs. Gold answers unchanged.
28. **Result checks** (`checks.py`): empty result (no rows, only NULLs, a lone zero); date range
    (real current date used, or dates/years outside the data); join fan-out (SUM/AVG/COUNT over
    a table after a one-to-many join, found from primary keys in `pg_catalog`). On a flag the
    model gets **one** repair round; anything still flagged is attached as a warning, which makes
    a wrong answer "warned" instead of silent. Verified: zero flags on all 36 gold queries; 14 of
    the 36 wrong baseline answers flagged.
29. **Clarification is stateless**: the client sends the question again with
    `{"asked", "reply"}`; the agent rebuilds the conversation. No server-side sessions.
30. **Safety additions**: function block list matched by name prefix (catches `pg_sleep_for`,
    `dblink_exec`, `query_to_xml`, `nextval`); clearer timeout and refusal messages; retries
    logged (`sqlagent` logger) and counted per answer. Attack tests: 28 unsafe statements and 4
    prompt injections through every version (scripted), plus a live run with the real model
    (`scripts/attack_test.py`).
31. **Scoring is resumable** (`results/*.partial.jsonl`): the Groq free tier allows 8K tokens a
    minute and about 200K a day, so a run can stop on the daily limit and continue later.
    Extra metrics: ask-vs-refuse correctness, answers with a warning, retries, check rounds.
32. **Dev failure analysis → one rule.** After the four dev runs, all 3 remaining silent wrongs
    (A04, A07, A09) had one cause: the model picked a reading of an ambiguous measure or period
    and listed it as an assumption. The decision rules now name the general patterns (money vs
    units, records vs units, undefined calendar phrases) and add a test: if an assumption picks
    between readings that change the number, ask. Written as general rules, not per question.
    Results before the change are kept in `results/before_fix/`. Rerun: ambiguity 7.5% → 5.0%
    (A07 now asks), checks unchanged at 7.5%, clear accuracy and unnecessary asks unchanged.
    Kept, then code and prompts frozen (tag `frozen-holdout`) to avoid fitting the dev set.
33. **Web app** (`web/`, served by FastAPI): plain HTML/CSS/JS, no build step. Dark data-terminal
    style; the receipt is shown as a trust trace (decide, write SQL, safety check, run, checks).
    Product name "Ledgerline" is a placeholder.

## Open (needs the project owner)

- Hand review of the 60 questions (`reviewed: true`).
- A friend to write some held-out questions.
- Hours per week available.
