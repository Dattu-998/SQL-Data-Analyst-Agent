"""Score one agent version on a question set. One command:

    .venv\\Scripts\\python scripts\\score.py                         # baseline on dev, real LLM
    .venv\\Scripts\\python scripts\\score.py --version checks        # another version
    .venv\\Scripts\\python scripts\\score.py --ids C03,C05 --show     # a few questions, print each answer
    .venv\\Scripts\\python scripts\\score.py --llm oracle             # pipeline check, no API key needed
    .venv\\Scripts\\python scripts\\score.py --split holdout --final

Writes results/<version>_<split>[_<llm>].json (every question, every attempt) and .md (metrics
table plus every failure). Partial runs (--ids / --limit) print only and save nothing, so saved
results always cover a whole split.

Full runs are resumable: each finished question is appended to <stem>.partial.jsonl, so a run
stopped by a rate limit or a network error continues where it left off when started again
(with the same model). --fresh discards that progress.
"""

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlagent.agent import VERSIONS, Agent, AgentResult  # noqa: E402
from sqlagent.config import get_settings  # noqa: E402
from sqlagent.llm import LLMUnavailable, ScriptedLLM, make_llm  # noqa: E402
from sqlagent.questions import load_questions  # noqa: E402
from sqlagent.scoring import Scored, classify, metrics, metrics_table  # noqa: E402

RESULTS = ROOT / "results"


def oracle_llm(questions):
    """Returns the gold SQL for clear questions, asks on ambiguous and refuses on unanswerable
    ones (for versions that can), otherwise a confident wrong query. Checks the pipeline."""
    by_text = {q.question: q for q in questions}

    def reply(system, messages):
        q = by_text[messages[0]["content"]]
        if q.type == "clear":
            sql = q.raw["gold_sql"]
            return {"action": "answer", "sql": sql, "message": "", "assumptions": []}
        action = q.expected_action
        return {"action": action, "sql": "SELECT count(*) AS n FROM shop.orders",
                "message": "oracle", "assumptions": []}

    return ScriptedLLM(reply, model="oracle")


