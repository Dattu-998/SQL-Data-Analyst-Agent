"""Describe the database to the LLM, read live from information_schema as agent_ro.

The baseline gets table and column names, types and keys only: no comments, because the
table comments carry business rules (test accounts, shipping not in revenue) and would leak
part of the glossary into the baseline.
"""

from functools import lru_cache

from .db import connect

COLUMNS_SQL = """
SELECT c.table_name, c.column_name, c.data_type, c.is_nullable
FROM information_schema.columns c
JOIN information_schema.tables t USING (table_schema, table_name)
WHERE c.table_schema = 'shop' AND t.table_type = 'BASE TABLE'
ORDER BY c.table_name, c.ordinal_position
"""

# pg_catalog, not information_schema: information_schema.table_constraints hides constraints
# from roles that only have SELECT, which is exactly agent_ro.
KEYS_SQL = """
SELECT cl.relname, a.attname,
       CASE con.contype WHEN 'p' THEN 'PRIMARY KEY' ELSE 'FOREIGN KEY' END,
       rcl.relname, ra.attname
FROM pg_constraint con
JOIN pg_class cl ON cl.oid = con.conrelid
JOIN pg_namespace n ON n.oid = cl.relnamespace
CROSS JOIN LATERAL unnest(con.conkey) WITH ORDINALITY AS k(attnum, pos)
JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = k.attnum
LEFT JOIN pg_class rcl ON rcl.oid = con.confrelid
LEFT JOIN pg_attribute ra ON ra.attrelid = con.confrelid AND ra.attnum = con.confkey[k.pos]
WHERE n.nspname = 'shop' AND con.contype IN ('p', 'f')
"""

TABLE_ORDER = ["customers", "products", "orders", "order_items", "returns"]


@lru_cache
def describe_schema() -> str:
    with connect("agent_ro") as conn:
        cols = conn.execute(COLUMNS_SQL).fetchall()
        keys = conn.execute(KEYS_SQL).fetchall()

    pk = {(t, c) for t, c, kind, _, _ in keys if kind == "PRIMARY KEY"}
    fk = {(t, c): f"{rt}.{rc}" for t, c, kind, rt, rc in keys if kind == "FOREIGN KEY"}
    tables: dict[str, list[tuple[str, str]]] = {}
    for table, column, dtype, nullable in cols:
        note = []
        if (table, column) in pk:
            note.append("primary key")
        if (table, column) in fk:
            note.append(f"references {fk[(table, column)]}")
        if nullable == "YES":
            note.append("nullable")
        tables.setdefault(table, []).append((f"{column} {dtype}", ", ".join(note)))

    def render(table: str) -> str:
        lines = []
        for i, (col, note) in enumerate(tables[table]):
            sep = "," if i < len(tables[table]) - 1 else ""
            lines.append(f"  {col}{sep}" + (f"  -- {note}" if note else ""))
        return f"shop.{table} (\n" + "\n".join(lines) + "\n)"

    order = sorted(tables, key=lambda t: TABLE_ORDER.index(t) if t in TABLE_ORDER else 99)
    return "\n\n".join(render(t) for t in order)


@lru_cache
def table_info() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """({table: columns}, {table: primary-key columns}) for the shop schema, read live.
    Used by the result checks to tell one-to-many joins from one-to-one joins."""
    with connect("agent_ro") as conn:
        cols = conn.execute(COLUMNS_SQL).fetchall()
        keys = conn.execute(KEYS_SQL).fetchall()
    columns: dict[str, set[str]] = {}
    for table, column, _, _ in cols:
        columns.setdefault(table, set()).add(column)
    primary: dict[str, set[str]] = {}
    for table, column, kind, _, _ in keys:
        if kind == "PRIMARY KEY":
            primary.setdefault(table, set()).add(column)
    return columns, primary
