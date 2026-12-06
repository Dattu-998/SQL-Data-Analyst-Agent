"""Answer receipt: what an answer was based on, so a reader can check it.

Shown with every answer: the SQL, the tables it read, the filters it applied, the assumptions
the model reported, and any warnings from the result checks.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import sqlglot
from sqlglot import exp


@dataclass
class Receipt:
    sql: str
    tables: list[str] = field(default_factory=list)
    filters: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    checks: str = "not run"  # "not run" | "passed" | "flagged"
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_text(self) -> str:
        lines = ["Tables: " + (", ".join(self.tables) or "-")]
        if self.filters:
            lines.append("Filters:")
            lines += [f"  - {f}" for f in self.filters]
        if self.assumptions:
            lines.append("Assumptions:")
            lines += [f"  - {a}" for a in self.assumptions]
        lines.append(f"Result checks: {self.checks}")
        lines += [f"  ! {w}" for w in self.warnings]
        lines += ["SQL:", self.sql]
        return "\n".join(lines)


def _flatten_and(node: exp.Expression) -> list[exp.Expression]:
    if isinstance(node, exp.And):
        return _flatten_and(node.this) + _flatten_and(node.expression)
    if isinstance(node, exp.Paren) and isinstance(node.this, exp.And):
        return _flatten_and(node.this)
    return [node]


def tables_and_filters(sql: str) -> tuple[list[str], list[str]]:
    try:
        tree = sqlglot.parse_one(sql, read="postgres")
    except sqlglot.errors.ParseError:
        return [], []
    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    tables = sorted({".".join(p for p in (t.db, t.name) if p) for t in tree.find_all(exp.Table)
                     if t.name.lower() not in ctes})
    filters: list[str] = []
    full = tree.sql(dialect="postgres")
    clauses = sorted(tree.find_all(exp.Where, exp.Having),  # in reading order (CTEs first)
                     key=lambda c: full.find(c.sql(dialect="postgres")))
    for clause in clauses:
        for cond in _flatten_and(clause.this):
            text = cond.sql(dialect="postgres")
            if text not in filters:
                filters.append(text)
    return tables, filters


def make_receipt(sql: str, assumptions: list[str] | None = None, checks: str = "not run",
                 warnings: list[str] | None = None) -> Receipt:
    tables, filters = tables_and_filters(sql)
    return Receipt(sql=sql, tables=tables, filters=filters,
                   assumptions=[str(a) for a in (assumptions or []) if str(a).strip()],
                   checks=checks, warnings=list(warnings or []))
