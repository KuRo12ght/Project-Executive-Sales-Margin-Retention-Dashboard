-- KopiNusa Roastery Data Warehouse - Star Schema DDL (SQLite 3)
-- Version: 1.0 | Fiscal Year: FY 2025

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Dimension Tables
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_date (
    date_key        INTEGER PRIMARY KEY,         -- YYYYMMDD
    full_date       TEXT NOT NULL UNIQUE,        -- YYYY-MM-DD
    year_num        INTEGER NOT NULL,
    quarter_num     INTEGER NOT NULL,
    quarter_label   TEXT NOT NULL,               -- e.g. 2025-Q1
    month_num       INTEGER NOT NULL,
    month_label     TEXT NOT NULL,               -- YYYY-MM
    month_short     TEXT NOT NULL,               -- Jan..Dec
    day_of_month    INTEGER NOT NULL,
    day_of_week     INTEGER NOT NULL,            -- 1=Mon .. 7=Sun
    day_name        TEXT NOT NULL,
    is_weekend      INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE IF NOT EXISTS dim_branch (
    branch_id           TEXT PRIMARY KEY,
    branch_name         TEXT NOT NULL,
    city                TEXT NOT NULL,
    region              TEXT NOT NULL,
    branch_format       TEXT NOT NULL,
    open_date           TEXT NOT NULL,
    monthly_opex_idr    INTEGER NOT NULL CHECK (monthly_opex_idr >= 0)
);

CREATE TABLE IF NOT EXISTS dim_channel (
    channel_id          TEXT PRIMARY KEY,
    channel_name        TEXT NOT NULL,
    channel_group       TEXT NOT NULL,
    commission_rate     REAL NOT NULL CHECK (commission_rate >= 0 AND commission_rate < 1),
    payment_fee_rate    REAL NOT NULL CHECK (payment_fee_rate >= 0 AND payment_fee_rate < 1),
    packaging_cost_idr  INTEGER NOT NULL CHECK (packaging_cost_idr >= 0),
    settlement_days     INTEGER NOT NULL CHECK (settlement_days >= 0)
);

CREATE TABLE IF NOT EXISTS dim_product (
    sku                 TEXT PRIMARY KEY,
    product_name        TEXT NOT NULL,
    category            TEXT NOT NULL,
    unit_price_idr      INTEGER NOT NULL CHECK (unit_price_idr > 0),
    unit_cogs_idr       INTEGER NOT NULL CHECK (unit_cogs_idr >= 0),
    is_hero             INTEGER NOT NULL CHECK (is_hero IN (0, 1))
);

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id             TEXT PRIMARY KEY,
    signup_date             TEXT,
    cohort_month            TEXT,                -- YYYY-MM (NULL for GUEST-ANON)
    home_branch_id          TEXT REFERENCES dim_branch(branch_id),
    acquisition_channel_id  TEXT REFERENCES dim_channel(channel_id),
    customer_segment        TEXT NOT NULL,
    loyalty_tier            TEXT NOT NULL,
    is_b2b                  INTEGER NOT NULL CHECK (is_b2b IN (0, 1)),
    is_guest                INTEGER NOT NULL CHECK (is_guest IN (0, 1))
);

-- ---------------------------------------------------------------------------
-- Fact Tables
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_orders (
    order_id                TEXT PRIMARY KEY,
    date_key                INTEGER NOT NULL REFERENCES dim_date(date_key),
    order_date              TEXT NOT NULL,       -- YYYY-MM-DD
    order_month             TEXT NOT NULL,       -- YYYY-MM
    order_hour              INTEGER NOT NULL CHECK (order_hour BETWEEN 0 AND 23),
    branch_id               TEXT NOT NULL REFERENCES dim_branch(branch_id),
    channel_id              TEXT NOT NULL REFERENCES dim_channel(channel_id),
    customer_id             TEXT NOT NULL REFERENCES dim_customer(customer_id),
    order_status            TEXT NOT NULL CHECK (order_status IN ('COMPLETED', 'CANCELLED', 'REFUNDED')),
    payment_method          TEXT NOT NULL,
    promo_code              TEXT NOT NULL,
    is_promo                INTEGER NOT NULL CHECK (is_promo IN (0, 1)),
    item_count              INTEGER NOT NULL CHECK (item_count >= 0),
    total_qty               INTEGER NOT NULL CHECK (total_qty >= 0),
    gross_sales_idr         INTEGER NOT NULL CHECK (gross_sales_idr >= 0),
    discount_idr            INTEGER NOT NULL CHECK (discount_idr >= 0),
    net_sales_idr           INTEGER NOT NULL CHECK (net_sales_idr >= 0),
    cogs_idr                INTEGER NOT NULL CHECK (cogs_idr >= 0),
    gross_profit_idr        INTEGER NOT NULL,
    commission_fee_idr      INTEGER NOT NULL CHECK (commission_fee_idr >= 0),
    payment_fee_idr         INTEGER NOT NULL CHECK (payment_fee_idr >= 0),
    packaging_cost_idr      INTEGER NOT NULL CHECK (packaging_cost_idr >= 0),
    contribution_margin_idr INTEGER NOT NULL,
    is_completed            INTEGER NOT NULL CHECK (is_completed IN (0, 1))
);

CREATE TABLE IF NOT EXISTS fact_order_items (
    order_item_id       TEXT PRIMARY KEY,
    order_id            TEXT NOT NULL REFERENCES fact_orders(order_id),
    date_key            INTEGER NOT NULL REFERENCES dim_date(date_key),
    order_month         TEXT NOT NULL,
    branch_id           TEXT NOT NULL REFERENCES dim_branch(branch_id),
    channel_id          TEXT NOT NULL REFERENCES dim_channel(channel_id),
    sku                 TEXT NOT NULL REFERENCES dim_product(sku),
    quantity            INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_idr      INTEGER NOT NULL CHECK (unit_price_idr > 0),
    unit_cogs_idr       INTEGER NOT NULL CHECK (unit_cogs_idr >= 0),
    cogs_was_imputed    INTEGER NOT NULL CHECK (cogs_was_imputed IN (0, 1)),
    line_gross_idr      INTEGER NOT NULL CHECK (line_gross_idr > 0),
    line_discount_idr   INTEGER NOT NULL CHECK (line_discount_idr >= 0),
    line_net_idr        INTEGER NOT NULL CHECK (line_net_idr >= 0),
    line_cogs_idr       INTEGER NOT NULL CHECK (line_cogs_idr >= 0),
    line_gp_idr         INTEGER NOT NULL,
    is_completed        INTEGER NOT NULL CHECK (is_completed IN (0, 1))
);

-- ---------------------------------------------------------------------------
-- ETL Observability & Data Quality Audit Table
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS etl_dq_log (
    dq_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp   TEXT NOT NULL,
    entity_name     TEXT NOT NULL,
    rule_code       TEXT NOT NULL,
    severity        TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'QUARANTINE')),
    record_count    INTEGER NOT NULL CHECK (record_count >= 0),
    description     TEXT NOT NULL
);

-- Indexes for fast analytical slicing
CREATE INDEX IF NOT EXISTS idx_fact_orders_month ON fact_orders(order_month);
CREATE INDEX IF NOT EXISTS idx_fact_orders_branch_channel ON fact_orders(branch_id, channel_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_customer ON fact_orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_status ON fact_orders(order_status);
CREATE INDEX IF NOT EXISTS idx_fact_items_order ON fact_order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_fact_items_sku ON fact_order_items(sku);
CREATE INDEX IF NOT EXISTS idx_fact_items_month ON fact_order_items(order_month);
