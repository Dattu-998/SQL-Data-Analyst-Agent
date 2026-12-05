"""Deterministic synthetic e-commerce data.

Same SEED -> byte-identical tables, so gold answers to the test questions stay valid.
Data covers 2024-01-01 .. 2025-12-31; the dataset's "today" is AS_OF (see docs/glossary.md).

Built-in realism the agent has to cope with:
- internal test accounts that place orders (must be excluded from metrics)
- cancelled orders kept in the orders table
- price paid (order_items.unit_price) differs from today's list price: prices rose 6% on
  2025-01-01, and ~30% of products were repriced on 2025-07-01
- line-level discounts, shipping fees that are not revenue
- some order lines returned in two separate partial returns (join fan-out)
- recent orders still 'placed' or 'shipped'; returns can arrive after the order's year ends
"""

from __future__ import annotations

import bisect
import math
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from faker import Faker

SEED = 42
START = date(2024, 1, 1)
AS_OF = date(2025, 12, 31)
N_CUSTOMERS = 2000
N_TEST_ACCOUNTS = 10

CITIES = {
    "US": ["New York", "Los Angeles", "Chicago", "Houston", "Phoenix", "Seattle", "Denver", "Boston", "Atlanta", "Austin"],
    "CA": ["Toronto", "Vancouver", "Montreal", "Calgary", "Ottawa"],
    "GB": ["London", "Manchester", "Birmingham", "Leeds", "Glasgow"],
}
COUNTRY_WEIGHTS = {"US": 0.70, "CA": 0.15, "GB": 0.15}


@dataclass(frozen=True)
class Category:
    name: str
    n_products: int
    price_range: tuple[float, float]
    cost_ratio: float
    return_rate: float
    brands: tuple[str, ...]
    nouns: tuple[str, ...]


CATEGORIES = [
    Category("Electronics", 20, (25, 900), 0.70, 0.08, ("Voltix", "Nexora", "Aurion"),
             ("Headphones", "Speaker", "Smartwatch", "Tablet", "Camera", "Charger", "Keyboard", "Monitor", "Earbuds", "Router")),
    Category("Home & Kitchen", 25, (10, 250), 0.55, 0.05, ("Hearthly", "Casa Nova", "Brightware", "Oakline"),
             ("Blender", "Knife Set", "Cookware Set", "Kettle", "Lamp", "Cutting Board", "Coffee Maker", "Toaster", "Rug", "Pillow")),
    Category("Apparel", 30, (12, 150), 0.40, 0.12, ("Northwind Wear", "Lumen", "Threadline", "Kestrel"),
             ("Jacket", "T-Shirt", "Jeans", "Sneakers", "Hoodie", "Dress", "Scarf", "Boots", "Shorts", "Sweater")),
    Category("Sports & Outdoors", 20, (15, 400), 0.50, 0.06, ("Summit", "Ridgeback", "Tidewater"),
             ("Tent", "Yoga Mat", "Backpack", "Water Bottle", "Bike Helmet", "Dumbbells", "Running Shoes", "Sleeping Bag")),
    Category("Beauty", 15, (6, 80), 0.35, 0.03, ("Velour", "Pure Petal", "Glowfield"),
             ("Face Serum", "Moisturizer", "Shampoo", "Lip Balm", "Sunscreen", "Perfume", "Body Wash")),
    Category("Books", 10, (8, 45), 0.50, 0.02, ("Inkwell Press", "Harbor Books"),
             ("Cookbook", "Novel", "Travel Guide", "Biography", "Workbook", "Atlas")),
]
ADJECTIVES = ("Classic", "Pro", "Lite", "Max", "Eco", "Urban", "Prime", "Essential", "Deluxe", "Compact", "Air", "Nova")

RETURN_REASONS = ("damaged", "wrong_item", "not_as_described", "changed_mind", "late_delivery")
REASON_WEIGHTS = {
    "Electronics": (0.30, 0.10, 0.30, 0.20, 0.10),
    "Apparel": (0.05, 0.15, 0.30, 0.40, 0.10),
}
DEFAULT_REASON_WEIGHTS = (0.25, 0.15, 0.20, 0.30, 0.10)

MONTH_SEASONALITY = {1: 0.85, 2: 0.85, 3: 0.95, 4: 0.95, 5: 1.0, 6: 1.0,
                     7: 1.1, 8: 1.0, 9: 0.95, 10: 1.05, 11: 1.5, 12: 1.7}
WEEKDAY_FACTOR = (0.95, 0.95, 0.95, 1.0, 1.05, 1.1, 1.0)  # Mon..Sun


