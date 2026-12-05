"""Safety check and execution of generated SQL.

Two independent guards:
1. check_sql(): parse with sqlglot; allow exactly one read-only SELECT statement.
2. The database role agent_ro is read-only with a statement timeout (db/00_setup.sql),
   so anything that slips past the parser is still blocked by PostgreSQL.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

import psycopg
import sqlglot
from sqlglot import exp

from .config import get_settings
from .db import connect

# Anything that writes, changes schema, locks, or runs a server command.
FORBIDDEN = (exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter,
             exp.TruncateTable, exp.Command, exp.Into, exp.Lock, exp.Grant, exp.Set, exp.Copy)
READ_ROOTS = (exp.Select, exp.Union, exp.Intersect, exp.Except)
FORBIDDEN_FUNCTIONS = {"pg_sleep", "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "lo_import",
                       "lo_export", "dblink", "pg_terminate_backend", "pg_cancel_backend",
                       "set_config", "pg_advisory_lock"}


class UnsafeSQL(ValueError):
    pass


def check_sql(sql: str) -> str:
    """Return the cleaned statement, or raise UnsafeSQL explaining why it is not allowed."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise UnsafeSQL("empty SQL")
    try:
        statements = [s for s in sqlglot.parse(cleaned, read="postgres") if s is not None]
    except sqlglot.errors.ParseError as exc:
        raise UnsafeSQL(f"could not parse SQL: {str(exc).splitlines()[0]}") from exc
    if len(statements) != 1:
        raise UnsafeSQL(f"expected one statement, got {len(statements)}")
    tree = statements[0]
    if not isinstance(tree, READ_ROOTS):
        raise UnsafeSQL(f"only SELECT queries are allowed, got {tree.key.upper()}")
    for node in tree.walk():
        if isinstance(node, FORBIDDEN):
            raise UnsafeSQL(f"{node.key.upper()} is not allowed")
        if isinstance(node, exp.Func):
            name = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
            if name in FORBIDDEN_FUNCTIONS:
                raise UnsafeSQL(f"function {name}() is not allowed")
    return cleaned


def _plain(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


@dataclass
class ExecResult:
    sql: str
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    error: str | None = None
    error_kind: str | None = None  # unsafe | sql_error | timeout
    truncated: bool = False
    elapsed_s: float = 0.0

    @property
    def ok(self) -> bool:
        return self.error is None


def run_sql(sql: str, row_limit: int | None = None) -> ExecResult:
    """Check and run one query as agent_ro. Never raises for query problems; see .error."""
    row_limit = row_limit or get_settings().row_limit
    try:
        cleaned = check_sql(sql)
    except UnsafeSQL as exc:
        return ExecResult(sql=sql, error=str(exc), error_kind="unsafe")

    start = time.perf_counter()
    try:
        with connect("agent_ro") as conn:
            cur = conn.execute(cleaned)
            if cur.description is None:
                return ExecResult(sql=cleaned, error="statement returned no result set", error_kind="sql_error")
            columns = [d.name for d in cur.description]
            fetched = cur.fetchmany(row_limit + 1)
    except psycopg.errors.QueryCanceled:
        return ExecResult(sql=cleaned, error="query timed out", error_kind="timeout",
                          elapsed_s=time.perf_counter() - start)
    except psycopg.Error as exc:
        message = (getattr(exc.diag, "message_primary", None) or str(exc)).strip()
        return ExecResult(sql=cleaned, error=message, error_kind="sql_error",
                          elapsed_s=time.perf_counter() - start)

    return ExecResult(sql=cleaned, columns=columns,
                      rows=[[_plain(v) for v in row] for row in fetched[:row_limit]],
                      truncated=len(fetched) > row_limit, elapsed_s=time.perf_counter() - start)
