"""Side-by-side table of the saved runs, one column per version.

    .venv\\Scripts\\python scripts\\compare_versions.py              # dev
    .venv\\Scripts\\python scripts\\compare_versions.py --split holdout

Reads results/<version>_<split>.json and writes results/comparison_<split>.md: the metrics, and
for each question the outcome in every version, so changes between versions are visible.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlagent.agent import VERSIONS  # noqa: E402
from sqlagent.scoring import metrics_table  # noqa: E402

SHORT = {"correct": "ok", "wrong": "WRONG", "guessed": "GUESS", "handled": "ok",
         "unnecessary_ask": "over-ask", "gave_up": "gave up"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev", "holdout"])
    args = ap.parse_args()

    runs = {}
    for v in VERSIONS:
        path = ROOT / "results" / f"{v}_{args.split}.json"
        if path.exists():
            runs[v] = json.loads(path.read_text(encoding="utf-8"))
    if not runs:
        sys.exit(f"no saved runs for {args.split}")
    versions = list(runs)
    models = {r["model"] for r in runs.values()}

    md = [f"# Version comparison: {args.split} split", "",
          f"Model: {', '.join(sorted(models))}" + ("  **(different models: not comparable)**" if len(models) > 1 else ""),
          "", "| Metric | " + " | ".join(versions) + " |", "|---|" + "---|" * len(versions)]
    tables = {v: dict(metrics_table(runs[v]["metrics"])) for v in versions}
    for metric in tables[versions[0]]:
        md.append(f"| {metric.strip()} | " + " | ".join(tables[v].get(metric, "") for v in versions) + " |")

    md += ["", "## Per question", "", "| ID | Type | " + " | ".join(versions) + " |",
           "|---|---|" + "---|" * len(versions)]
    by_id = {v: {r["id"]: r for r in runs[v]["results"]} for v in versions}
    for qid, first in by_id[versions[0]].items():
        cells = []
        for v in versions:
            r = by_id[v].get(qid)
            if not r:
                cells.append("")
                continue
            cell = SHORT.get(r["outcome"], r["outcome"])
            if r["outcome"] == "handled":
                cell = r["action"]
            if r.get("warnings") and r["outcome"] in ("wrong", "guessed"):
                cell += " (warned)"
            cells.append(cell)
        md.append(f"| {qid} | {first['type']} | " + " | ".join(cells) + " |")

    out = ROOT / "results" / f"comparison_{args.split}.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:5 + len(tables[versions[0]])]))
    print(f"\nSaved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
