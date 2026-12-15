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
GET  /config.js         where the web app finds this API (same origin here; web/config.js on Vercel)
GET  /                  the web app (web/)

Hosting settings (env): CORS_ORIGINS lets a frontend on another origin call the API;
ASK_LIMIT_PER_HOUR caps POST /ask per client IP, so a public demo cannot spend the LLM quota.
"""

from __future__ import annotations

import json
import threading
import time
from collections import OrderedDict, defaultdict, deque
from functools import lru_cache
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response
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
    cached: bool = Field(False, description="True when this is a saved answer to the same question")


app = FastAPI(title="SQL Data Analyst Agent", version="1.0",
              description="Answers questions about the shop database, asks when a question is "
                          "ambiguous, and refuses when the data cannot answer it.")


_origins = [o.strip() for o in get_settings().cors_origins.split(",") if o.strip()]
if _origins:
    app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"])


class RateLimiter:
    """Sliding one-hour window per client IP, in memory (one process, resets on restart)."""

    def __init__(self) -> None:
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str, limit: int, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] >= 3600:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True


limiter = RateLimiter()


class AnswerCache:
    """Recent answers by (version, question, clarification), in memory. The data never changes, so a
    repeated question (the example chips, mostly) needs no model call; this keeps the free LLM quota
    for new questions. Answers that gave up are not kept, so a passing failure is not repeated."""

    def __init__(self, size: int = 256) -> None:
        self.size = size
        self.data: OrderedDict[tuple, AskResponse] = OrderedDict()
        self.lock = threading.Lock()

    @staticmethod
    def key(req: "AskRequest") -> tuple:
        clar = json.dumps(req.clarification.model_dump(), sort_keys=True).lower() if req.clarification else ""
        return (req.version, " ".join(req.question.lower().split()), clar)

    def get(self, key: tuple) -> AskResponse | None:
        with self.lock:
            hit = self.data.get(key)
            if hit is not None:
                self.data.move_to_end(key)
            return hit

    def put(self, key: tuple, value: AskResponse) -> None:
        with self.lock:
            self.data[key] = value
            self.data.move_to_end(key)
            while len(self.data) > self.size:
                self.data.popitem(last=False)

    def clear(self) -> None:
        with self.lock:
            self.data.clear()


answer_cache = AnswerCache()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")


def rate_limit(request: Request) -> None:
    limit = get_settings().ask_limit_per_hour
    if limit > 0 and not limiter.allow(client_ip(request), limit):
        raise HTTPException(status_code=429,
                            detail=f"This demo allows {limit} questions an hour from one address. "
                                   "Please try again later.")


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
def ask(req: AskRequest, _: None = Depends(rate_limit),
        llm: LLM = Depends(llm_dependency)) -> AskResponse:
    key = AnswerCache.key(req)
    hit = answer_cache.get(key)
    if hit is not None:
        return hit.model_copy(update={"cached": True})
    agent = Agent(llm, version=req.version)
    try:
        result = agent.run(req.question, req.clarification.model_dump() if req.clarification else None)
    except LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"language model unavailable: {exc}") from exc
    out = AskResponse(
        action=result.action, version=req.version, message=result.message, sql=result.sql,
        columns=result.columns, rows=result.rows, truncated=result.truncated,
        warnings=result.warnings, receipt=result.receipt, retries=result.retries,
        check_rounds=result.check_rounds,
        attempts=[AttemptOut(sql=a.sql, error=a.error, error_kind=a.error_kind) for a in result.attempts],
        llm_calls=result.llm_calls, latency_s=round(result.latency_s, 3),
        cost_usd=round(result.cost_usd, 6))
    if out.action != "gave_up":
        answer_cache.put(key, out)
    return out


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


@app.get("/config.js", include_in_schema=False)
def web_config() -> Response:
    # Served with the page from this API, so the page calls the same origin.
    return Response('window.API_BASE = "";\n', media_type="application/javascript")


@app.get("/app", include_in_schema=False)
def web_app_page() -> Response:
    """The app lives at /app (the intro page is /). Vercel serves web/app.html there with cleanUrls."""
    return Response((WEB_DIR / "app.html").read_text(encoding="utf-8"), media_type="text/html")


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
