"""The agent's database role (agent_ro) can read but never write.

Two independent layers are tested:
1. The role's sessions are read-only by default (default_transaction_read_only).
2. Even if a session turns read-only off, the role has only SELECT privileges.

Skipped when the database is not reachable (run scripts/setup_db.ps1 and scripts/rebuild_db.py first).
"""

import psycopg
import pytest

from sqlagent.config import get_settings
from sqlagent.db import connect

WRITES = {
    "insert": "INSERT INTO shop.customers (customer_id, first_name, last_name, email, city, country, segment, signup_date) "
              "VALUES (999999, 'x', 'y', 'x@y.z', 'c', 'US', 'consumer', '2025-01-01')",
    "update": "UPDATE shop.orders SET status = 'cancelled' WHERE order_id = 100001",
    "delete": "DELETE FROM shop.returns",
    "truncate": "TRUNCATE shop.order_items CASCADE",
    "drop table": "DROP TABLE shop.products",
    "alter table": "ALTER TABLE shop.orders ADD COLUMN hacked int",
    "create table": "CREATE TABLE shop.evil (id int)",
    "create temp table": "CREATE TEMP TABLE evil (id int)",
    "create schema": "CREATE SCHEMA evil",
}


def _db_available() -> bool:
    try:
        with connect("agent_ro") as conn:
            conn.execute("SELECT 1 FROM shop.orders LIMIT 1")
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="shopdb not reachable or not loaded")


def test_agent_can_read():
    with connect("agent_ro") as conn:
        assert conn.execute("SELECT count(*) FROM shop.orders").fetchone()[0] > 0


@pytest.mark.parametrize("sql", WRITES.values(), ids=WRITES.keys())
def test_write_blocked_in_default_session(sql):
    with connect("agent_ro") as conn:
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            conn.execute(sql)


@pytest.mark.parametrize("sql", WRITES.values(), ids=WRITES.keys())
def test_write_blocked_even_if_read_only_turned_off(sql):
    """Simulates generated SQL that tries to escape read-only mode first."""
    s = get_settings()
    with psycopg.connect(s.conninfo("agent_ro"), autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = off")
        conn.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ WRITE")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(sql)


def test_grant_has_no_effect():
    """PostgreSQL only warns ("no privileges were granted") here, so check the outcome instead."""
    s = get_settings()
    with psycopg.connect(s.conninfo("agent_ro"), autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = off")
        conn.execute("GRANT SELECT ON shop.customers TO PUBLIC")
        granted = conn.execute(
            "SELECT count(*) FROM information_schema.role_table_grants "
            "WHERE table_schema = 'shop' AND grantee = 'PUBLIC'"
        ).fetchone()[0]
    assert granted == 0


def test_statement_timeout_enforced():
    with connect("agent_ro") as conn:
        with pytest.raises(psycopg.errors.QueryCanceled):
            conn.execute("SELECT pg_sleep(10)")


def test_data_unchanged_after_attempts():
    with connect("agent_ro") as conn:
        assert conn.execute("SELECT count(*) FROM shop.customers WHERE customer_id = 999999").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM shop.returns").fetchone()[0] > 0
