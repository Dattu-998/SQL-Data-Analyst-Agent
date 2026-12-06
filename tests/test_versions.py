"""The four agent versions, the clarification flow, the check-repair round and retry logging,
with a scripted LLM against the real database."""

import logging

import pytest

from sqlagent.agent import DECISION_SCHEMA, GLOSSARY_SCHEMA, SQL_SCHEMA, Agent, glossary_text
from sqlagent.llm import ScriptedLLM
from tests.test_readonly import _db_available

pytestmark = pytest.mark.skipif(not _db_available(), reason="shopdb not reachable or not loaded")

GOOD_SQL = "SELECT count(*) AS n FROM shop.orders WHERE ordered_at >= '2025-01-01' AND ordered_at < '2026-01-01'"
FANOUT_SQL = ("SELECT sum(o.shipping_fee) AS fees FROM shop.orders o "
              "JOIN shop.order_items oi ON oi.order_id = o.order_id")
FIXED_SQL = "SELECT sum(o.shipping_fee) AS fees FROM shop.orders o"


def decision(action="answer", sql="", message="", assumptions=()):
    return {"action": action, "sql": sql, "message": message, "assumptions": list(assumptions)}


def script(*replies):
    it = iter(replies)
    return ScriptedLLM(lambda system, messages: next(it))


def test_prompts_and_schemas_per_version():
    llm = script()
    base, glos, amb, chk = (Agent(llm, version=v) for v in ("baseline", "glossary", "ambiguity", "checks"))
    assert "glossary" not in base.system_prompt().lower() and base.response_schema is SQL_SCHEMA
    assert glossary_text() in glos.system_prompt() and glos.response_schema is GLOSSARY_SCHEMA
    assert "Gold answers" not in glos.system_prompt()  # the note about test questions is dropped
    assert '"ask"' in amb.system_prompt() and amb.response_schema is DECISION_SCHEMA
    assert '"ask"' not in glos.system_prompt()
    assert chk.system_prompt() == amb.system_prompt()


def test_glossary_version_keeps_assumptions_and_receipt():
    r = Agent(script({"sql": GOOD_SQL, "assumptions": ["2025 = calendar year"]}), version="glossary").run("q")
    assert r.action == "answer" and r.assumptions == ["2025 = calendar year"]
    assert r.receipt["tables"] == ["shop.orders"]
    assert r.receipt["assumptions"] == ["2025 = calendar year"]
    assert r.receipt["checks"] == "not run"


def test_baseline_answer_has_receipt_too():
    r = Agent(script({"sql": GOOD_SQL}), version="baseline").run("q")
    assert r.receipt["sql"] == GOOD_SQL and r.receipt["assumptions"] == []


@pytest.mark.parametrize("action", ["ask", "refuse"])
def test_ambiguity_version_can_ask_or_refuse(action):
    r = Agent(script(decision(action, message="Which metric?")), version="ambiguity").run("best product?")
    assert r.action == action and r.message == "Which metric?" and r.sql is None and r.attempts == []


def test_glossary_version_cannot_ask():
    """Before the ambiguity check, an 'action' field is ignored: the agent always answers."""
    r = Agent(script({"sql": GOOD_SQL, "assumptions": [], "action": "ask"}), version="glossary").run("q")
    assert r.action == "answer"


def test_clarification_flow_end_to_end():
    agent = Agent(script(decision("ask", message="Best by revenue or by units sold?")), version="checks")
    first = agent.run("What was our best product in 2025?")
    assert first.action == "ask"

    seen = []

    def reply(system, messages):
        seen.append(messages)
        return decision("answer", GOOD_SQL, assumptions=["best = highest revenue"])

    second = Agent(ScriptedLLM(reply), version="checks").run(
        "What was our best product in 2025?", clarification={"asked": first.message, "reply": "by revenue"})
    assert second.action == "answer" and second.rows
    msgs = seen[0]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]
    assert "Best by revenue or by units sold?" in msgs[1]["content"]
    assert "by revenue" in msgs[2]["content"]


def test_checks_version_repairs_flagged_query():
    llm = script(decision(sql=FANOUT_SQL), decision(sql=FIXED_SQL))
    r = Agent(llm, version="checks").run("shipping fees?")
    assert r.check_rounds == 1 and r.sql == FIXED_SQL
    assert r.warnings == [] and r.receipt["checks"] == "passed"
    assert "counted more than once" in llm.calls[1][1][-1]["content"]


def test_checks_version_warns_when_model_keeps_flagged_query():
    r = Agent(script(decision(sql=FANOUT_SQL), decision(sql=FANOUT_SQL)), version="checks").run("q")
    assert r.action == "answer" and r.receipt["checks"] == "flagged"
    assert r.warnings and r.warnings[0].startswith("check: SUM over o.shipping_fee")


def test_checks_version_may_refuse_after_check():
    empty = "SELECT count(*) AS n FROM shop.orders WHERE ordered_at >= '2026-01-01'"
    r = Agent(script(decision(sql=empty), decision("refuse", message="No 2026 data.")), version="checks").run("q")
    assert r.action == "refuse"


def test_ambiguity_version_does_not_run_checks():
    r = Agent(script(decision(sql=FANOUT_SQL)), version="ambiguity").run("q")
    assert r.warnings == [] and r.check_rounds == 0 and r.receipt["checks"] == "not run"


def test_retry_count_is_logged(caplog):
    llm = script(decision(sql="SELECT nope FROM shop.orders"), decision(sql=GOOD_SQL))
    with caplog.at_level(logging.INFO, logger="sqlagent"):
        r = Agent(llm, version="checks").run("q")
    assert r.retries == 1 and r.action == "answer"
    assert any("retry 1 of 2" in m for m in caplog.messages)


def test_timeout_message_is_clear():
    from sqlagent.executor import run_sql

    r = run_sql("SELECT count(*) FROM generate_series(1, 100000000000) a")
    assert r.error_kind == "timeout" and "time limit" in r.error
