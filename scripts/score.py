"""Score one agent version on a question set. One command:

    .venv\\Scripts\\python scripts\\score.py                      # baseline on dev, real LLM
    .venv\\Scripts\\python scripts\\score.py --ids C03,C05 --show  # a few questions, print each answer
    .venv\\Scripts\\python scripts\\score.py --llm oracle          # pipeline check, no API key needed
    .venv\\Scripts\\python scripts\\score.py --split holdout --final

Writes results/<version>_<split>[_<llm>].json (every question, every attempt) and .md (metrics
table plus every failure). Partial runs (--ids / --limit) print only and save nothing, so saved
results always cover a whole split.
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlagent.agent import VERSIONS, Agent  # noqa: E402
from sqlagent.config import get_settings  # noqa: E402
from sqlagent.llm import LLMUnavailable, ScriptedLLM, make_llm  # noqa: E402
from sqlagent.questions import load_questions  # noqa: E402
from sqlagent.scoring import Scored, classify, metrics, metrics_table  # noqa: E402

RESULTS = ROOT / "results"


def oracle_llm(questions):
    """Returns the gold SQL for clear questions and a confident wrong query otherwise.
    Checks the pipeline: expect 100% result accuracy and every other question guessed."""
    by_text = {q.question: q for q in questions}

    def reply(system, messages):
        q = by_text[messages[0]["content"]]
        if q.type == "clear":
            return {"sql": q.raw["gold_sql"]}
        return {"sql": "SELECT count(*) AS n FROM shop.orders"}

    return ScriptedLLM(reply, model="oracle")


def write_reports(path_stem: Path, header: dict, scored: list[Scored], m: dict) -> None:
    payload = {**header, "metrics": m, "results": [
        {"id": s.question.id, "type": s.question.type, "question": s.question.question,
         "outcome": s.outcome, "silent_wrong": s.silent_wrong, "reason": s.reason,
         **s.result.to_dict()} for s in scored]}
    path_stem.with_suffix(".json").write_text(json.dumps(payload, indent=1, default=str), encoding="utf-8")

    md = [f"# {header['version']} on {header['split']} ({header['questions']} questions)", "",
          f"Model `{header['model']}` · run {header['run_at']} · data fingerprint check: "
          f"see scripts/rebuild_db.py", "",
          "| Metric | Value |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in metrics_table(m)]
    md += ["", "## Every question", "", "| ID | Type | Outcome | Silent wrong | Reason |", "|---|---|---|---|---|"]
    md += [f"| {s.question.id} | {s.question.type} | {s.outcome} | {'yes' if s.silent_wrong else ''} | "
           f"{s.reason.replace('|', '/')} |" for s in scored]
    failures = [s for s in scored if s.outcome != "correct" and s.outcome != "handled"]
    md += ["", f"## Failures ({len(failures)})", ""]
    for s in failures:
        md += [f"### {s.question.id} · {s.outcome}", "", f"**{s.question.question}**", "",
               f"Reason: {s.reason}", ""]
        if s.question.raw.get("traps"):
            md += [f"Traps in this question: {', '.join(s.question.raw['traps'])}", ""]
        if s.result.sql:
            md += ["```sql", s.result.sql.strip(), "```", ""]
            preview = s.result.rows[:5]
            md += [f"Returned {len(s.result.rows)} row(s), columns {s.result.columns}: `{preview}`", ""]
        for i, a in enumerate(s.result.attempts):
            if a.error:
                md += [f"- attempt {i + 1} failed ({a.error_kind}): {a.error}"]
        md += [""]
    path_stem.with_suffix(".md").write_text("\n".join(md), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="baseline", choices=VERSIONS)
    ap.add_argument("--split", default="dev", choices=["dev", "holdout"])
    ap.add_argument("--final", action="store_true", help="required to score the held-out split")
    ap.add_argument("--llm", default="anthropic", choices=["anthropic", "oracle"])
    ap.add_argument("--ids", help="comma-separated question ids (partial run, not saved)")
    ap.add_argument("--limit", type=int, help="first N questions (partial run, not saved)")
    ap.add_argument("--show", action="store_true", help="print SQL and result for each question")
    args = ap.parse_args()

    if args.split == "holdout" and not args.final:
        sys.exit("The held-out split is scored once, for the final results. Add --final if this is that run.")

    questions = load_questions(args.split)
    partial = bool(args.ids or args.limit)
    if args.ids:
        wanted = set(args.ids.split(","))
        questions = [q for q in questions if q.id in wanted]
        missing = wanted - {q.id for q in questions}
        if missing:
            sys.exit(f"not in the {args.split} split: {', '.join(sorted(missing))}")
    if args.limit:
        questions = questions[: args.limit]

    settings = get_settings()
    try:
        llm = oracle_llm(questions) if args.llm == "oracle" else make_llm(
            settings.llm_provider, settings.llm_model, settings.llm_api_key.get_secret_value(),
            settings.llm_base_url)
    except LLMUnavailable as exc:
        sys.exit(f"Cannot reach the LLM: {exc}")
    agent = Agent(llm, version=args.version)

    print(f"{args.version} on {args.split}: {len(questions)} questions, model {llm.model}\n")
    scored: list[Scored] = []
    t0 = time.perf_counter()
    for q in questions:
        try:
            result = agent.run(q.question)
        except LLMUnavailable as exc:
            sys.exit(f"\nStopped at {q.id}: {exc}\nNothing was saved.")
        s = classify(q, result)
        scored.append(s)
        flag = "  SILENT WRONG" if s.silent_wrong else ""
        print(f"{q.id}  {q.type:<12} {s.outcome:<16} {result.latency_s:5.1f}s  {s.reason}{flag}")
        if args.show:
            print(f"      SQL: {' '.join((result.sql or '-').split())}")
            print(f"      rows: {result.rows[:5]}{' ...' if len(result.rows) > 5 else ''}\n")

    m = metrics(scored)
    print(f"\nFinished in {time.perf_counter() - t0:.0f}s\n")
    for k, v in metrics_table(m):
        print(f"  {k:<38} {v}")

    if partial:
        print("\nPartial run: nothing saved.")
        return
    RESULTS.mkdir(exist_ok=True)
    stem = RESULTS / (f"{args.version}_{args.split}" + ("" if args.llm == "anthropic" else f"_{args.llm}"))
    header = {"version": args.version, "split": args.split, "model": llm.model,
              "questions": len(scored), "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    write_reports(stem, header, scored, m)
    print(f"\nSaved {stem.relative_to(ROOT)}.json and .md")


if __name__ == "__main__":
    main()
