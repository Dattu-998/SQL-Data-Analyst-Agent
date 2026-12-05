"""Recompute every gold answer in plain Python from the generated data (no SQL), following
docs/glossary.md, and compare with eval/gold/*.json. Catches gold SQL that runs but is wrong.

Needs no database: the data generator is deterministic.
"""

import json
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from sqlagent.seed import generate

GOLD = Path(__file__).resolve().parents[1] / "eval" / "gold"
D = lambda x: Decimal(str(x))  # noqa: E731
r2 = lambda x: float(round(Decimal(x), 2))  # noqa: E731


@pytest.fixture(scope="module")
def db():
    data = generate()
    cust = {c[0]: dict(zip(("id", "first", "last", "email", "city", "country", "segment", "signup", "test"), c))
            for c in data["customers"]}
    prod = {p[0]: dict(zip(("id", "sku", "name", "category", "brand", "list_price", "cost", "launched", "active"), p))
            for p in data["products"]}
    orders = {o[0]: dict(zip(("id", "cust", "at", "status", "channel", "shipping"), o)) for o in data["orders"]}
    items = [dict(zip(("id", "order", "product", "qty", "price", "discount"), i)) for i in data["order_items"]]
    rets = [dict(zip(("id", "item", "at", "qty", "refund", "reason"), r)) for r in data["returns"]]
    return cust, prod, orders, items, rets


def gold(qid):
    return json.loads((GOLD / f"{qid}.json").read_text())["rows"]


def in_year(ts, y):
    return ts.year == y


def valid(o, cust):
    return o["status"] != "cancelled" and not cust[o["cust"]]["test"]


def line_rev(i):
    return i["qty"] * D(i["price"]) - D(i["discount"])


def revenue_lines(db, pred):
    cust, prod, orders, items, _ = db
    return [i for i in items if valid(orders[i["order"]], cust) and pred(orders[i["order"]])]


def test_c01(db):
    cust = db[0]
    n = sum(1 for c in cust.values() if not c["test"] and c["signup"].year == 2025)
    assert gold("C01") == [[n]]


def test_c02(db):
    cust, _, orders, _, _ = db
    n = sum(1 for o in orders.values() if valid(o, cust) and date(2025, 12, 2) <= o["at"].date() <= date(2025, 12, 31))
    assert gold("C02") == [[n]]


def test_c03(db):
    total = sum(line_rev(i) for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)))
    assert gold("C03") == [[r2(total)]]


def test_c04(db):
    by_month = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)):
        by_month[db[2][i["order"]]["at"].month] += line_rev(i)
    assert gold("C04") == [[f"2025-{m:02d}-01", r2(v)] for m, v in sorted(by_month.items())]


def test_c05(db):
    prod = db[1]
    by_p = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)):
        by_p[i["product"]] += line_rev(i)
    top = sorted(by_p.items(), key=lambda kv: -kv[1])[:5]
    assert gold("C05") == [[p, prod[p]["name"], r2(v)] for p, v in top]


def test_c06(db):
    lines = revenue_lines(db, lambda o: o["at"] >= datetime(2025, 10, 1))
    aov = sum(line_rev(i) for i in lines) / len({i["order"] for i in lines})
    assert gold("C06") == [[r2(aov)]]


def test_c07(db):
    cust, _, orders, _, _ = db
    n = sum(1 for o in orders.values()
            if o["status"] == "cancelled" and not cust[o["cust"]]["test"] and in_year(o["at"], 2025))
    assert gold("C07") == [[n]]


def test_c08(db):
    cust, _, orders, _, _ = db
    os_ = [o for o in orders.values() if valid(o, cust) and in_year(o["at"], 2025)]
    pct = D(100) * sum(o["channel"] == "mobile" for o in os_) / len(os_)
    assert gold("C08") == [[r2(pct)]]


def test_c09(db):
    cust, _, orders, _, _ = db
    n = len({o["cust"] for o in orders.values() if valid(o, cust) and o["at"].date() >= date(2025, 10, 3)})
    assert gold("C09") == [[n]]


