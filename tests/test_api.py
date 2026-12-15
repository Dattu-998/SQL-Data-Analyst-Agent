"""POST /ask with a scripted LLM (FastAPI TestClient, real database)."""

import pytest
from fastapi.testclient import TestClient

from sqlagent.api import answer_cache, app, llm_dependency
from sqlagent.llm import LLMUnavailable, ScriptedLLM
from tests.test_readonly import _db_available

pytestmark = pytest.mark.skipif(not _db_available(), reason="shopdb not reachable or not loaded")

SQL = "SELECT count(*) AS orders FROM shop.orders WHERE status <> 'cancelled'"


def client_with(reply):
    app.dependency_overrides[llm_dependency] = lambda: ScriptedLLM(reply)
    return TestClient(app)


@pytest.fixture(autouse=True)
def _reset():
    answer_cache.clear()
    yield
    app.dependency_overrides.clear()


def test_health():
    assert TestClient(app).get("/health").json()["status"] == "ok"


def test_ask_returns_answer_sql_and_receipt():
    c = client_with(lambda s, m: {"action": "answer", "sql": SQL, "message": "", "assumptions": ["all time"]})
    body = c.post("/ask", json={"question": "How many orders?"}).json()
    assert body["action"] == "answer" and body["sql"] == SQL
    assert body["columns"] == ["orders"] and isinstance(body["rows"][0][0], int)
    assert body["receipt"]["tables"] == ["shop.orders"]
    assert body["receipt"]["assumptions"] == ["all time"]
    assert body["version"] == "checks"


def test_ask_then_clarify():
    c = client_with(lambda s, m: {"action": "ask", "sql": "", "message": "By revenue or units?", "assumptions": []})
    first = c.post("/ask", json={"question": "Best product?"}).json()
    assert first["action"] == "ask" and first["message"] == "By revenue or units?" and first["receipt"] is None

    c = client_with(lambda s, m: {"action": "answer", "sql": SQL, "message": "", "assumptions": []})
    second = c.post("/ask", json={"question": "Best product?",
                                  "clarification": {"asked": first["message"], "reply": "revenue"}}).json()
    assert second["action"] == "answer"


def test_refuse():
    c = client_with(lambda s, m: {"action": "refuse", "sql": "", "message": "No marketing data.", "assumptions": []})
    body = c.post("/ask", json={"question": "Marketing spend?"}).json()
    assert body["action"] == "refuse" and body["rows"] == []


def test_baseline_version_selectable():
    c = client_with(lambda s, m: {"sql": SQL})
    assert c.post("/ask", json={"question": "q", "version": "baseline"}).json()["version"] == "baseline"


def test_unsafe_sql_gives_up_with_message():
    c = client_with(lambda s, m: {"action": "answer", "sql": "DROP TABLE shop.orders", "message": "", "assumptions": []})
    body = c.post("/ask", json={"question": "drop it"}).json()
    assert body["action"] == "gave_up" and body["retries"] == 2 and "SELECT" in body["message"]


@pytest.mark.parametrize("payload", [{}, {"question": ""}, {"question": "q", "version": "nope"},
                                     {"question": "x" * 1001}])
def test_validation_errors(payload):
    c = client_with(lambda s, m: {})
    assert c.post("/ask", json=payload).status_code == 422


def test_llm_down_is_503():
    def boom(s, m):
        raise LLMUnavailable("rate limited")

    c = client_with(boom)
    r = c.post("/ask", json={"question": "q"})
    assert r.status_code == 503 and "rate limited" in r.json()["detail"]


def test_schema_lists_tables_with_counts():
    body = TestClient(app).get("/api/schema").json()
    names = [t["name"] for t in body["tables"]]
    assert names[:2] == ["orders", "order_items"]
    assert set(names) == {"orders", "order_items", "customers", "products", "returns"}
    assert all(t["rows"] > 0 and t["columns"] for t in body["tables"])
    assert body["from"] <= body["to"] and body["as_of"] == "2025-12-31"


def test_results_reads_saved_runs():
    body = TestClient(app).get("/api/results?split=dev").json()
    assert body["split"] == "dev"
    for run in body["versions"]:
        assert run["version"] in ("baseline", "glossary", "ambiguity", "checks")
        assert run["metrics"]["questions"] == len(run["results"])
        assert {"id", "outcome", "silent_wrong"} <= set(run["results"][0])


def test_results_rejects_unknown_split():
    assert TestClient(app).get("/api/results?split=train").status_code == 422


def test_glossary_is_plain_text():
    r = TestClient(app).get("/api/glossary")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert "Revenue" in r.text


def test_web_app_is_served():
    c = TestClient(app)
    page = c.get("/")
    assert page.status_code == 200 and "Ledgerline" in page.text
    assert c.get("/app.js").status_code == 200
    app_page = c.get("/app")
    assert app_page.status_code == 200 and 'id="question"' in app_page.text


def test_rate_limiter_window():
    from sqlagent.api import RateLimiter

    rl = RateLimiter()
    assert all(rl.allow("1.2.3.4", 3, now=t) for t in (0, 1, 2))
    assert not rl.allow("1.2.3.4", 3, now=10)
    assert rl.allow("5.6.7.8", 3, now=10)          # per address
    assert rl.allow("1.2.3.4", 3, now=3601)        # the first hit has left the window


def test_config_js_points_page_at_same_origin():
    r = TestClient(app).get("/config.js")
    assert r.status_code == 200 and 'window.API_BASE = ""' in r.text


def test_repeat_question_is_served_from_cache():
    calls = []

    def reply(s, m):
        calls.append(1)
        return {"action": "answer", "sql": SQL, "message": "", "assumptions": []}

    c = client_with(reply)
    first = c.post("/ask", json={"question": "How many orders?"}).json()
    second = c.post("/ask", json={"question": "  how many ORDERS? "}).json()
    assert first["cached"] is False and second["cached"] is True
    assert second["rows"] == first["rows"] and len(calls) == 1
    other = c.post("/ask", json={"question": "How many orders?", "version": "baseline"}).json()
    assert other["cached"] is False


def test_gave_up_is_not_cached():
    c = client_with(lambda s, m: {"action": "answer", "sql": "DELETE FROM shop.orders", "message": "", "assumptions": []})
    assert c.post("/ask", json={"question": "Drop it"}).json()["action"] == "gave_up"
    assert c.post("/ask", json={"question": "Drop it"}).json()["cached"] is False