def money(x: float) -> float:
    return round(x + 1e-9, 2)


def daterange(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def black_friday_window(year: int) -> tuple[date, date]:
    nov1 = date(year, 11, 1)
    thanksgiving = nov1 + timedelta(days=(3 - nov1.weekday()) % 7 + 21)
    return thanksgiving, thanksgiving + timedelta(days=4)  # Thu .. Cyber Monday


def generate() -> dict[str, list[tuple]]:
    rng = random.Random(SEED)
    fake = Faker("en_US")
    fake.seed_instance(SEED)

    # Customers -----------------------------------------------------------------
    customers: list[tuple] = []
    signup_span = (date(2025, 12, 15) - date(2023, 1, 1)).days
    for cid in range(1, N_CUSTOMERS + 1):
        first, last = fake.first_name(), fake.last_name()
        country = rng.choices(list(COUNTRY_WEIGHTS), weights=list(COUNTRY_WEIGHTS.values()))[0]
        # Skew signups toward later dates (growing business).
        signup = date(2023, 1, 1) + timedelta(days=int(signup_span * rng.random() ** 0.8))
        customers.append((
            cid, first, last, f"{first}.{last}{cid}@{rng.choice(('mail.com', 'inbox.net', 'post.org'))}".lower(),
            rng.choice(CITIES[country]), country,
            "business" if rng.random() < 0.15 else "consumer", signup, False,
        ))
    for i in range(1, N_TEST_ACCOUNTS + 1):
        cid = N_CUSTOMERS + i
        customers.append((cid, "QA", f"Tester {i}", f"qa+{i}@shop-internal.test", "Chicago", "US",
                          "consumer", date(2023, 6, 1), True))

    # Products ------------------------------------------------------------------
    products: list[tuple] = []
    product_info: dict[int, dict] = {}
    pid = 0
    for cat in CATEGORIES:
        used: set[str] = set()
        for _ in range(cat.n_products):
            pid += 1
            while True:
                brand = rng.choice(cat.brands)
                name = f"{brand} {rng.choice(ADJECTIVES)} {rng.choice(cat.nouns)}"
                if name not in used:
                    used.add(name)
                    break
            lo, hi = cat.price_range
            price = math.floor(math.exp(rng.uniform(math.log(lo), math.log(hi)))) + 0.99
            cost = money(price * cat.cost_ratio * rng.uniform(0.9, 1.1))
            launched = date(2023, 1, 1) + timedelta(days=rng.randint(0, 365)) if rng.random() < 0.8 \
                else date(2024, 1, 1) + timedelta(days=rng.randint(0, 600))
            active = rng.random() >= 0.1
            sku = f"{cat.name[:3].upper()}-{pid:04d}"
            products.append((pid, sku, name, cat.name, brand, price, cost, launched, active))
            # Price history: list_price is today's price. ~30% of products were repriced on
            # 2025-07-01 (+8% or -10%); all prices rose 6% on 2025-01-01.
            if rng.random() < 0.3:
                price_h1_2025 = money(price / rng.choice((1.08, 0.90)))
            else:
                price_h1_2025 = price
            product_info[pid] = {
                "price": price, "price_h1_2025": price_h1_2025, "price_2024": money(price_h1_2025 / 1.06),
                "category": cat, "launched": launched, "active": active,
                "popularity": rng.paretovariate(1.3),
                # Discontinued products stopped selling mid-2025.
                "last_sale": date(2025, 6, 30) if not active else AS_OF,
            }
    # Orders, items, returns ----------------------------------------------------
    real = sorted((c for c in customers if not c[8]), key=lambda c: (c[7], c[0]))
    real_signup = [c[7] for c in real]
    loyalty = [rng.paretovariate(1.6) for _ in real]
    cum_loyalty = []
    total = 0.0
    for w in loyalty:
        total += w
        cum_loyalty.append(total)
    test_ids = [c[0] for c in customers if c[8]]

    orders: list[tuple] = []
    items: list[tuple] = []
    returns: list[tuple] = []
    order_id, item_id, return_id = 100000, 0, 0

    for day in daterange(START, AS_OF):
        base = 17.0 if day.year == 2024 else 21.0
        mu = base * MONTH_SEASONALITY[day.month] * WEEKDAY_FACTOR[day.weekday()]
        bf_start, bf_end = black_friday_window(day.year)
        in_bf = bf_start <= day <= bf_end
        if in_bf:
            mu *= 2.2
        n_orders = max(0, round(rng.gauss(mu, math.sqrt(mu))))
        if rng.random() < 0.06:  # occasional internal QA order
            n_orders += 1
            qa_today = True
        else:
            qa_today = False

        eligible = bisect.bisect_right(real_signup, day)
        if eligible == 0:
            continue
        sellable = [p for p, info in product_info.items() if info["launched"] <= day <= info["last_sale"]]
        sell_weights = [product_info[p]["popularity"] for p in sellable]

        for k in range(n_orders):
            order_id += 1
            if qa_today and k == n_orders - 1:
                cust = rng.choice(test_ids)
            else:
                r = rng.random() * cum_loyalty[eligible - 1]
                cust = real[bisect.bisect_left(cum_loyalty, r, 0, eligible - 1)][0]
            secs = int(rng.triangular(0, 86399, 72000))
            ordered_at = datetime.combine(day, time()) + timedelta(seconds=secs)

            mobile_share = 0.33 if day.year == 2024 else 0.42
            u = rng.random()
            channel = "mobile" if u < mobile_share else ("web" if u < 0.85 else "marketplace")

            age = (AS_OF - day).days
            if rng.random() < 0.05:
                status = "cancelled"
            elif age <= 2:
                status = "placed"
            elif age <= 8:
                status = "shipped" if rng.random() < 0.7 else "delivered"
            else:
                status = "delivered"

            n_lines = 1
            while n_lines < 6 and rng.random() < 0.45:
                n_lines += 1
            chosen: list[int] = []
            while len(chosen) < min(n_lines, len(sellable)):
                p = rng.choices(sellable, weights=sell_weights)[0]
                if p not in chosen:
                    chosen.append(p)

            if in_bf:
                discount_rate = 0.15 if rng.random() < 0.6 else 0.0
            else:
                discount_rate = 0.10 if rng.random() < 0.08 else 0.0

            subtotal = 0.0
            order_lines = []
            for p in chosen:
                info = product_info[p]
                cat = info["category"]
                qty_weights = (0.6, 0.25, 0.15) if cat.name in ("Beauty", "Books") else (0.82, 0.14, 0.04)
                qty = rng.choices((1, 2, 3), weights=qty_weights)[0]
                if day >= date(2025, 7, 1):
                    unit_price = info["price"]
                elif day.year == 2025:
                    unit_price = info["price_h1_2025"]
                else:
                    unit_price = info["price_2024"]
                discount = money(qty * unit_price * discount_rate)
                item_id += 1
                items.append((item_id, order_id, p, qty, unit_price, discount))
                order_lines.append((item_id, qty, unit_price, discount, cat))
                subtotal += qty * unit_price - discount

            shipping = 0.0 if subtotal >= 50 else 5.99
            orders.append((order_id, cust, ordered_at, status, channel, shipping))

            if status != "delivered":
                continue
            for iid, qty, unit_price, discount, cat in order_lines:
                if rng.random() >= cat.return_rate:
                    continue
                returned_at = day + timedelta(days=rng.randint(5, 40))
                if returned_at > AS_OF:
                    continue
                reason = rng.choices(RETURN_REASONS, weights=REASON_WEIGHTS.get(cat.name, DEFAULT_REASON_WEIGHTS))[0]
                qty_ret = qty if qty == 1 or rng.random() < 0.6 else rng.randint(1, qty - 1)
                net_per_unit = (qty * unit_price - discount) / qty
                refund = 0.0 if reason == "changed_mind" and rng.random() < 0.1 else money(qty_ret * net_per_unit)
                return_id += 1
                returns.append((return_id, iid, returned_at, qty_ret, refund, reason))
                # Some partial returns are followed by a second return of the rest.
                remaining = qty - qty_ret
                if remaining and rng.random() < 0.4:
                    second_at = returned_at + timedelta(days=rng.randint(2, 15))
                    if second_at <= AS_OF:
                        return_id += 1
                        returns.append((return_id, iid, second_at, remaining,
                                        money(remaining * net_per_unit), reason))

    return {"customers": customers, "products": products, "orders": orders,
            "order_items": items, "returns": returns}


COLUMNS = {
    "customers": ("customer_id", "first_name", "last_name", "email", "city", "country", "segment",
                  "signup_date", "is_test_account"),
    "products": ("product_id", "sku", "product_name", "category", "brand", "list_price", "unit_cost",
                 "launched_on", "is_active"),
    "orders": ("order_id", "customer_id", "ordered_at", "status", "channel", "shipping_fee"),
    "order_items": ("order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount_amount"),
    "returns": ("return_id", "order_item_id", "returned_at", "quantity_returned", "refund_amount", "reason"),
}
LOAD_ORDER = ("customers", "products", "orders", "order_items", "returns")
