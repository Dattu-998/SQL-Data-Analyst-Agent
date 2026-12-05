"""Decide whether a returned result matches the gold result.

Rules (also in docs/metrics.md):
- Column names never matter; only values do.
- Column order never matters. Extra returned columns are allowed.
- Every *required* gold column must appear in the result. By default all gold columns are
  required; a question can name fewer (e.g. only revenue and product_id, so the agent may leave
  out product_name).
- Row count must be equal. Row order matters only when the question says ordered: true
  (top-N lists, time series).
- Numbers match within 0.01 absolute (gold values are rounded to 2 decimals), however large.
  Integers and decimals compare as numbers (5 == 5.00).
- Dates and timestamps compare on the date part as ISO text; '2025-01-01' matches 2025-01-01T00:00.
- Text compares exactly after trimming spaces (case matters: 'US' != 'us').
- Percentages are not converted: 41.03 does not match 0.4103.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

ABS_TOL = 0.01  # absolute only: a relative tolerance would let 1,468,831 match 1,468,830.86


@dataclass(frozen=True)
class Match:
    ok: bool
    reason: str

    def __bool__(self) -> bool:
        return self.ok


def _norm(v):
    """Comparable form: numbers -> float, dates -> 'YYYY-MM-DD', text -> stripped str."""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float, Decimal)):
        return float(v)
    if isinstance(v, datetime):
        return v.date().isoformat() if v.time() == datetime.min.time() else v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip()
    if len(s) >= 19 and s[10] == "T" and s.endswith("00:00:00"):  # midnight timestamp as text
        return s[:10]
    return s


def _eq(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, abs_tol=ABS_TOL + 1e-9, rel_tol=0.0)
    return a == b


def _bucket(v):
    """Hashable key that is equal for values _eq considers equal (numbers rounded to 0.01)."""
    if isinstance(v, float):
        return ("n", round(v, 2))
    return ("v", v)


def _col_matches(pred_col, gold_col, ordered: bool) -> bool:
    if ordered:
        return all(_eq(p, g) for p, g in zip(pred_col, gold_col))
    # Unordered: compare sorted, which is exact for text and tolerant for numbers.
    key = lambda v: (v is None, str(type(v)), v if v is not None else 0)  # noqa: E731
    try:
        return all(_eq(p, g) for p, g in zip(sorted(pred_col, key=key), sorted(gold_col, key=key)))
    except TypeError:
        return Counter(map(_bucket, pred_col)) == Counter(map(_bucket, gold_col))


def _rows_match(pred_rows, gold_rows, ordered: bool) -> bool:
    if ordered:
        return all(all(_eq(p, g) for p, g in zip(pr, gr)) for pr, gr in zip(pred_rows, gold_rows))
    remaining = list(pred_rows)
    for g in gold_rows:  # greedy multiset match with tolerance; rows are few
        for i, p in enumerate(remaining):
            if all(_eq(a, b) for a, b in zip(p, g)):
                del remaining[i]
                break
        else:
            return False
    return True


def compare(pred_columns: list[str], pred_rows: list[list], gold_columns: list[str], gold_rows: list[list],
            ordered: bool = False, required_columns: list[str] | None = None) -> Match:
    if not pred_rows and gold_rows:
        return Match(False, "result is empty")
    if len(pred_rows) != len(gold_rows):
        return Match(False, f"row count {len(pred_rows)} != expected {len(gold_rows)}")

    required = required_columns or gold_columns
    unknown = set(required) - set(gold_columns)
    if unknown:
        raise ValueError(f"required columns {unknown} are not gold columns")
    g_idx = [gold_columns.index(c) for c in required]

    pred = [[_norm(v) for v in r] for r in pred_rows]
    gold = [[_norm(r[i]) for i in g_idx] for r in gold_rows]
    n_pred = len(pred_columns) if pred_columns else (len(pred[0]) if pred else 0)
    if n_pred < len(g_idx):
        return Match(False, f"result has {n_pred} columns, expected at least {len(g_idx)}")

    # Values first, ignoring order; then, for ordered questions, the order too.
    found = _find_match(pred, gold, n_pred, required, ordered=False)
    if not found.ok:
        return found
    if ordered and not _find_match(pred, gold, n_pred, required, ordered=True).ok:
        return Match(False, "right rows in the wrong order")
    return Match(True, "match")


def _find_match(pred, gold, n_pred, required, ordered: bool) -> Match:
    pred_cols = [[r[j] for r in pred] for j in range(n_pred)]
    gold_cols = [[r[k] for r in gold] for k in range(len(required))]

    # Candidate result columns for each required gold column (column-wise check first).
    candidates = []
    for k, gcol in enumerate(gold_cols):
        cands = [j for j, pcol in enumerate(pred_cols) if _col_matches(pcol, gcol, ordered)]
        if not cands:
            return Match(False, f"wrong values: no returned column has the expected values of '{required[k]}'")
        candidates.append(cands)

    # Then whole rows, for each one-to-one column assignment (stops values mixing across rows).
    for assignment in itertools.product(*candidates):
        if len(set(assignment)) != len(assignment):
            continue
        if _rows_match([[r[j] for j in assignment] for r in pred], gold, ordered):
            return Match(True, "match")
    return Match(False, "columns match one by one, but not row by row")
