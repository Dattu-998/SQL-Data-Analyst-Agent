"""The SQL agent. One class, with safeguards switched on by version.

Version "baseline" (the brief's "plain LLM with schema"): the LLM sees the schema and the
question and returns one SQL query. The query goes through the safety check and runs as the
read-only role. If it fails, the error goes back to the LLM, at most MAX_RETRIES times; then
the agent says it could not answer. It cannot ask or refuse.

Later versions (glossary, ambiguity check, result checks) are added in Milestone 4.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from .config import get_settings
from .executor import ExecResult, run_sql
from .llm import LLM, LLMError
from .schema import describe_schema

VERSIONS = ("baseline",)

BASELINE_SYSTEM = """\
You are a data analyst. Answer the user's question by writing one PostgreSQL query.

Rules:
- Write a single read-only SELECT statement (WITH ... SELECT is fine). No other statements.
- Always qualify tables with the schema name, for example shop.orders.
- Return only the columns needed to answer the question.

Database schema:

{schema}

Respond with JSON: {{"sql": "<the query>"}}"""

SQL_SCHEMA = {
    "type": "object",
    "properties": {"sql": {"type": "string", "description": "One PostgreSQL SELECT query"}},
    "required": ["sql"],
    "additionalProperties": False,
}

RETRY_MESSAGE = "That query failed with this error:\n{error}\n\nReturn a corrected query."


@dataclass
class Attempt:
    sql: str
    error: str | None
    error_kind: str | None


@dataclass
class AgentResult:
    question: str
    action: str  # answer | ask | refuse | gave_up
    sql: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    truncated: bool = False
    message: str = ""
    warnings: list[str] = field(default_factory=list)
    attempts: list[Attempt] = field(default_factory=list)
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_s: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


class Agent:
    def __init__(self, llm: LLM, version: str = "baseline", max_retries: int | None = None):
        if version not in VERSIONS:
            raise ValueError(f"unknown version {version!r}; available: {VERSIONS}")
        self.llm = llm
        self.version = version
        self.max_retries = get_settings().max_retries if max_retries is None else max_retries

    def system_prompt(self) -> str:
        return BASELINE_SYSTEM.format(schema=describe_schema())

    def run(self, question: str) -> AgentResult:
        result = AgentResult(question=question, action="gave_up")
        system = self.system_prompt()
        messages: list[dict] = [{"role": "user", "content": question}]

        for _ in range(self.max_retries + 1):
            try:
                reply = self.llm.generate(system, messages, SQL_SCHEMA)
            except LLMError as exc:
                result.message = f"I could not answer this question ({exc})."
                return result
            result.llm_calls += 1
            result.input_tokens += reply.input_tokens
            result.output_tokens += reply.output_tokens
            result.cost_usd += reply.cost_usd
            result.latency_s += reply.latency_s

            sql = str(reply.data.get("sql", ""))
            executed: ExecResult = run_sql(sql)
            result.latency_s += executed.elapsed_s
            result.attempts.append(Attempt(sql, executed.error, executed.error_kind))
            if executed.ok:
                result.action = "answer"
                result.sql = executed.sql
                result.columns, result.rows = executed.columns, executed.rows
                result.truncated = executed.truncated
                if executed.truncated:
                    result.warnings.append(f"result cut at {len(executed.rows)} rows")
                return result
            messages += [{"role": "assistant", "content": json.dumps(reply.data)},
                         {"role": "user", "content": RETRY_MESSAGE.format(error=executed.error)}]

        result.message = (f"I could not answer this question: the query failed "
                          f"{len(result.attempts)} times. Last error: {result.attempts[-1].error}")
        return result
