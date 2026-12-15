# SQL Data Analyst Agent

Ask a question about a shop's PostgreSQL database in plain words. The agent decides whether to
**answer** it (one read-only query, with a receipt of what it read and assumed), **ask** one
clarifying question, or **refuse** because the data cannot answer it. The project also measures
how often it is *confidently wrong*, and which safeguards bring that down.

**Live demo: https://sql-analyst-agent-wine.vercel.app**

![Evaluation results: silent wrong answers fall from 90% to 5%](docs/screenshot-results.jpg)

![Ask screen](docs/screenshot-ask.jpg)

## The problem

A text-to-SQL model that writes valid SQL is easy. One that is right is not: given only the schema,
the model has to guess what "revenue" or "active customer" means, whether test accounts and
cancelled orders count, which period "last month" is, and whether a join has just doubled every
row. A wrong answer that looks right is worse than no answer. So the main metric here is the
**silent wrong rate**: the share of questions where the agent returned a wrong number, or guessed
on a question it should have asked about or refused, with no warning.

## Design

```
question ─► decide ──► answer ─► write SQL ─► safety check ─► run read-only ─► result checks ─► answer + receipt
              │                     ▲              │                              │
              ├─► ask (one question)│              └── retry with the error (≤2) ─┘ repair once, else warn
              └─► refuse (what's missing)
```

| Layer | What it does | Where |
|---|---|---|
| Business glossary | Defines revenue, customer, active, order, periods, return rate; tells the model which rows count | `docs/glossary.md` |
| Answer / ask / refuse | Fixed JSON decision before any SQL; one clarifying question; a clarification reply continues the same question | `src/sqlagent/agent.py` |
| Safety check | Exactly one `SELECT` (parsed with sqlglot), no writes, no `pg_sleep`/`dblink`/`set_config`/file or large-object functions | `src/sqlagent/executor.py` |
| Read-only execution | Separate `agent_ro` role, read-only transaction, 5 s statement timeout, 500-row cap, plain error messages | `src/sqlagent/executor.py` |
| Retries | A failing query goes back to the model with the error, at most 2 times; each retry is logged | `src/sqlagent/agent.py` |
| Result checks | Empty or all-zero results, dates outside the data range, and duplicate rows from one-to-many joins (fan-out) | `src/sqlagent/checks.py` |
| Answer receipt | SQL, tables, filters, assumptions and check results on every answer | `src/sqlagent/receipt.py` |

Four versions are scored on the same questions, each adding one safeguard to the one before:
**baseline** (schema only) → **glossary** → **ambiguity** (answer / ask / refuse) → **checks** (result
checks with one repair round; anything still flagged is returned with a warning, which makes the
answer not silent). How each answer is scored: [docs/metrics.md](docs/metrics.md). Why things are
built the way they are: [docs/decisions.md](docs/decisions.md).

## Results

Model `openai/gpt-oss-120b` on Groq, temperature 0. Dev split, 40 questions (24 clear, 8 ambiguous,
8 unanswerable). Source: `results/comparison_dev.md`.

| Metric | baseline | glossary | ambiguity | checks |
|---|---|---|---|---|
| **Silent wrong rate** | **90.0%** (36/40) | **45.0%** (18/40) | **5.0%** (2/40) | **7.5%** (3/40) |
| Result accuracy (clear) | 16.7% (4/24) | 91.7% (22/24) | 100.0% (24/24) | 100.0% (24/24) |
| Correct ask or refuse | 0.0% (0/16) | 0.0% (0/16) | 87.5% (14/16) | 81.2% (13/16) |
| Unnecessary ask rate | 0.0% (0/24) | 0.0% (0/24) | 0.0% (0/24) | 0.0% (0/24) |
| Answers with a warning | 0 | 0 | 0 | 1 |
| Retries after a failed query | 0 | 1 | 0 | 0 |
| Avg tokens per question (in / out) | 512 / 517 | 1,665 / 644 | 2,060 / 489 | 2,119 / 501 |
| Avg latency per question | 6.0 s | 11.4 s | 10.7 s | 9.9 s |

What the numbers say:

- **The glossary does most of the work on clear questions** (16.7% → 91.7%). The baseline's
  wrong answers were nearly all plausible SQL with the wrong business rules: test accounts
  included, cancelled orders counted, today's list price instead of the price paid
  ([docs/baseline_review.md](docs/baseline_review.md)).
- **Letting the model ask or refuse removes most of the rest** (45% → 5–7.5%), with no
  unnecessary questions on the 24 clear ones.
- **The result checks did not lower the dev score.** By the time they run, the glossary has
  already fixed the queries they would catch. Run on the baseline's answers they flag fan-out and
  date errors in C13, C16, C24, C25 and C35, with no false alarm on any of the 36 gold queries
  (`tests/test_checks.py`). In the live run they raised one false alarm: C36 was answered
  correctly, but a CTE that repeats orders (deduplicated later in the query) was flagged, survived
  the repair round, and came back with a warning. The ambiguity/checks gap (2 vs 3 silent wrongs)
  is one question, A07, answered differently in two runs of the same prompt: noise, not an effect
  of the checks.

### What still fails

Every remaining silent wrong has one cause: **an ambiguous question answered with a guess**
instead of a clarifying question.

| Question | Why it is ambiguous | What the agent did |
|---|---|---|
| A04 What was our average order size in 2025? | money or units | assumed revenue per order (both versions) |
| A09 How many returns did we have in 2025? | return records or units returned | counted return records (both versions) |
| A07 What was revenue last month? | December, November or last 30 days | asked in ambiguity; assumed November in checks |

In each case the model wrote its choice down as an "assumption", so the receipt shows the guess,
but the score counts it as silent. After the first dev runs (kept in `results/before_fix/`) the
decision rules gained one general test: if an assumption picks between readings that give
different numbers, ask instead. On the rerun it fixed A07 in one version and broke nothing
(clear accuracy and unnecessary asks unchanged), a gain within run-to-run noise. Tuning further on
these 40 questions would only fit them, so code and prompts were frozen there (git tag
`frozen-holdout`) and the held-out split was scored once.

### Held-out

20 questions (12 clear, 4 ambiguous, 4 unanswerable) never used while building, scored once with
the frozen code and prompts (tag `frozen-holdout`). Source: `results/comparison_holdout.md`.

| Metric | baseline | glossary | ambiguity | checks |
|---|---|---|---|---|
| **Silent wrong rate** | **85.0%** (17/20) | **35.0%** (7/20) | **10.0%** (2/20) | **0.0%** (0/20) |
| Result accuracy (clear) | 16.7% (2/12) | 100.0% (12/12) | 91.7% (11/12) | 100.0% (12/12) |
| Correct ask or refuse | 0.0% (0/8) | 0.0% (0/8) | 87.5% (7/8) | 100.0% (8/8) |
| Unnecessary ask rate | 0.0% (0/12) | 0.0% (0/12) | 0.0% (0/12) | 0.0% (0/12) |

The held-out set confirms the dev pattern: the glossary fixes the clear questions, and letting the
model ask or refuse fixes most of the rest, with no unnecessary questions. The gap between the
ambiguity and checks versions (2 vs 0) is **not** evidence for the result checks: they made no
repair round and raised no warning on held-out. The two questions (C19 answered wrongly, A12
"revenue by region" answered with a guess) simply came out differently in separate runs. On 20
questions one question is 5 points; read the last two columns as equal.

## Live demo

**https://sql-analyst-agent-wine.vercel.app** (web app on Vercel, API on Render, data in Supabase;
see [docs/deploy.md](docs/deploy.md)).
The API sleeps after 15 minutes idle on the free plan, so the first visit can take about a
minute (the page says so while it wakes). Each address can ask 20 questions an hour, and a
repeated question is served from a saved answer without a model call.

## Try it locally

The web app (FastAPI serves the API and the page):

```powershell
.\.venv\Scripts\uvicorn sqlagent.api:app --app-dir src --port 8000
```

Open http://localhost:8000. **Ask** has the question box, the four versions, example questions for
each outcome, the answer, the receipt with the trust trace (decide → write SQL → safety check →
run read-only → result checks), and a session table to compare versions on the same question.
**Results** shows the saved runs: the silent wrong rate per version, every measure, and a matrix
of every question × version (click a cell for its SQL and reason). **Glossary** shows the
definitions the agent follows. API reference at http://localhost:8000/docs.

