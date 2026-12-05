-- E-commerce schema for the SQL agent study. Runs as shop_owner (scripts/rebuild_db.py).
-- Re-runnable: drops and recreates every table in schema "shop".
-- Business definitions (revenue, active customer, ...) live in docs/glossary.md, not here.

SET search_path = shop;

DROP TABLE IF EXISTS returns, order_items, orders, products, customers CASCADE;

CREATE TABLE customers (
    customer_id      integer      PRIMARY KEY,
    first_name       text         NOT NULL,
    last_name        text         NOT NULL,
    email            text         NOT NULL UNIQUE,
    city             text         NOT NULL,
    country          text         NOT NULL,                -- 'US', 'CA', 'GB'
    segment          text         NOT NULL CHECK (segment IN ('consumer', 'business')),
    signup_date      date         NOT NULL,
    is_test_account  boolean      NOT NULL DEFAULT false   -- internal QA accounts
);

CREATE TABLE products (
    product_id    integer        PRIMARY KEY,
    sku           text           NOT NULL UNIQUE,
    product_name  text           NOT NULL,
    category      text           NOT NULL,
    brand         text           NOT NULL,
    list_price    numeric(10,2)  NOT NULL CHECK (list_price > 0),  -- current price, not price paid
    unit_cost     numeric(10,2)  NOT NULL CHECK (unit_cost > 0),
    launched_on   date           NOT NULL,
    is_active     boolean        NOT NULL DEFAULT true
);

CREATE TABLE orders (
    order_id      integer        PRIMARY KEY,
    customer_id   integer        NOT NULL REFERENCES customers,
    ordered_at    timestamp      NOT NULL,
    status        text           NOT NULL CHECK (status IN ('placed', 'shipped', 'delivered', 'cancelled')),
    channel       text           NOT NULL CHECK (channel IN ('web', 'mobile', 'marketplace')),
    shipping_fee  numeric(10,2)  NOT NULL DEFAULT 0 CHECK (shipping_fee >= 0)
);

CREATE TABLE order_items (
    order_item_id    integer        PRIMARY KEY,
    order_id         integer        NOT NULL REFERENCES orders,
    product_id       integer        NOT NULL REFERENCES products,
    quantity         integer        NOT NULL CHECK (quantity > 0),
    unit_price       numeric(10,2)  NOT NULL CHECK (unit_price > 0),  -- price paid per unit
    discount_amount  numeric(10,2)  NOT NULL DEFAULT 0 CHECK (discount_amount >= 0)  -- for the whole line
);

CREATE TABLE returns (
    return_id          integer        PRIMARY KEY,
    order_item_id      integer        NOT NULL REFERENCES order_items,
    returned_at        date           NOT NULL,
    quantity_returned  integer        NOT NULL CHECK (quantity_returned > 0),
    refund_amount      numeric(10,2)  NOT NULL CHECK (refund_amount >= 0),
    reason             text           NOT NULL CHECK (reason IN
                         ('damaged', 'wrong_item', 'not_as_described', 'changed_mind', 'late_delivery'))
);

CREATE INDEX ON orders (customer_id);
CREATE INDEX ON orders (ordered_at);
CREATE INDEX ON order_items (order_id);
CREATE INDEX ON order_items (product_id);
CREATE INDEX ON returns (order_item_id);

COMMENT ON TABLE  customers IS 'One row per customer account, including internal test accounts.';
COMMENT ON COLUMN customers.is_test_account IS 'Internal QA account; excluded from all business metrics.';
COMMENT ON TABLE  products IS 'Product catalogue. list_price is today''s price; the price paid is order_items.unit_price.';
COMMENT ON TABLE  orders IS 'One row per order. Cancelled orders stay in the table with status = cancelled.';
COMMENT ON COLUMN orders.shipping_fee IS 'Charged to the customer; not part of revenue.';
COMMENT ON TABLE  order_items IS 'One row per product line in an order.';
COMMENT ON COLUMN order_items.discount_amount IS 'Total discount on the line (not per unit).';
COMMENT ON TABLE  returns IS 'One row per return of some or all units of an order line.';
