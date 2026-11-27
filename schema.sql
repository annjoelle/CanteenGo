-- CanteenGo database schema (SQLite), version 2
-- Created automatically by db.init_db(). Delete canteengo.db to rebuild from scratch.

-- Student accounts. Enrolment is NOT verified (we have no student list); see README limitations.
CREATE TABLE IF NOT EXISTS students (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    student_number TEXT    COLLATE NOCASE NOT NULL UNIQUE,
    name           TEXT    NOT NULL,
    email          TEXT    COLLATE NOCASE NOT NULL UNIQUE,
    password_hash  TEXT    NOT NULL,           -- never the plain password
    created_at     TEXT    NOT NULL
);

-- Merchant accounts. One account = one stall.
CREATE TABLE IF NOT EXISTS merchants (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    COLLATE NOCASE NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    name          TEXT    NOT NULL,            -- stall name
    category      TEXT    NOT NULL,
    location_note TEXT    NOT NULL DEFAULT '', -- e.g. "Canteen 2, near the entrance"
    map_x         INTEGER,                     -- NULL = not placed on the map yet
    map_y         INTEGER,
    is_open       INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL
);
-- Two stalls cannot share a map spot (NULLs are allowed many times)
CREATE UNIQUE INDEX IF NOT EXISTS idx_merchant_spot ON merchants(map_x, map_y);

CREATE TABLE IF NOT EXISTS menu_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_id INTEGER NOT NULL REFERENCES merchants(id),
    name        TEXT    NOT NULL,
    price       REAL    NOT NULL CHECK (price > 0),
    category    TEXT    NOT NULL,
    available   INTEGER NOT NULL DEFAULT 1,    -- merchant's "sold out" switch
    removed     INTEGER NOT NULL DEFAULT 0     -- 1 = deleted by merchant; kept so old orders still make sense
);

-- A choice attached to a product, e.g. "Size" (single) or "Add-ons" (multiple)
CREATE TABLE IF NOT EXISTS variation_groups (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_item_id INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    name         TEXT    NOT NULL,
    kind         TEXT    NOT NULL CHECK (kind IN ('single', 'multiple'))
                 -- single   = student must pick exactly one option
                 -- multiple = student may pick any number, including none
);

CREATE TABLE IF NOT EXISTS variation_options (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id    INTEGER NOT NULL REFERENCES variation_groups(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    price_delta REAL    NOT NULL DEFAULT 0 CHECK (price_delta >= 0)   -- added to the product price
);

CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_id    INTEGER NOT NULL REFERENCES merchants(id),
    student_id     INTEGER NOT NULL REFERENCES students(id),
    student_name   TEXT    NOT NULL,           -- copied at order time
    student_number TEXT    NOT NULL,
    pickup_time    TEXT    NOT NULL,           -- HH:MM, 24-hour, same day
    status         TEXT    NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending','preparing','ready','completed','cancelled')),
    total          REAL    NOT NULL,
    created_at     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id),
    menu_item_id INTEGER NOT NULL REFERENCES menu_items(id),
    name         TEXT    NOT NULL,             -- copied at order time so later edits don't change history
    options_text TEXT    NOT NULL DEFAULT '',  -- e.g. "Size: Large; Add-ons: Pearls"
    price        REAL    NOT NULL,             -- unit price including options
    qty          INTEGER NOT NULL CHECK (qty > 0)
);

CREATE INDEX IF NOT EXISTS idx_orders_merchant ON orders(merchant_id, status);
CREATE INDEX IF NOT EXISTS idx_orders_student  ON orders(student_id);
CREATE INDEX IF NOT EXISTS idx_menu_merchant   ON menu_items(merchant_id);
CREATE INDEX IF NOT EXISTS idx_groups_item     ON variation_groups(menu_item_id);
CREATE INDEX IF NOT EXISTS idx_options_group   ON variation_options(group_id);
