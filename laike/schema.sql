-- laik-e database schema (SQLite)
-- Running this file deletes all existing data and creates empty tables.

PRAGMA foreign_keys = OFF;

DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS favourites;
DROP TABLE IF EXISTS basket_items;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS sub_orders;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS pickup_points;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS producer_profiles;
DROP TABLE IF EXISTS users;

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------
-- USERS: one table for all four roles (FR-1, FR-2, FR-21..23)
-- Passwords are stored ONLY as a salted hash, never as plain text (NFR-4).
-- ---------------------------------------------------------------
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    phone         TEXT,
    role          TEXT    NOT NULL
                  CHECK (role IN ('member', 'producer', 'transporter', 'admin')),
    status        TEXT    NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active', 'blocked')),
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Extra details that only producers have (farm page, map – FR-10)
CREATE TABLE producer_profiles (
    user_id     INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    farm_name   TEXT NOT NULL,
    description TEXT,
    location    TEXT,              -- village / town shown on the cards
    latitude    REAL,
    longitude   REAL,
    photo       TEXT               -- file name of an uploaded photo (optional)
);

-- ---------------------------------------------------------------
-- PRODUCTS (FR-3, FR-4, FR-9)
-- Prices are stored in cents (INTEGER) to avoid rounding errors
-- with decimals: €1.80 is stored as 180.
-- ---------------------------------------------------------------
CREATE TABLE categories (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    producer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    name        TEXT    NOT NULL,
    description TEXT,
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
    unit        TEXT    NOT NULL
                CHECK (unit IN ('kg', 'piece', 'bunch', 'litre', 'jar', 'dozen')),
    stock       INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    photo       TEXT,
    is_active   INTEGER NOT NULL DEFAULT 1,   -- 0 = removed by the producer
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------
-- PICK-UP POINTS (FR-12)
-- ---------------------------------------------------------------
CREATE TABLE pickup_points (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    address   TEXT NOT NULL,
    hours     TEXT,                -- when members can collect, e.g. "Fri 16:00–20:00"
    latitude  REAL,
    longitude REAL
);

-- ---------------------------------------------------------------
-- ORDERS (FR-11..13, FR-6..8, FR-17..20)
--
-- One checkout = one row in "orders".
-- The basket is split into one SUB-ORDER per producer (FR-11).
-- Each sub-order has ONE status column, so producer, member and
-- transporter always see the same status (NFR-5).
--
--   PENDING -> READY (producer) -> PICKED_UP (transporter) -> DELIVERED (transporter)
-- ---------------------------------------------------------------
CREATE TABLE orders (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id       INTEGER NOT NULL REFERENCES users(id),
    pickup_point_id INTEGER NOT NULL REFERENCES pickup_points(id),
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sub_orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id       INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    producer_id    INTEGER NOT NULL REFERENCES users(id),
    status         TEXT    NOT NULL DEFAULT 'PENDING'
                   CHECK (status IN ('PENDING', 'READY', 'PICKED_UP', 'DELIVERED')),
    transporter_id INTEGER REFERENCES users(id),
    ready_at       TEXT,
    picked_up_at   TEXT,
    delivered_at   TEXT
);

-- Name, unit and price are COPIED into each item when the order is placed,
-- so old orders stay correct even if the producer later changes the product.
CREATE TABLE order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sub_order_id INTEGER NOT NULL REFERENCES sub_orders(id) ON DELETE CASCADE,
    product_id   INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT    NOT NULL,
    unit         TEXT    NOT NULL,
    price_cents  INTEGER NOT NULL CHECK (price_cents >= 0),
    quantity     INTEGER NOT NULL CHECK (quantity > 0)
);

-- ---------------------------------------------------------------
-- MEMBER FEATURES
-- ---------------------------------------------------------------
-- The basket is kept on the server, so it survives a refresh or a
-- change of device.
CREATE TABLE basket_items (
    member_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    added_at   TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (member_id, product_id)
);

-- FR-14
CREATE TABLE favourites (
    member_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    producer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (member_id, producer_id)
);

-- FR-16: one review per member per producer (the code also checks
-- that the member has ordered from this producer before).
CREATE TABLE reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    producer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment     TEXT,
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (member_id, producer_id)
);

-- Indexes make the most common look-ups fast
CREATE INDEX idx_products_producer  ON products(producer_id);
CREATE INDEX idx_products_category  ON products(category_id);
CREATE INDEX idx_orders_member      ON orders(member_id);
CREATE INDEX idx_suborders_producer ON sub_orders(producer_id, status);
CREATE INDEX idx_suborders_status   ON sub_orders(status);

-- The version of this structure. db.py checks it, so running new code on an
-- old database gives a clear message instead of an error. Raise it together
-- with SCHEMA_VERSION in db.py whenever this file changes.
PRAGMA user_version = 7;