```
POST /ask  {"question": "...", "version": "checks", "clarification": {"asked": "...", "reply": "..."} | null}
GET  /health · /api/schema · /api/results?split=dev|holdout · /api/glossary
```

A Streamlit version of the demo is in `app/streamlit_app.py`.

## Setup (Windows)

1. Python 3.12 and PostgreSQL 16+ (tested on 18).
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python -m pip install -r requirements.lock
   ```
2. Copy `.env.example` to `.env`. Set the two role passwords to anything you like and
   `LLM_API_KEY` to a Groq key (https://console.groq.com). For Claude instead, set
   `LLM_PROVIDER=anthropic` and an Anthropic key. `.env` is gitignored; never commit it.
3. Create the database and roles (asks for the `postgres` password):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\setup_db.ps1
   ```
4. Check the connections, and that the agent role cannot write:
   ```powershell
   .\.venv\Scripts\python scripts\check_env.py
   ```
5. Build the tables and load the data. Same data every time; expected fingerprint
   `56ba4b4dbec0088f4bf826410136d2c5`.
   ```powershell
   .\.venv\Scripts\python scripts\rebuild_db.py
   ```
6. Run the tests (no API key needed; the LLM is scripted):
   ```powershell
   .\.venv\Scripts\python -m pytest
   ```

## Scoring

| Command | What it does |
|---|---|
| `python scripts\score.py --llm oracle --version checks` | Pipeline check with no API key: the "oracle" returns the gold answers, so every measure must be 100% |
| `python scripts\score.py --version glossary` | Scores one version on the 40 dev questions; saves `results/glossary_dev.json` and `.md` |
| `python scripts\score.py --ids C03,A04 --show -v` | A few questions, printing SQL, result, retries and check rounds; not saved |
| `python scripts\compare_versions.py` | The table above, from the saved runs |
| `python scripts\run_queue.py ambiguity:dev checks:dev` | Several runs in a row; waits out daily token limits and resumes |
| `python scripts\attack_test.py` | Prompt-injection questions through the real agent; checks the data fingerprint is unchanged |

Runs are resumable: an interrupted run continues from the last finished question.
The free Groq tier allows about 200,000 tokens a day, roughly two full 40-question runs.

## Data and questions

Synthetic shop, 2024-01-01 to 2025-12-31, as of 2025-12-31: about 2,000 customers, 120 products,
15,400 orders, 27,900 order lines, 1,750 returns, generated with a fixed seed
(`src/sqlagent/seed.py`). It contains the traps that make wrong-but-plausible SQL easy: internal
test accounts, cancelled orders, price paid vs. list price, line discounts, shipping fees, and
order lines with two returns.

60 questions written before the agent: 36 clear (each with gold SQL and a saved result),
12 ambiguous (what is unclear, and the expected clarifying question), 12 unanswerable (which data
is missing). Dev: 40 (`eval/dev.yaml`); held-out: 20 (`eval/holdout.yaml`). Every gold answer is
computed twice, by its SQL and independently in Python (`tests/test_gold_crosscheck.py`).

## Layout

```
app/           Streamlit demo
db/            roles, database and schema SQL
docs/          glossary, metrics, decisions, baseline review, gold review sheet
eval/          dev and held-out questions, gold results
results/       saved scoring runs and comparisons
scripts/       setup, rebuild, scoring, comparison, attack test
src/sqlagent/  agent, LLM clients, safety check and executor, result checks, receipt, scoring, API
tests/         pytest (250 tests)
web/           the web app (plain HTML, CSS and JS, no build step)
```

## Limitations

- One synthetic database and 60 questions. The rates above are on 40 questions, so one question
  is 2.5 points; read differences of a question or two as noise.
- One model at temperature 0. Repeated runs still vary a little (a hard join question can pass in
  one run and fail in the next).
- The ambiguity labels are one person's judgement; some "ambiguous" questions have a defensible
  default (for example "last month" as the last complete month).
- The result checks are heuristics: fan-out detection reads the query's structure and the primary
  keys, so a fan-out hidden behind unusual SQL can pass.
- The baseline was scored once with its frozen prompt and was not rerun after later changes,
  which did not touch it.
- No user accounts, one database, no dashboards. Not hardened for public hosting.