def write_reports(path_stem: Path, header: dict, scored: list[Scored], m: dict) -> None:
    payload = {**header, "metrics": m, "results": [
        {"id": s.question.id, "type": s.question.type, "question": s.question.question,
         "outcome": s.outcome, "silent_wrong": s.silent_wrong, "reason": s.reason,
         **s.result.to_dict()} for s in scored]}
    path_stem.with_suffix(".json").write_text(json.dumps(payload, indent=1, default=str), encoding="utf-8")

    md = [f"# {header['version']} on {header['split']} ({header['questions']} questions)", "",
          f"Model `{header['model']}` · run {header['run_at']}", "",
          "| Metric | Value |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in metrics_table(m)]
    md += ["", "## Every question", "",
           "| ID | Type | Action | Outcome | Silent wrong | Retries | Warnings | Reason |",
           "|---|---|---|---|---|---|---|---|"]
    md += [f"| {s.question.id} | {s.question.type} | {s.result.action} | {s.outcome} | "
           f"{'yes' if s.silent_wrong else ''} | {s.result.retries} | {len(s.result.warnings)} | "
           f"{s.reason.replace('|', '/')} |" for s in scored]
    failures = [s for s in scored if s.outcome not in ("correct", "handled")]
    md += ["", f"## Failures ({len(failures)})", ""]
    for s in failures:
        md += [f"### {s.question.id} · {s.outcome}", "", f"**{s.question.question}**", "",
               f"Reason: {s.reason}", ""]
        if s.question.raw.get("traps"):
            md += [f"Traps in this question: {', '.join(s.question.raw['traps'])}", ""]
        if s.result.message:
            md += [f"Agent said: {s.result.message}", ""]
        if s.result.sql:
            md += ["```sql", s.result.sql.strip(), "```", ""]
            preview = s.result.rows[:5]
            md += [f"Returned {len(s.result.rows)} row(s), columns {s.result.columns}: `{preview}`", ""]
        for a in s.result.assumptions:
            md += [f"- assumed: {a}"]
        for w in s.result.warnings:
            md += [f"- warning: {w}"]
        for i, a in enumerate(s.result.attempts):
            if a.error:
                md += [f"- attempt {i + 1} failed ({a.error_kind}): {a.error}"]
        md += [""]
    path_stem.with_suffix(".md").write_text("\n".join(md), encoding="utf-8")


def load_progress(path: Path, model: str) -> dict[str, AgentResult]:
    done: dict[str, AgentResult] = {}
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("model") == model:
            done[rec["id"]] = AgentResult.from_dict(rec["result"])
    return done


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="baseline", choices=VERSIONS)
    ap.add_argument("--split", default="dev", choices=["dev", "holdout"])
    ap.add_argument("--final", action="store_true", help="required to score the held-out split")
    ap.add_argument("--llm", default="anthropic", choices=["anthropic", "oracle"],
                    help="'anthropic' means the provider configured in .env (LLM_PROVIDER)")
    ap.add_argument("--ids", help="comma-separated question ids (partial run, not saved)")
    ap.add_argument("--limit", type=int, help="first N questions (partial run, not saved)")
    ap.add_argument("--show", action="store_true", help="print SQL and result for each question")
    ap.add_argument("--fresh", action="store_true", help="ignore saved progress of an unfinished run")
    ap.add_argument("-v", "--verbose", action="store_true", help="log retries and check rounds")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="      %(message)s")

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

    RESULTS.mkdir(exist_ok=True)
    stem = RESULTS / (f"{args.version}_{args.split}" + ("" if args.llm == "anthropic" else f"_{args.llm}"))
    progress = stem.with_name(stem.name + ".partial.jsonl")
    if args.fresh and progress.exists():
        progress.unlink()
    done = {} if partial else load_progress(progress, llm.model)

    print(f"{args.version} on {args.split}: {len(questions)} questions, model {llm.model}"
          + (f" ({len(done)} already done, resuming)" if done else "") + "\n")
    scored: list[Scored] = []
    t0 = time.perf_counter()
    for q in questions:
        if q.id in done:
            scored.append(classify(q, done[q.id]))
            continue
        try:
            result = agent.run(q.question)
        except LLMUnavailable as exc:
            kept = "" if partial else f" Progress kept in {progress.relative_to(ROOT)}; run again to continue."
            sys.exit(f"\nStopped at {q.id}: {exc}\n{len(scored)} of {len(questions)} done.{kept}")
        if not partial:
            with progress.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": q.id, "model": llm.model, "result": result.to_dict()},
                                    default=str) + "\n")
        s = classify(q, result)
        scored.append(s)
        flag = "  SILENT WRONG" if s.silent_wrong else ""
        print(f"{q.id}  {q.type:<12} {result.action:<8} {s.outcome:<16} {result.latency_s:5.1f}s  "
              f"{s.reason[:90]}{flag}")
        if args.show:
            if result.message:
                print(f"      said: {result.message}")
            print(f"      SQL: {' '.join((result.sql or '-').split())}")
            print(f"      rows: {result.rows[:5]}{' ...' if len(result.rows) > 5 else ''}")
            for w in result.warnings:
                print(f"      warning: {w}")
            print()

    m = metrics(scored)
    print(f"\nFinished in {time.perf_counter() - t0:.0f}s\n")
    for k, v in metrics_table(m):
        print(f"  {k:<42} {v}")

    if partial:
        print("\nPartial run: nothing saved.")
        return
    header = {"version": args.version, "split": args.split, "model": llm.model,
              "questions": len(scored), "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    write_reports(stem, header, scored, m)
    progress.unlink(missing_ok=True)
    print(f"\nSaved {stem.relative_to(ROOT)}.json and .md")


if __name__ == "__main__":
    main()
