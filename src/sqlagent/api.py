"""HTTP API.

    .venv\\Scripts\\uvicorn sqlagent.api:app --app-dir src --port 8000

POST /ask   {"question": "...", "version": "checks", "clarification": null}
            -> {"action": "answer" | "ask" | "refuse" | "gave_up", "sql", "columns", "rows", ...}
To continue after the agent asked a clarifying question, send the same question again with
"clarification": {"asked": <the agent's question>, "reply": <your answer>}.
GET  /health
GET  /api/schema        tables, columns and row counts (what can be asked about)
GET  /api/results       saved scoring runs for the four versions (?split=dev|holdout)
GET  /api/glossary      the business glossary (markdown)
GET  /                  the web app (web/)
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .agent import VERSIONS, Agent
from .config import PROJECT_ROOT, get_settings
from .db import connect
from .schema import table_info
from .llm import LLM, LLMUnavailable, make_llm

Version = Literal["baseline", "glossary", "ambiguity", "checks"]
assert set(Version.__args__) == set(VERSIONS)  # type: ignore[attr-defined]


class Clarification(BaseModel):
    asked: str = Field(min_length=1, max_length=1000, description="The agent's clarifying question")
    reply: str = Field(min_length=1, max_length=1000, description="The user's answer to it")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    version: Version = "checks"
    clarification: Clarification | None = None


class ReceiptOut(BaseModel):
    sql: str
    tables: list[str]
    filters: list[str]
    assumptions: list[str]
    checks: str
    warnings: list[str]


class AttemptOut(BaseModel):
    sql: str
    error: str | None
    error_kind: str | None


class AskResponse(BaseModel):
    action: Literal["answer", "ask", "refuse", "gave_up"]
    version: Version
    message: str = Field(description="Clarifying question, refusal reason or failure explanation")
    sql: str | None
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    warnings: list[str]
    receipt: ReceiptOut | None
    retries: int
    check_rounds: int
    attempts: list[AttemptOut]
    llm_calls: int
    latency_s: float
    cost_usd: float


app = FastAPI(title="SQL Data Analyst Agent", version="1.0",
              description="Answers questions about the shop database, asks when a question is "
                          "ambiguous, and refuses when the data cannot answer it.")


@lru_cache
def get_llm() -> LLM:
    s = get_settings()
    return make_llm(s.llm_provider, s.llm_model, s.llm_api_key.get_secret_value(), s.llm_base_url)


def llm_dependency() -> LLM:
    try:
        return get_llm()
    except LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "versions": list(VERSIONS)}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest, llm: LLM = Depends(llm_dependency)) -> AskResponse:
    agent = Agent(llm, version=req.version)
    try:
        result = agent.run(req.question, req.clarification.model_dump() if req.clarification else None)
    except LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"language model unavailable: {exc}") from exc
    return AskResponse(
        action=result.action, version=req.version, message=result.message, sql=result.sql,
        columns=result.columns, rows=result.rows, truncated=result.truncated,
        warnings=result.warnings, receipt=result.receipt, retries=result.retries,
        check_rounds=result.check_rounds,
        attempts=[AttemptOut(sql=a.sql, error=a.error, error_kind=a.error_kind) for a in result.attempts],
        llm_calls=result.llm_calls, latency_s=round(result.latency_s, 3),
        cost_usd=round(result.cost_usd, 6))


TABLE_ORDER = ["orders", "order_items", "customers", "products", "returns"]
WEB_DIR = PROJECT_ROOT / "web"
RESULTS_DIR = PROJECT_ROOT / "results"


@app.get("/api/schema")
def api_schema() -> dict:
    columns, keys = table_info()
    with connect("agent_ro") as conn:
        counts = {t: conn.execute(f"SELECT count(*) FROM shop.{t}").fetchone()[0] for t in columns}
        span = conn.execute("SELECT min(ordered_at)::date, max(ordered_at)::date FROM shop.orders").fetchone()
    order = sorted(columns, key=lambda t: TABLE_ORDER.index(t) if t in TABLE_ORDER else 99)
    return {"as_of": "2025-12-31", "from": str(span[0]), "to": str(span[1]),
            "tables": [{"name": t, "rows": counts[t], "columns": sorted(columns[t]),
                        "key": sorted(keys.get(t, []))} for t in order]}


@app.get("/api/results")
def api_results(split: Literal["dev", "holdout"] = Query("dev")) -> dict:
    runs = []
    for v in VERSIONS:
        path = RESULTS_DIR / f"{v}_{split}.json"
        if not path.exists():
            continue
        run = json.loads(path.read_text(encoding="utf-8"))
        runs.append({
            "version": v, "model": run["model"], "run_at": run["run_at"], "metrics": run["metrics"],
            "results": [{k: r.get(k) for k in ("id", "type", "question", "outcome", "silent_wrong", "action",
                                                "reason", "message", "sql", "warnings", "retries")}
                        for r in run["results"]]})
    return {"split": split, "versions": runs}


@app.get("/api/glossary", response_class=PlainTextResponse)
def api_glossary() -> str:
    from .agent import glossary_text

    return glossary_text()


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
