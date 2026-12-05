from datetime import date, datetime
from decimal import Decimal

import pytest

from sqlagent.compare import compare

GOLD_COLS = ["product_id", "product_name", "revenue"]
GOLD_ROWS = [[35, "Hearthly Lite Cutting Board", 51234.5], [12, "Oakline Lite Cookware Set", 49000.0],
             [32, "Voltix Pro Camera", 30010.25]]


# --- column names and column order -------------------------------------------------

def test_column_names_ignored():
    assert compare(["id", "name", "total_sales"], GOLD_ROWS, GOLD_COLS, GOLD_ROWS)


def test_column_order_ignored():
    pred = [[r[2], r[0], r[1]] for r in GOLD_ROWS]
    assert compare(["rev", "pid", "pname"], pred, GOLD_COLS, GOLD_ROWS)


def test_extra_columns_allowed():
    pred = [r + [r[2] * 2, "x"] for r in GOLD_ROWS]
    assert compare(GOLD_COLS + ["a", "b"], pred, GOLD_COLS, GOLD_ROWS)


def test_missing_required_column_fails():
    pred = [[r[1], r[2]] for r in GOLD_ROWS]
    m = compare(["product_name", "revenue"], pred, GOLD_COLS, GOLD_ROWS)
    assert not m and "column" in m.reason


def test_missing_optional_column_passes():
    pred = [[r[1], r[2]] for r in GOLD_ROWS]
    assert compare(["product_name", "revenue"], pred, GOLD_COLS, GOLD_ROWS,
                   required_columns=["product_name", "revenue"])


def test_required_column_must_be_a_gold_column():
    with pytest.raises(ValueError):
        compare(GOLD_COLS, GOLD_ROWS, GOLD_COLS, GOLD_ROWS, required_columns=["nope"])


def test_scalar_inside_wider_row():
    assert compare(["n", "note"], [[810, "customers"]], ["customers"], [[810]])


# --- row order ---------------------------------------------------------------------

def test_order_ignored_when_unordered():
    assert compare(GOLD_COLS, list(reversed(GOLD_ROWS)), GOLD_COLS, GOLD_ROWS, ordered=False)


def test_order_enforced_when_ordered():
    m = compare(GOLD_COLS, list(reversed(GOLD_ROWS)), GOLD_COLS, GOLD_ROWS, ordered=True)
    assert not m and m.reason == "right rows in the wrong order"


def test_ordered_match():
    assert compare(GOLD_COLS, GOLD_ROWS, GOLD_COLS, GOLD_ROWS, ordered=True)


def test_values_cannot_mix_across_rows():
    """Each column matches as a set, but the pairs are wrong: must fail."""
    gold = [["a", 1.0], ["b", 2.0]]
    pred = [["a", 2.0], ["b", 1.0]]
    m = compare(["k", "v"], pred, ["k", "v"], gold)
    assert not m


# --- rounding and numeric types ----------------------------------------------------

@pytest.mark.parametrize("pred,ok", [
    (1468830.86, True),
    (1468830.8612, True),        # unrounded
    (Decimal("1468830.86"), True),
    (1468830.87, True),          # within 0.01
    (1468830.88, False),
    (1468831.0, False),          # rounded to whole number loses precision
])
def test_rounding_tolerance(pred, ok):
    assert bool(compare(["x"], [[pred]], ["revenue"], [[1468830.86]])) is ok


def test_int_matches_decimal():
    assert compare(["c"], [[Decimal("810.00")]], ["c"], [[810]])


def test_small_values_use_absolute_tolerance():
    assert compare(["p"], [[41.034]], ["p"], [[41.03]])
    assert not compare(["p"], [[41.05]], ["p"], [[41.03]])


def test_percent_vs_fraction_not_converted():
    assert not compare(["p"], [[0.4103]], ["p"], [[41.03]])


def test_null_handling():
    assert compare(["a"], [[None]], ["a"], [[None]])
    assert not compare(["a"], [[0]], ["a"], [[None]])


# --- dates and text ----------------------------------------------------------------

def test_date_matches_midnight_timestamp():
    gold = [["2025-01-01", 1.0], ["2025-02-01", 2.0]]
    pred = [[datetime(2025, 1, 1), 1.0], [datetime(2025, 2, 1), 2.0]]
    assert compare(["m", "r"], pred, ["month", "revenue"], gold, ordered=True)


def test_date_object_matches_iso_text():
    assert compare(["d"], [[date(2025, 1, 1)]], ["d"], [["2025-01-01"]])


def test_text_is_trimmed_but_case_sensitive():
    assert compare(["c"], [["US  "]], ["c"], [["US"]])
    assert not compare(["c"], [["us"]], ["c"], [["US"]])


# --- shape -------------------------------------------------------------------------

def test_empty_result_fails():
    m = compare(["x"], [], ["x"], [[1]])
    assert not m and m.reason == "result is empty"


def test_row_count_mismatch_fails():
    m = compare(GOLD_COLS, GOLD_ROWS[:2], GOLD_COLS, GOLD_ROWS)
    assert not m and "row count" in m.reason


def test_duplicate_rows_counted():
    assert not compare(["a"], [[1], [1]], ["a"], [[1], [2]])
    assert compare(["a"], [[1], [1]], ["a"], [[1], [1]])


def test_same_values_in_two_columns():
    """Two pred columns carry identical values; the assignment must still be one-to-one."""
    assert compare(["a", "b"], [[1, 1], [2, 2]], ["x", "y"], [[1, 1], [2, 2]])
    assert not compare(["a"], [[1], [2]], ["x", "y"], [[1, 1], [2, 2]])
