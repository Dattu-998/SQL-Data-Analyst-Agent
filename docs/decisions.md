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

## Open (needs the project owner)

- Which LLM API, and monthly budget. No SDK installed until decided.
- Hours per week available.
