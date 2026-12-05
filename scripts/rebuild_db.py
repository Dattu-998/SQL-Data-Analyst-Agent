"""One command to rebuild the shop data from scratch:

    .venv\\Scripts\\python scripts\\rebuild_db.py

Runs db/schema.sql and loads the deterministic synthetic data as shop_owner, in one transaction
(any failure leaves the previous data untouched). Prints row counts and a data fingerprint;
the fingerprint is identical on every run.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlagent.db import connect  # noqa: E402
from sqlagent.seed import COLUMNS, LOAD_ORDER, generate  # noqa: E402

FINGERPRINT_SQL = """
SELECT md5(string_agg(t, '|' ORDER BY t)) FROM (
    SELECT 'c' || md5(string_agg(c::text, ',' ORDER BY customer_id))   AS t FROM shop.customers c
    UNION ALL SELECT 'p' || md5(string_agg(p::text, ',' ORDER BY product_id))     FROM shop.products p
    UNION ALL SELECT 'o' || md5(string_agg(o::text, ',' ORDER BY order_id))       FROM shop.orders o
    UNION ALL SELECT 'i' || md5(string_agg(i::text, ',' ORDER BY order_item_id))  FROM shop.order_items i
    UNION ALL SELECT 'r' || md5(string_agg(r::text, ',' ORDER BY return_id))      FROM shop.returns r
) x
"""


def main() -> None:
    t0 = time.perf_counter()
    data = generate()
    t1 = time.perf_counter()

    with connect("shop_owner") as conn:
        conn.execute((ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
        with conn.cursor() as cur:
            for table in LOAD_ORDER:
                cols = ", ".join(COLUMNS[table])
                with cur.copy(f"COPY shop.{table} ({cols}) FROM STDIN") as copy:
                    for row in data[table]:
                        copy.write_row(row)
        conn.commit()

    with connect("shop_owner") as conn_ac:
        conn_ac.autocommit = True
        conn_ac.execute("ANALYZE shop.customers, shop.products, shop.orders, shop.order_items, shop.returns")
        counts = {t: conn_ac.execute(f"SELECT count(*) FROM shop.{t}").fetchone()[0] for t in LOAD_ORDER}
        fingerprint = conn_ac.execute(FINGERPRINT_SQL).fetchone()[0]

    t2 = time.perf_counter()
    for table, n in counts.items():
        print(f"{table:<12} {n:>7,} rows")
    print(f"fingerprint  {fingerprint}")
    print(f"generated in {t1 - t0:.1f}s, loaded in {t2 - t1:.1f}s")


if __name__ == "__main__":
    main()