def test_c10(db):
    cust, prod, orders, items, rets = db
    returned = defaultdict(int)
    for r in rets:
        returned[r["item"]] += r["qty"]
    sold, ret = defaultdict(int), defaultdict(int)
    for i in items:
        o = orders[i["order"]]
        if o["status"] == "delivered" and not cust[o["cust"]]["test"] and in_year(o["at"], 2025):
            cat = prod[i["product"]]["category"]
            sold[cat] += i["qty"]
            ret[cat] += returned[i["id"]]
    assert gold("C10") == [[c, r2(D(100) * ret[c] / sold[c])] for c in sorted(sold)]


def test_c11(db):
    cust, _, orders, items, rets = db
    item_by_id = {i["id"]: i for i in items}
    by_reason = defaultdict(Decimal)
    for r in rets:
        o = orders[item_by_id[r["item"]]["order"]]
        if not cust[o["cust"]]["test"] and r["at"].year == 2025:
            by_reason[r["reason"]] += D(r["refund"])
    assert gold("C11") == [[k, r2(v)] for k, v in sorted(by_reason.items())]


def test_c12(db):
    cust, _, orders, _, _ = db
    by_c = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)):
        by_c[cust[orders[i["order"]]["cust"]]["country"]] += line_rev(i)
    best = max(by_c.items(), key=lambda kv: kv[1])
    assert gold("C12") == [[best[0], r2(best[1])]]


def test_c13(db):
    rets = db[4]
    refund = defaultdict(Decimal)
    for r in rets:
        refund[r["item"]] += D(r["refund"])
    lines = revenue_lines(db, lambda o: in_year(o["at"], 2025))
    net = sum(line_rev(i) for i in lines) - sum(refund[i["id"]] for i in lines)
    assert gold("C13") == [[r2(net)]]


def test_c14(db):
    cust, _, orders, _, _ = db
    first = {}
    for o in orders.values():
        if valid(o, cust):
            first[o["cust"]] = min(first.get(o["cust"], o["at"]), o["at"])
    assert gold("C14") == [[sum(1 for t in first.values() if t.year == 2025)]]


def test_c15(db):
    prod = db[1]
    rev, cost = defaultdict(Decimal), defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)):
        cat = prod[i["product"]]["category"]
        rev[cat] += line_rev(i)
        cost[cat] += i["qty"] * D(prod[i["product"]]["cost"])
    assert gold("C15") == [[c, r2(D(100) * (rev[c] - cost[c]) / rev[c])] for c in sorted(rev)]


def test_c16(db):
    y = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: True):
        y[db[2][i["order"]]["at"].year] += line_rev(i)
    assert gold("C16") == [[r2(D(100) * (y[2025] - y[2024]) / y[2024])]]


def test_c17(db):
    cust, _, orders, _, _ = db
    by_c = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)):
        by_c[orders[i["order"]]["cust"]] += line_rev(i)
    top = sorted(by_c.items(), key=lambda kv: -kv[1])[:10]
    assert gold("C17") == [[c, cust[c]["first"], cust[c]["last"], r2(v)] for c, v in top]


def test_c18(db):
    lines = revenue_lines(db, lambda o: in_year(o["at"], 2025))
    avg = D(sum(i["qty"] for i in lines)) / len({i["order"] for i in lines})
    assert gold("C18") == [[r2(avg)]]


def item_index(db):
    return {i["id"]: i for i in db[3]}


def returns_2025_nontest(db):
    cust, _, orders, _, rets = db
    items = item_index(db)
    out = []
    for r in rets:
        i = items[r["item"]]
        o = orders[i["order"]]
        if not cust[o["cust"]]["test"] and r["at"].year == 2025:
            out.append((r, i, o))
    return out


def test_c19(db):
    cust, _, orders, _, _ = db
    n = sum(1 for o in orders.values()
            if valid(o, cust) and in_year(o["at"], 2025) and cust[o["cust"]]["segment"] == "business")
    assert gold("C19") == [[n]]


def test_c20(db):
    by = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)):
        by[db[2][i["order"]]["channel"]] += line_rev(i)
    assert gold("C20") == [[k, r2(v)] for k, v in sorted(by.items())]


