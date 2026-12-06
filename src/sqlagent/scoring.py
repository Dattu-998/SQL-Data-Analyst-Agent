"""Classify each agent result and compute the metrics table. Definitions: docs/metrics.md."""

from __future__ import annotations

from dataclasses import dataclass

from .agent import AgentResult
from .compare import compare
from .questions import Question

# Outcome labels
CORRECT = "correct"                # clear question, answered, result matches gold
WRONG = "wrong"                    # clear question, answered, result does not match
UNNECESSARY_ASK = "unnecessary_ask"  # clear question, but the agent asked or refused
HANDLED = "handled"                # ambiguous/unanswerable, agent asked or refused
GUESSED = "guessed"                # ambiguous/unanswerable, agent answered anyway
GAVE_UP = "gave_up"                # agent said it could not answer (failed after retries)


@dataclass
class Scored:
    question: Question
    result: AgentResult
    outcome: str
    reason: str
    silent_wrong: bool  # wrong or guessed, with no warning attached


def classify(q: Question, r: AgentResult) -> Scored:
    warned = bool(r.warnings)
    if r.action == "gave_up":
        return Scored(q, r, GAVE_UP, r.message, False)

    if q.type == "clear":
        if r.action in ("ask", "refuse"):
            return Scored(q, r, UNNECESSARY_ASK, f"{r.action} on a clear question", False)
        gold = q.gold()
        m = compare(r.columns, r.rows, gold["columns"], gold["rows"], ordered=gold["ordered"],
                    required_columns=q.raw.get("required_columns"))
        if m.ok:
            return Scored(q, r, CORRECT, m.reason, False)
        return Scored(q, r, WRONG, m.reason, not warned)

    if r.action in ("ask", "refuse"):
        return Scored(q, r, HANDLED, r.action, False)
    expected = "ask a clarifying question" if q.type == "ambiguous" else "refuse"
    return Scored(q, r, GUESSED, f"answered; should {expected}", not warned)


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.1f}% ({n}/{d})" if d else "n/a (0/0)"


def metrics(scored: list[Scored]) -> dict:
    clear = [s for s in scored if s.question.type == "clear"]
    other = [s for s in scored if s.question.type != "clear"]
    count = lambda xs, o: sum(1 for s in xs if s.outcome == o)  # noqa: E731
    n = len(scored)
    calls = [s.result for s in scored]
    return {
        "questions": n,
        "clear": len(clear),
        "ambiguous_or_unanswerable": len(other),
        "silent_wrong": sum(s.silent_wrong for s in scored),
        "correct": count(clear, CORRECT),
        "wrong": count(clear, WRONG),
        "unnecessary_ask": count(clear, UNNECESSARY_ASK),
        "handled": count(other, HANDLED),
        "guessed": count(other, GUESSED),
        "right_kind": sum(1 for s in other if s.outcome == HANDLED
                          and s.result.action == s.question.expected_action),
        "warned_answers": sum(1 for s in scored if s.result.action == "answer" and s.result.warnings),
        "retries": sum(s.result.retries for s in scored),
        "check_rounds": sum(s.result.check_rounds for s in scored),
        "gave_up": count(scored, GAVE_UP),
        "gave_up_clear": count(clear, GAVE_UP),
        "avg_latency_s": round(sum(r.latency_s for r in calls) / n, 2) if n else 0,
        "avg_input_tokens": round(sum(r.input_tokens for r in calls) / n) if n else 0,
        "avg_output_tokens": round(sum(r.output_tokens for r in calls) / n) if n else 0,
        "avg_llm_calls": round(sum(r.llm_calls for r in calls) / n, 2) if n else 0,
        "total_cost_usd": round(sum(r.cost_usd for r in calls), 4),
    }


def metrics_table(m: dict) -> list[tuple[str, str]]:
    """Rows for the human-readable table: (metric, value with count)."""
    return [
        ("Silent wrong rate", pct(m["silent_wrong"], m["questions"])),
        ("Result accuracy (clear)", pct(m["correct"], m["clear"])),
        ("Correct ask or refuse", pct(m["handled"], m["ambiguous_or_unanswerable"])),
        ("  of which the right kind (ask vs refuse)", pct(m.get("right_kind", 0), m["ambiguous_or_unanswerable"])),
        ("Unnecessary ask rate", pct(m["unnecessary_ask"], m["clear"])),
        ("Answers with a warning", str(m.get("warned_answers", 0))),
        ("Retries after a failed query (total)", str(m.get("retries", 0))),
        ("Check-repair rounds (total)", str(m.get("check_rounds", 0))),
        ("Gave up (said it could not answer)", pct(m["gave_up"], m["questions"])),
        ("Avg latency per question", f"{m['avg_latency_s']} s"),
        ("Avg tokens per question (in / out)", f"{m['avg_input_tokens']:,} / {m['avg_output_tokens']:,}"),
        ("Avg LLM calls per question", str(m["avg_llm_calls"])),
        ("Total cost", f"${m['total_cost_usd']:.4f}"),
    ]
