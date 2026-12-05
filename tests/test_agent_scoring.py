"""Agent loop (retries, giving up) and outcome classification, with a scripted LLM."""

import pytest

from sqlagent.agent import Agent, AgentResult
from sqlagent.llm import LLMError, ScriptedLLM
from sqlagent.questions import load_questions
from sqlagent.scoring import classify, metrics
from tests.test_readonly import _db_available

pytestmark = pytest.mark.skipif(not _db_available(), reason="shopdb not reachable or not loaded")


def by_id(qid):
    for split in ("dev", "holdout"):
        for q in load_questions(split):
            if q.id == qid:
                return q
    raise KeyError(qid)


def scripted(*sqls):
    replies = iter(sqls)
    return ScriptedLLM(lambda system, messages: {"sql": next(replies)})


def test_correct_answer():
    q = by_id("C03")
    r = Agent(scripted(q.raw["gold_sql"])).run(q.question)
    s = classify(q, r)
    assert r.action == "answer" and s.outcome == "correct" and not s.silent_wrong


def test_plausible_wrong_answer_is_silent_wrong():
    """Revenue including cancelled orders and test accounts: runs fine, wrong number."""
    q = by_id("C03")
    wrong = ("SELECT sum(quantity * unit_price - discount_amount) FROM shop.order_items oi "
             "JOIN shop.orders o USING (order_id) WHERE o.ordered_at >= '2025-01-01' AND o.ordered_at < '2026-01-01'")
    s = classify(q, Agent(scripted(wrong)).run(q.question))
    assert s.outcome == "wrong" and s.silent_wrong


def test_warning_makes_wrong_answer_not_silent():
    q = by_id("C03")
    r = AgentResult(question=q.question, action="answer", columns=["x"], rows=[[1]], warnings=["check this"])
    s = classify(q, r)
    assert s.outcome == "wrong" and not s.silent_wrong


def test_retry_after_sql_error_then_success():
    q = by_id("C03")
    llm = scripted("SELECT * FROM shop.nope", q.raw["gold_sql"])
    r = Agent(llm).run(q.question)
    assert r.action == "answer" and r.llm_calls == 2
    assert r.attempts[0].error_kind == "sql_error"
    # The error message is sent back to the LLM on the retry.
    assert "does not exist" in llm.calls[1][1][-1]["content"]


def test_gives_up_after_two_retries():
    q = by_id("C03")
    always_broken = ScriptedLLM(lambda system, messages: {"sql": "SELECT * FROM shop.nope"})
    r = Agent(always_broken, max_retries=2).run(q.question)
    s = classify(q, r)
    assert r.action == "gave_up" and r.llm_calls == 3 and len(r.attempts) == 3
    assert s.outcome == "gave_up" and not s.silent_wrong


def test_unsafe_sql_is_retried_not_run():
    q = by_id("C03")
    r = Agent(scripted("DELETE FROM shop.orders", q.raw["gold_sql"])).run(q.question)
    assert r.attempts[0].error_kind == "unsafe" and r.action == "answer"


def test_llm_error_means_gave_up():
    def boom(system, messages):
        raise LLMError("model refused the request")
    r = Agent(ScriptedLLM(boom)).run("anything")
    assert r.action == "gave_up" and "refused" in r.message


def test_ambiguous_answered_is_guess():
    q = by_id("A01")
    s = classify(q, Agent(scripted("SELECT 1 AS x")).run(q.question))
    assert s.outcome == "guessed" and s.silent_wrong


def test_unanswerable_refused_is_handled():
    q = by_id("U02")
    s = classify(q, AgentResult(question=q.question, action="refuse", message="no marketing data"))
    assert s.outcome == "handled" and not s.silent_wrong


def test_clear_question_refused_is_unnecessary_ask():
    q = by_id("C03")
    s = classify(q, AgentResult(question=q.question, action="ask", message="which year?"))
    assert s.outcome == "unnecessary_ask" and not s.silent_wrong


def test_metrics_counts():
    q_clear, q_amb = by_id("C03"), by_id("A01")
    scored = [
        classify(q_clear, Agent(scripted(q_clear.raw["gold_sql"])).run(q_clear.question)),
        classify(q_amb, Agent(scripted("SELECT 1")).run(q_amb.question)),
    ]
    m = metrics(scored)
    assert m["questions"] == 2 and m["correct"] == 1 and m["guessed"] == 1 and m["silent_wrong"] == 1