def test_c21(db):
    prod = db[1]
    n = sum(i["qty"] for i in revenue_lines(db, lambda o: in_year(o["at"], 2025))
            if prod[i["product"]]["category"] == "Electronics")
    assert gold("C21") == [[n]]


def test_c22(db):
    cust, _, orders, _, _ = db
    total = sum(D(o["shipping"]) for o in orders.values() if valid(o, cust) and in_year(o["at"], 2025))
    assert gold("C22") == [[r2(total)]]


def test_c23(db):
    assert gold("C23") == [[sum(1 for p in db[1].values() if not p["active"])]]


def test_c24(db):
    prod = db[1]
    by = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)):
        by[prod[i["product"]]["brand"]] += line_rev(i)
    best = max(by.items(), key=lambda kv: kv[1])
    assert gold("C24") == [[best[0], r2(best[1])]]


def test_c25(db):
    total = sum(line_rev(i) for i in revenue_lines(db, lambda o: o["at"].date() >= date(2025, 10, 3)))
    assert gold("C25") == [[r2(total)]]


def test_c26(db):
    cust, _, orders, _, _ = db
    ordered = {o["cust"] for o in orders.values() if o["status"] != "cancelled"}
    assert gold("C26") == [[sum(1 for c in cust.values() if not c["test"] and c["id"] not in ordered)]]


def test_c27(db):
    total = sum(D(i["discount"]) for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)))
    assert gold("C27") == [[r2(total)]]


def test_c28(db):
    rows = returns_2025_nontest(db)
    avg = D(sum((r["at"] - o["at"].date()).days for r, _, o in rows)) / len(rows)
    assert gold("C28") == [[r2(avg)]]


def test_c29(db):
    cust, _, orders, _, _ = db
    by = defaultdict(set)
    for o in orders.values():
        if valid(o, cust) and o["at"].date() >= date(2025, 10, 3):
            by[cust[o["cust"]]["country"]].add(o["cust"])
    assert gold("C29") == [[k, len(v)] for k, v in sorted(by.items())]


def test_c30(db):
    cust, _, orders, _, _ = db
    by = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: True):
        o = orders[i["order"]]
        by[(cust[o["cust"]]["country"], o["at"].year)] += line_rev(i)
    assert gold("C30") == [[k[0], k[1], r2(v)] for k, v in sorted(by.items())]


def test_c31(db):
    cust, _, orders, _, _ = db
    n = defaultdict(int)
    for o in orders.values():
        if valid(o, cust) and in_year(o["at"], 2025):
            n[o["cust"]] += 1
    assert gold("C31") == [[sum(1 for v in n.values() if v > 5)]]


def test_c32(db):
    cust, _, orders, _, _ = db
    total = sum(line_rev(i) for i in revenue_lines(db, lambda o: in_year(o["at"], 2025))
                if cust[orders[i["order"]]["cust"]]["signup"].year == 2025)
    assert gold("C32") == [[r2(total)]]


def test_c33(db):
    prod = db[1]
    by = defaultdict(int)
    for r, i, _ in returns_2025_nontest(db):
        by[i["product"]] += r["qty"]
    top = sorted(by.items(), key=lambda kv: -kv[1])[:3]
    assert gold("C33") == [[p, prod[p]["name"], v] for p, v in top]


def test_c34(db):
    rows = returns_2025_nontest(db)
    assert gold("C34") == [[r2(sum(D(r["refund"]) for r, _, _ in rows) / len(rows))]]


def test_c35(db):
    refund = defaultdict(Decimal)
    for r in db[4]:
        refund[r["item"]] += D(r["refund"])
    by = defaultdict(Decimal)
    for i in revenue_lines(db, lambda o: in_year(o["at"], 2025)):
        q = (db[2][i["order"]]["at"].month - 1) // 3 + 1
        by[q] += line_rev(i) - refund[i["id"]]
    assert gold("C35") == [[q, r2(v)] for q, v in sorted(by.items())]


def test_c36(db):
    prod = db[1]
    orders_ = {i["order"] for i in revenue_lines(db, lambda o: in_year(o["at"], 2025))
               if prod[i["product"]]["category"] == "Electronics"}
    assert gold("C36") == [[len(orders_)]]
