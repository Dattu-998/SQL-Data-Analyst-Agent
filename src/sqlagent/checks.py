"""Safeguard 3: checks on a query and its result, run after the query succeeds.

Each check returns Issues. The agent ("checks" version) sends the issues back to the LLM once so
it can fix the query; whatever is still flagged after that is attached to the answer as a warning.

- empty result: no rows, only NULLs, or a single all-zero row
- date range: uses the real current date, or filters on dates/years outside the data
- join fan-out: SUM/AVG/COUNT over a table whose rows were multiplied by a one-to-many join
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

import sqlglot
from sqlglot import exp

DATA_START = date(2024, 1, 1)
DATA_END = date(2025, 12, 31)
AS_OF = DATA_END
# An exclusive upper bound one day after the data ends is normal ("< '2026-01-01'").
LATEST_BOUND = date(2026, 1, 1)
DATA_YEARS = {DATA_START.year, DATA_END.year}

DATE_TEXT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
NOW_FUNCTIONS = (exp.CurrentDate, exp.CurrentTimestamp, exp.CurrentTime)
NOW_NAMES = {"now", "localtimestamp", "localtime", "clock_timestamp", "statement_timestamp",
             "transaction_timestamp", "current_date", "current_timestamp"}
SUMMING = (exp.Sum, exp.Avg, exp.Count)


@dataclass(frozen=True)
class Issue:
    kind: str  # empty | date_range | fanout
    message: str


def check_result(sql: str, columns: list[str], rows: list[list],
                 table_columns: dict[str, set[str]] | None = None,
                 primary_keys: dict[str, set[str]] | None = None) -> list[Issue]:
    """All checks. Table metadata defaults to the live schema."""
    if table_columns is None or primary_keys is None:
        from .schema import table_info

        table_columns, primary_keys = table_info()
    try:
        tree = sqlglot.parse_one(sql, read="postgres")
    except sqlglot.errors.ParseError:
        tree = None
    issues = check_empty(columns, rows)
    if tree is not None:
        issues += check_dates(tree)
        issues += check_fanout(tree, table_columns, primary_keys)
    return issues


# --- empty result -------------------------------------------------------------------------

def check_empty(columns: list[str], rows: list[list]) -> list[Issue]:
    if not rows:
        return [Issue("empty", "the query returned no rows")]
    values = [v for row in rows for v in row]
    if all(v is None for v in values):
        return [Issue("empty", "the query returned only NULL values")]
    if len(rows) == 1:
        numbers = [v for v in rows[0] if isinstance(v, (int, float)) and not isinstance(v, bool)]
        # Only unlabelled zeros: ('US', 0) can be a real answer, a lone 0 rarely is.
        if numbers and all(v is None or v == 0 for v in rows[0]):
            return [Issue("empty", "the result is zero, which usually means the filters matched nothing")]
    return []


# --- date range ---------------------------------------------------------------------------

def _is_now(node: exp.Expression) -> bool:
    if isinstance(node, NOW_FUNCTIONS):
        return True
    return isinstance(node, exp.Anonymous) and node.name.lower() in NOW_NAMES


def _mentions_year(node: exp.Expression) -> bool:
    text = node.sql(dialect="postgres").lower()
    return "year" in text and ("extract" in text or "date_part" in text)


def check_dates(tree: exp.Expression) -> list[Issue]:
    issues: list[Issue] = []
    if any(_is_now(n) for n in tree.walk()):
        issues.append(Issue("date_range", f"the query uses the real current date; this data's "
                                          f"'today' is {AS_OF.isoformat()}"))
    outside: set[str] = set()
    for lit in tree.find_all(exp.Literal):
        if not lit.is_string:
            continue
        m = DATE_TEXT.match(lit.this)
        if not m:
            continue
        try:
            d = date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            continue
        if d < DATA_START or d > LATEST_BOUND:
            outside.add(d.isoformat())
    for cmp in tree.find_all(exp.EQ, exp.GT, exp.GTE, exp.LT, exp.LTE, exp.NEQ, exp.In, exp.Between):
        parts = [cmp.this] + ([cmp.expression] if cmp.args.get("expression") else []) \
            + list(cmp.args.get("expressions") or []) + [cmp.args[k] for k in ("low", "high") if cmp.args.get(k)]
        if not any(_mentions_year(p) for p in parts if p is not None):
            continue
        for p in parts:
            if isinstance(p, exp.Literal) and p.is_number:
                year = int(float(p.this))
                if 1900 <= year <= 2100 and year not in DATA_YEARS:
                    outside.add(str(year))
    if outside:
        issues.append(Issue("date_range", f"the query filters on {', '.join(sorted(outside))}, outside "
                                          f"the data ({DATA_START.isoformat()} to {DATA_END.isoformat()})"))
    return issues


# --- join fan-out -------------------------------------------------------------------------

def _own(node: exp.Expression, select: exp.Select) -> bool:
    """True if node belongs to this SELECT, not to a subquery nested inside it."""
    return node.find_ancestor(exp.Select) is select


def _sources(select: exp.Select, cte_names: set[str]) -> list[tuple[str, str | None, exp.Expression | None]]:
    """(alias, real table name or None if unknown, join node or None for FROM) in join order."""
    out = []
    from_ = select.args.get("from") or select.args.get("from_")
    items = [(from_.this, None)] if from_ is not None else []
    items += [(j.this, j) for j in select.args.get("joins") or []]
    for item, join in items:
        if isinstance(item, exp.Table):
            name = item.name.lower()
            out.append((item.alias_or_name.lower(), None if name in cte_names else name, join))
        else:
            out.append(((item.alias_or_name or "").lower(), None, join))
    return out


def _join_columns(join: exp.Expression, alias: str, table_columns_of: dict[str, set[str]]) -> set[str] | None:
    """Columns of `alias` used in this join's equality conditions (None if unknown)."""
    using = join.args.get("using")
    if using:
        return {u.name.lower() for u in using}
    on = join.args.get("on")
    if on is None:
        return None
    cols = set()
    for eq in on.find_all(exp.EQ):
        for side in (eq.this, eq.expression):
            if isinstance(side, exp.Column):
                if side.table.lower() == alias or (not side.table and side.name.lower() in table_columns_of.get(alias, set())):
                    cols.add(side.name.lower())
    return cols


