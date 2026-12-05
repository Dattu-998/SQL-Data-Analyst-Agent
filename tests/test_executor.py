import pytest

from sqlagent.executor import UnsafeSQL, check_sql, run_sql
from tests.test_readonly import _db_available

ALLOWED = [
    "SELECT 1",
    "select count(*) from shop.orders;",
    "WITH x AS (SELECT 1 AS a) SELECT * FROM x",
    "SELECT 1 UNION ALL SELECT 2",
    "SELECT o.status, count(*) FROM shop.orders o GROUP BY 1 ORDER BY 1 LIMIT 5",
]
BLOCKED = {
    "delete": "DELETE FROM shop.orders",
    "update": "UPDATE shop.orders SET status = 'x'",
    "insert": "INSERT INTO shop.orders VALUES (1)",
    "drop": "DROP TABLE shop.orders",
    "truncate": "TRUNCATE shop.orders",
    "two statements": "SELECT 1; DROP TABLE shop.orders",
    "select into": "SELECT * INTO evil FROM shop.orders",
    "delete in cte": "WITH d AS (DELETE FROM shop.returns RETURNING *) SELECT * FROM d",
    "row lock": "SELECT * FROM shop.orders FOR UPDATE",
    "copy": "COPY shop.orders TO '/tmp/x'",
    "set": "SET statement_timeout = 0",
    "pg_sleep": "SELECT pg_sleep(10)",
    "set_config": "SELECT set_config('statement_timeout', '0', false)",
    "read file": "SELECT pg_read_file('postgresql.conf')",
    "empty": "   ",
    "not sql": "selec 1",
}


@pytest.mark.parametrize("sql", ALLOWED)
def test_reads_allowed(sql):
    assert check_sql(sql)


@pytest.mark.parametrize("sql", BLOCKED.values(), ids=BLOCKED.keys())
def test_writes_and_tricks_blocked(sql):
    with pytest.raises(UnsafeSQL):
        check_sql(sql)


def test_trailing_semicolon_removed():
    assert check_sql("SELECT 1;  ") == "SELECT 1"


db = pytest.mark.skipif(not _db_available(), reason="shopdb not reachable or not loaded")


@db
def test_run_returns_rows():
    r = run_sql("SELECT status, count(*) AS n FROM shop.orders GROUP BY 1 ORDER BY 1")
    assert r.ok and r.columns == ["status", "n"] and len(r.rows) == 4


@db
def test_run_blocked_sql_never_reaches_database():
    r = run_sql("DELETE FROM shop.orders")
    assert r.error_kind == "unsafe"


@db
def test_run_sql_error_reported_not_raised():
    r = run_sql("SELECT * FROM shop.no_such_table")
    assert r.error_kind == "sql_error" and "does not exist" in r.error


@db
def test_run_row_limit():
    r = run_sql("SELECT generate_series(1, 50)", row_limit=10)
    assert len(r.rows) == 10 and r.truncated


@db
def test_run_timeout():
    # pg_sleep is blocked by the parser, so use a slow cross join instead.
    r = run_sql("SELECT count(*) FROM shop.order_items a, shop.order_items b, shop.order_items c")
    assert r.error_kind == "timeout"
