"""Safeguard 3 result checks and the answer receipt. Pure Python except the gold sweep."""

import pytest

from sqlagent.checks import check_dates, check_empty, check_fanout, check_result
from sqlagent.questions import load_questions
from sqlagent.receipt import make_receipt
from tests.test_readonly import _db_available

import sqlglot

COLS = {
    "customers": {"customer_id", "country", "is_test_account", "signup_date"},
    "products": {"product_id", "category", "list_price", "unit_cost", "brand"},
    "orders": {"order_id", "customer_id", "ordered_at", "status", "shipping_fee", "channel"},
    "order_items": {"order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount_amount"},
    "returns": {"return_id", "order_item_id", "returned_at", "quantity_returned", "refund_amount", "reason"},
}
PK = {"customers": {"customer_id"}, "products": {"product_id"}, "orders": {"order_id"},
      "order_items": {"order_item_id"}, "returns": {"return_id"}}


def fanout(sql):
    return check_fanout(sqlglot.parse_one(sql, read="postgres"), COLS, PK)


def dates(sql):
    return check_dates(sqlglot.parse_one(sql, read="postgres"))


# --- empty ---------------------------------------------------------------------------------

@pytest.mark.parametrize("rows", [[], [[None]], [[None, None]], [[0]], [[0.0, None]]])
def test_empty_flagged(rows):
    assert [i.kind for i in check_empty(["x"], rows)] == ["empty"]


@pytest.mark.parametrize("rows", [[[5]], [["US", 0]], [[0], [3]], [["a"]]])
def test_non_empty_not_flagged(rows):
    assert check_empty(["x"], rows) == []


# --- dates ---------------------------------------------------------------------------------

@pytest.mark.parametrize("sql", [
    "SELECT count(*) FROM shop.orders WHERE ordered_at >= current_date - interval '30 days'",
    "SELECT count(*) FROM shop.orders WHERE ordered_at >= now() - interval '1 year'",
    "SELECT count(*) FROM shop.orders WHERE ordered_at >= '2026-02-01'",
    "SELECT count(*) FROM shop.orders WHERE ordered_at < '2023-06-01'",
    "SELECT count(*) FROM shop.orders WHERE extract(year from ordered_at) = 2026",
    "SELECT count(*) FROM shop.orders WHERE date_part('year', ordered_at) IN (2023, 2024)",
])
def test_date_problems_flagged(sql):
    assert [i.kind for i in dates(sql)] == ["date_range"]


@pytest.mark.parametrize("sql", [
    "SELECT count(*) FROM shop.orders WHERE ordered_at >= '2025-01-01' AND ordered_at < '2026-01-01'",
    "SELECT count(*) FROM shop.orders WHERE extract(year from ordered_at) = 2025",
    "SELECT count(*) FROM shop.orders WHERE ordered_at >= DATE '2025-12-31' - INTERVAL '89 days'",
    "SELECT count(*) FROM shop.orders WHERE status = 'cancelled' LIMIT 2030",
])
def test_good_dates_not_flagged(sql):
    assert dates(sql) == []


# --- fan-out -------------------------------------------------------------------------------

KNOWN_BAD_JOIN = """
SELECT sum(oi.quantity * oi.unit_price - oi.discount_amount) AS revenue
FROM shop.orders o
JOIN shop.order_items oi ON oi.order_id = o.order_id
LEFT JOIN shop.returns r ON r.order_item_id = oi.order_item_id
"""


def test_known_bad_join_is_flagged():
    issues = fanout(KNOWN_BAD_JOIN)
    assert len(issues) == 1 and issues[0].kind == "fanout"
    assert "returns" in issues[0].message


@pytest.mark.parametrize("sql", [
    # order-level column summed after joining its lines
    "SELECT sum(o.shipping_fee) FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id",
    # USING join, unqualified column
    "SELECT sum(shipping_fee) FROM shop.orders JOIN shop.order_items USING (order_id)",
    # inside a CTE
    "WITH t AS (SELECT o.order_id, sum(o.shipping_fee) s FROM shop.orders o "
    "JOIN shop.order_items oi ON oi.order_id = o.order_id GROUP BY 1) SELECT sum(s) FROM t",
    # count of a column, not distinct
    "SELECT count(o.order_id) FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id",
    # count(*) counts order lines, not orders
    "SELECT count(*) FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id "
    "JOIN shop.products p ON p.product_id = oi.product_id WHERE p.category = 'Electronics'",
    # a CTE that repeats orders, counted later
    "WITH f AS (SELECT o.order_id FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id) "
    "SELECT count(*) FROM f",
])
def test_other_fanouts_flagged(sql):
    assert [i.kind for i in fanout(sql)] == ["fanout"]


@pytest.mark.parametrize("sql", [
    # many-side column: correct
    "SELECT sum(oi.quantity) FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id",
    # joining the one side by its key does not multiply
    "SELECT sum(oi.quantity) FROM shop.order_items oi JOIN shop.products p ON p.product_id = oi.product_id "
    "JOIN shop.orders o ON o.order_id = oi.order_id JOIN shop.customers c ON c.customer_id = o.customer_id",
    # returns aggregated per line first (the glossary's advice)
    "WITH r AS (SELECT order_item_id, sum(refund_amount) refunds FROM shop.returns GROUP BY 1) "
    "SELECT sum(oi.unit_price * oi.quantity - coalesce(r.refunds, 0)) FROM shop.order_items oi "
    "LEFT JOIN r ON r.order_item_id = oi.order_item_id",
    # distinct count is safe
    "SELECT count(DISTINCT o.order_id) FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id",
    # the same CTE with DISTINCT is safe
    "WITH f AS (SELECT DISTINCT o.order_id FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id) "
    "SELECT count(*) FROM f",
    # EXISTS instead of a join
    "SELECT count(*) FROM shop.orders o WHERE EXISTS (SELECT 1 FROM shop.order_items oi WHERE oi.order_id = o.order_id)",
    # min/max are safe
    "SELECT max(o.shipping_fee) FROM shop.orders o JOIN shop.order_items oi ON oi.order_id = o.order_id",
])
def test_safe_joins_not_flagged(sql):
    assert fanout(sql) == []


@pytest.mark.skipif(not _db_available(), reason="shopdb not reachable or not loaded")
def test_no_false_alarms_on_gold_answers():
    for split in ("dev", "holdout"):
        for q in load_questions(split):
            if q.type == "clear":
                gold = q.gold()
                assert check_result(q.raw["gold_sql"], gold["columns"], gold["rows"]) == [], q.id


# --- receipt -------------------------------------------------------------------------------

def test_receipt_lists_tables_filters_assumptions():
    sql = ("WITH x AS (SELECT order_id FROM shop.orders WHERE status <> 'cancelled') "
           "SELECT count(*) FROM x JOIN shop.order_items oi USING (order_id) "
           "WHERE oi.quantity > 1 AND oi.discount_amount = 0")
    r = make_receipt(sql, ["Excluded cancelled orders"], "passed", [])
    assert r.tables == ["shop.order_items", "shop.orders"]
    assert r.filters == ["status <> 'cancelled'", "oi.quantity > 1", "oi.discount_amount = 0"]
    assert r.assumptions == ["Excluded cancelled orders"]
    text = r.to_text()
    assert "Tables: shop.order_items, shop.orders" in text and "Result checks: passed" in text