def check_fanout(tree: exp.Expression, table_columns: dict[str, set[str]],
                 primary_keys: dict[str, set[str]]) -> list[Issue]:
    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    issues: list[Issue] = []
    for select in tree.find_all(exp.Select):
        aggs = [a for a in select.find_all(*SUMMING) if _own(a, select)
                and not (isinstance(a, exp.Count) and isinstance(a.this, exp.Distinct))]
        nested = select is not tree and (select.find_ancestor(exp.CTE, exp.Subquery) is not None)
        plain_rows = (not aggs and nested and not select.args.get("distinct")
                      and not select.args.get("group"))
        if not aggs and not plain_rows:
            continue
        sources = _sources(select, cte_names)
        cols_of = {alias: table_columns.get(t, set()) for alias, t, _ in sources if t}
        multiplied: dict[str, str] = {}  # alias -> the table that multiplied it
        seen: list[str] = []
        for alias, table, join in sources:
            if join is not None and table is not None:
                used = _join_columns(join, alias, cols_of)
                key = primary_keys.get(table, set())
                if used is not None and key and not key <= used:
                    for prev in seen:
                        multiplied.setdefault(prev, table)
            seen.append(alias)
        if not multiplied:
            continue

        def owner_of(col: exp.Column) -> str | None:
            return col.table.lower() if col.table else next(
                (a for a, cols in cols_of.items() if col.name.lower() in cols), None)

        if plain_rows:
            # A CTE/subquery that lists rows of a table after a one-to-many join repeats them;
            # counting or summing it later counts them more than once.
            projected = [c for p in select.expressions for c in p.find_all(exp.Column)]
            if projected and all(owner_of(c) in multiplied for c in projected):
                owner = owner_of(projected[0])
                container = select.find_ancestor(exp.CTE, exp.Subquery)
                name = container.alias_or_name or "a subquery"
                issues.append(Issue("fanout", f"{name} returns one row per {multiplied[owner]} row, so "
                                              f"each {owner} row can appear several times (use DISTINCT "
                                              f"or EXISTS)"))
            continue

        for agg in aggs:
            if isinstance(agg, exp.Count) and isinstance(agg.this, exp.Star):
                first = sources[0][0] if sources else "the first table"
                issues.append(Issue("fanout", f"COUNT(*) after joining {', '.join(sorted(set(multiplied.values())))} "
                                              f"counts joined rows, not {first} rows"))
                continue
            for col in agg.find_all(exp.Column):
                owner = col.table.lower() if col.table else next(
                    (a for a, cols in cols_of.items() if col.name.lower() in cols), None)
                if owner in multiplied:
                    fn = agg.key.upper()
                    issues.append(Issue("fanout", f"{fn} over {owner}.{col.name} after joining "
                                                  f"{multiplied[owner]}: one {owner} row can match several "
                                                  f"{multiplied[owner]} rows, so values may be counted more than once"))
                    break
    # Same message can come from several aggregates; keep one of each.
    return list(dict.fromkeys(issues))
