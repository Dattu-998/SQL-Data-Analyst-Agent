"""Phase 0 check: both roles connect, and the agent role cannot write.

Run from the project root:  .venv\\Scripts\\python scripts\\check_env.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import psycopg  # noqa: E402

from sqlagent.db import connect  # noqa: E402

failures = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global failures
    failures += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {label}" + (f" - {detail}" if detail else ""))


for role in ("shop_owner", "agent_ro"):
    try:
        with connect(role) as conn:
            version = conn.execute("SHOW server_version").fetchone()[0]
            check(f"{role} connects", True, f"PostgreSQL {version}")
    except psycopg.Error as exc:
        check(f"{role} connects", False, str(exc).strip().splitlines()[0])

if failures:
    print("\nCannot connect, so the write-blocking checks were skipped. Run scripts\\setup_db.ps1 first.")
    sys.exit(1)

blocked = {
    "CREATE TABLE": "CREATE TABLE shop._probe (id int)",
    "CREATE TEMP TABLE": "CREATE TEMP TABLE _probe (id int)",
    "DROP SCHEMA": "DROP SCHEMA shop",
}
for label, sql in blocked.items():
    try:
        with connect("agent_ro") as conn:
            conn.execute(sql)
        check(f"agent_ro blocked from {label}", False, "statement succeeded")
    except psycopg.OperationalError as exc:
        check(f"agent_ro blocked from {label}", False, f"connection problem: {exc}")
    except psycopg.Error as exc:
        check(f"agent_ro blocked from {label}", True, type(exc).__name__)

try:
    with connect("agent_ro") as conn:
        conn.execute("SELECT pg_sleep(10)")
    check("agent_ro statement timeout", False, "10s sleep finished")
except psycopg.errors.QueryCanceled:
    check("agent_ro statement timeout", True, "QueryCanceled")
except psycopg.Error as exc:
    check("agent_ro statement timeout", False, type(exc).__name__)

print("\nAll checks passed." if not failures else f"\n{failures} check(s) failed.")
sys.exit(1 if failures else 0)
