"""Run every gold query as agent_ro, save the results, and write a review sheet.

    .venv\\Scripts\\python scripts\\run_gold.py [questions file ...]

Outputs
  eval/gold/<id>.json     columns + rows, the reference answer the agent is scored against
  docs/gold_review.md     question, SQL and result for each question, for human review
Checks
  - every query runs as the read-only role
  - top-N queries have no tie at the cut-off (a tie would make two answers equally right)
"""

import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlagent.db import connect  # noqa: E402

GOLD_DIR = ROOT / "eval" / "gold"
REVIEW = ROOT / "docs" / "gold_review.md"
LIMIT_RE = re.compile(r"\bLIMIT\s+(\d+)\s*;?\s*$", re.IGNORECASE)


def to_json(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def run(conn, sql):
    cur = conn.execute(sql)
    cols = [d.name for d in cur.description]
    return cols, [tuple(to_json(v) for v in row) for row in cur.fetchall()]


def tie_at_cutoff(conn, sql) -> str | None:
    m = LIMIT_RE.search(sql.strip())
    if not m:
        return None
    n = int(m.group(1))
    _, rows = run(conn, LIMIT_RE.sub(f"LIMIT {n + 1}", sql.strip()))
    if len(rows) > n and rows[n - 1][-1] == rows[n][-1]:
        return f"row {n} and row {n + 1} tie on {rows[n][-1]}"
    return None


def md_table(cols, rows, max_rows=15):
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows[:max_rows]:
        out.append("| " + " | ".join(f"{v:,.2f}" if isinstance(v, float) else str(v) for v in r) + " |")
    if len(rows) > max_rows:
        out.append(f"\n... {len(rows) - max_rows} more rows")
    return "\n".join(out)


def main(files):
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    questions = []
    for f in files:
        questions += [q for q in yaml.safe_load(Path(f).read_text(encoding="utf-8")) if "gold_sql" in q]
    questions.sort(key=lambda q: q["id"])

    ids = [q["id"] for q in questions]
    assert len(ids) == len(set(ids)), "duplicate question ids"

    problems = []
    review = ["# Gold answer review", "",
              "Check each result by hand against docs/glossary.md, then set `reviewed: true` "
              "for that question in the YAML file.", ""]
    with connect("agent_ro") as conn:
        for q in questions:
            cols, rows = run(conn, q["gold_sql"])
            if not rows:
                problems.append(f"{q['id']}: no rows")
            if tie := tie_at_cutoff(conn, q["gold_sql"]):
                problems.append(f"{q['id']}: tie at cut-off, {tie}")
            (GOLD_DIR / f"{q['id']}.json").write_text(
                json.dumps({"id": q["id"], "columns": cols, "rows": rows, "ordered": q["ordered"]}, indent=1),
                encoding="utf-8")
            preview = rows[0] if len(rows) == 1 else f"{len(rows)} rows"
            print(f"{q['id']}  {str(preview):<40}  {q['question']}")
            review += [f"## {q['id']} · {q['difficulty']} · {q['split']} · "
                       f"{'reviewed' if q.get('reviewed') else 'not reviewed'}",
                       "", f"**{q['question']}**", "",
                       f"Traps: {', '.join(q['traps'])}", "",
                       "```sql", q["gold_sql"].strip(), "```", "",
                       md_table(cols, rows), ""]

    REVIEW.write_text("\n".join(review), encoding="utf-8")
    print(f"\n{len(questions)} questions, results in {GOLD_DIR.relative_to(ROOT)}, review sheet {REVIEW.relative_to(ROOT)}")
    if problems:
        print("\nPROBLEMS:\n  " + "\n  ".join(problems))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:] or [ROOT / "eval" / "dev.yaml", ROOT / "eval" / "holdout.yaml"])
