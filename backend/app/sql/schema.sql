-- MIST TEA database schema
-- P2: V1 business schema, 15 tables plus two infrastructure tables.
-- Conventions:
--   * Dates: TEXT YYYY-MM-DD (Asia/Shanghai business date)
--   * Months: TEXT YYYY-MM
--   * Timestamps: ISO-8601 text; business timestamps include +08:00
--   * Money: INTEGER cents (*_cents)
--   * Rates: REAL 0..1
--   * Tables are STRICT to reject invalid SQLite type coercions.

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- ---------------------------------------------------------------------------
-- Infrastructure tables (not part of the 15 business tables)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS schema_version (
    version       INTEGER PRIMARY KEY,
    applied_at    TEXT NOT NULL,
    description   TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS app_meta (
    key           TEXT PRIMARY KEY,
    value         TEXT NOT NULL,
    updated_at    TEXT NOT NULL
) STRICT;

-- ---------------------------------------------------------------------------
-- 1. dim_date
-- Grain: one calendar day per row.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_date (
    date_key       TEXT PRIMARY KEY
                   CHECK (date_key GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    year           INTEGER NOT NULL CHECK (year BETWEEN 2000 AND 2100),
    quarter        INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month          INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    day            INTEGER NOT NULL CHECK (day BETWEEN 1 AND 31),
    month_key      TEXT NOT NULL
                   CHECK (month_key GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    week_of_year   INTEGER NOT NULL CHECK (week_of_year BETWEEN 1 AND 53),
    weekday        INTEGER NOT NULL CHECK (weekday BETWEEN 1 AND 7),
    is_weekend     INTEGER NOT NULL DEFAULT 0 CHECK (is_weekend IN (0, 1)),
    is_holiday     INTEGER NOT NULL DEFAULT 0 CHECK (is_holiday IN (0, 1)),
    holiday_name   TEXT,
    UNIQUE (year, month, day)
) STRICT;

-- ---------------------------------------------------------------------------
-- 2. dim_region
-- Grain: one operating region per row.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_region (
    region_id      INTEGER PRIMARY KEY,
    region_code    TEXT NOT NULL UNIQUE,
    region_name    TEXT NOT NULL UNIQUE,
    manager_name   TEXT,
    status         TEXT NOT NULL DEFAULT 'ACTIVE'
                   CHECK (status IN ('ACTIVE', 'INACTIVE')),
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;

-- ---------------------------------------------------------------------------
-- 3. dim_branch
-- Grain: one branch company per row.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_branch (
    branch_id      INTEGER PRIMARY KEY,
    branch_code    TEXT NOT NULL UNIQUE,
    branch_name    TEXT NOT NULL,
    region_id      INTEGER NOT NULL
                   REFERENCES dim_region(region_id)
                   ON UPDATE CASCADE ON DELETE RESTRICT,
    manager_name   TEXT,
    status         TEXT NOT NULL DEFAULT 'ACTIVE'
                   CHECK (status IN ('ACTIVE', 'INACTIVE')),
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (region_id, branch_name)
) STRICT;

-- ---------------------------------------------------------------------------
-- 4. dim_store
-- Grain: one store per row.
-- Direct and franchise stores share the dimension, but franchise terms are
-- only populated for FRANCHISE stores. This is a V1 simplification: a full
-- franchise-contract dimension can be split out in a later version.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_store (
    store_id                 INTEGER PRIMARY KEY,
    store_code               TEXT NOT NULL UNIQUE,
    store_name               TEXT NOT NULL,
    ownership_type           TEXT NOT NULL
                             CHECK (ownership_type IN ('DIRECT', 'FRANCHISE')),
    region_id                INTEGER NOT NULL
                             REFERENCES dim_region(region_id)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    branch_id                INTEGER NOT NULL
                             REFERENCES dim_branch(branch_id)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    city                     TEXT NOT NULL,
    district                 TEXT,
    address                  TEXT,
    store_format             TEXT NOT NULL
                             CHECK (store_format IN ('MALL', 'STREET', 'COMMUNITY', 'TRANSPORT')),
    area_sqm                 REAL NOT NULL CHECK (area_sqm > 0),
    seat_count               INTEGER NOT NULL DEFAULT 0 CHECK (seat_count >= 0),
    open_date                TEXT NOT NULL
                             REFERENCES dim_date(date_key)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    close_date               TEXT
                             REFERENCES dim_date(date_key)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    status                   TEXT NOT NULL DEFAULT 'ACTIVE'
                             CHECK (status IN ('ACTIVE', 'CLOSED', 'RENOVATING')),
    franchisee_name          TEXT,
    franchise_contract_no    TEXT,
    franchise_contract_start TEXT
                             REFERENCES dim_date(date_key)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    franchise_contract_end   TEXT
                             REFERENCES dim_date(date_key)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    royalty_rate             REAL NOT NULL DEFAULT 0
                             CHECK (royalty_rate >= 0 AND royalty_rate <= 1),
    supply_markup_rate       REAL NOT NULL DEFAULT 0
                             CHECK (supply_markup_rate >= 0),
    initial_fee_cents        INTEGER NOT NULL DEFAULT 0
                             CHECK (initial_fee_cents >= 0),
    created_at               TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (close_date IS NULL OR close_date >= open_date),
    CHECK (status <> 'CLOSED' OR close_date IS NOT NULL),
    CHECK (status = 'CLOSED' OR close_date IS NULL),
    CHECK (franchise_contract_end IS NULL OR franchise_contract_start IS NOT NULL),
    CHECK (
        franchise_contract_end IS NULL
        OR franchise_contract_end >= franchise_contract_start
    ),
    CHECK (
        (ownership_type = 'DIRECT'
            AND franchisee_name IS NULL
            AND franchise_contract_no IS NULL
            AND franchise_contract_start IS NULL
            AND franchise_contract_end IS NULL
            AND royalty_rate = 0
            AND supply_markup_rate = 0
            AND initial_fee_cents = 0)
        OR
        (ownership_type = 'FRANCHISE'
            AND franchisee_name IS NOT NULL
            AND franchise_contract_no IS NOT NULL
            AND franchise_contract_start IS NOT NULL
            AND royalty_rate > 0
            AND royalty_rate <= 1
            AND supply_markup_rate >= 0
            AND initial_fee_cents >= 0)
    )
) STRICT;

-- ---------------------------------------------------------------------------
-- 5. dim_product
-- Grain: one sellable SKU per row.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_product (
    product_id          INTEGER PRIMARY KEY,
    sku                 TEXT NOT NULL UNIQUE,
    product_name        TEXT NOT NULL,
    category            TEXT NOT NULL,
    product_type        TEXT NOT NULL
                        CHECK (product_type IN ('DRINK', 'TOPPING', 'SNACK', 'PACKAGE')),
    list_price_cents    INTEGER NOT NULL CHECK (list_price_cents > 0),
    standard_cost_cents INTEGER NOT NULL CHECK (standard_cost_cents >= 0),
    launch_date         TEXT NOT NULL
                        REFERENCES dim_date(date_key)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    delist_date         TEXT
                        REFERENCES dim_date(date_key)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    status              TEXT NOT NULL
                        CHECK (status IN ('ACTIVE', 'INACTIVE', 'SEASONAL')),
    season              TEXT
                        CHECK (season IS NULL OR season IN ('SPRING', 'SUMMER', 'AUTUMN', 'WINTER', 'ALL')),
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (delist_date IS NULL OR delist_date >= launch_date),
    CHECK (status <> 'SEASONAL' OR season IS NOT NULL)
) STRICT;

-- ---------------------------------------------------------------------------
-- 6. dim_channel
-- Grain: one sales channel per row.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_channel (
    channel_id       INTEGER PRIMARY KEY,
    channel_code     TEXT NOT NULL UNIQUE,
    channel_name     TEXT NOT NULL,
    commission_rate  REAL NOT NULL DEFAULT 0
                     CHECK (commission_rate >= 0 AND commission_rate <= 1),
    is_delivery      INTEGER NOT NULL DEFAULT 0
                     CHECK (is_delivery IN (0, 1)),
    status           TEXT NOT NULL DEFAULT 'ACTIVE'
                     CHECK (status IN ('ACTIVE', 'INACTIVE')),
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (is_delivery = 1 OR commission_rate = 0)
) STRICT;

-- ---------------------------------------------------------------------------
-- 7. dim_customer
-- Grain: one member per row.
-- No real PII: only masked phone and hash are stored.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id         INTEGER PRIMARY KEY,
    customer_no         TEXT NOT NULL UNIQUE,
    nickname            TEXT,
    gender              TEXT NOT NULL DEFAULT 'U'
                        CHECK (gender IN ('M', 'F', 'U')),
    birth_date          TEXT
                        CHECK (birth_date IS NULL OR birth_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    phone_masked        TEXT NOT NULL,
    phone_hash          TEXT NOT NULL,
    register_date       TEXT NOT NULL
                        REFERENCES dim_date(date_key)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    register_store_id   INTEGER
                        REFERENCES dim_store(store_id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    register_channel_id INTEGER
                        REFERENCES dim_channel(channel_id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    member_level        TEXT NOT NULL DEFAULT 'BRONZE'
                        CHECK (member_level IN ('BRONZE', 'SILVER', 'GOLD', 'PLATINUM')),
    points              INTEGER NOT NULL DEFAULT 0 CHECK (points >= 0),
    status              TEXT NOT NULL DEFAULT 'ACTIVE'
                        CHECK (status IN ('ACTIVE', 'INACTIVE', 'BLACKLIST')),
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (birth_date IS NULL OR birth_date <= register_date)
) STRICT;

-- ---------------------------------------------------------------------------
-- 8. dim_campaign
-- Grain: one marketing campaign per row.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_campaign (
    campaign_id      INTEGER PRIMARY KEY,
    campaign_code    TEXT NOT NULL UNIQUE,
    campaign_name    TEXT NOT NULL,
    campaign_type    TEXT NOT NULL
                     CHECK (campaign_type IN ('DISCOUNT', 'COUPON', 'NEW_PRODUCT', 'MEMBER_DAY', 'DOUBLE_POINTS')),
    start_date       TEXT NOT NULL
                     REFERENCES dim_date(date_key)
                     ON UPDATE CASCADE ON DELETE RESTRICT,
    end_date         TEXT NOT NULL
                     REFERENCES dim_date(date_key)
                     ON UPDATE CASCADE ON DELETE RESTRICT,
    budget_cents     INTEGER NOT NULL CHECK (budget_cents >= 0),
    cost_bearer      TEXT NOT NULL
                     CHECK (cost_bearer IN ('BRAND', 'FRANCHISE', 'SHARED')),
    channel_scope    TEXT NOT NULL DEFAULT 'ALL'
                     CHECK (channel_scope IN ('ALL', 'DINE_IN', 'PICKUP', 'DELIVERY')),
    target_level     TEXT
                     CHECK (target_level IS NULL OR target_level IN ('BRONZE', 'SILVER', 'GOLD', 'PLATINUM')),
    status           TEXT NOT NULL DEFAULT 'PLANNED'
                     CHECK (status IN ('PLANNED', 'ACTIVE', 'FINISHED', 'CANCELLED')),
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (end_date >= start_date)
) STRICT;

-- ---------------------------------------------------------------------------
-- 9. fact_orders
-- Grain: one customer order header per row.
--
-- Amount chain:
--   gross = sum(item.quantity * item.unit_price)
--   net = gross - discount
--   net_sales = net - refund
--   paid = sum(successful payments)
--
-- Revenue recognition:
--   DIRECT:    brand_revenue = net_sales; franchisee_revenue = 0
--   FRANCHISE: brand_revenue = round(net_sales * royalty_rate); franchisee_revenue = net_sales
--   invalid statuses (CANCELLED, PAYMENT_FAILED): both revenue fields = 0
--
-- Supply revenue and initial franchise fees are outside the 15-table V1 and
-- will be added in a later version.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_orders (
    order_id                  INTEGER PRIMARY KEY,
    order_no                  TEXT NOT NULL UNIQUE,
    store_id                  INTEGER NOT NULL
                              REFERENCES dim_store(store_id)
                              ON UPDATE CASCADE ON DELETE RESTRICT,
    customer_id               INTEGER
                              REFERENCES dim_customer(customer_id)
                              ON UPDATE CASCADE ON DELETE RESTRICT,
    channel_id                INTEGER NOT NULL
                              REFERENCES dim_channel(channel_id)
                              ON UPDATE CASCADE ON DELETE RESTRICT,
    campaign_id               INTEGER
                              REFERENCES dim_campaign(campaign_id)
                              ON UPDATE CASCADE ON DELETE RESTRICT,
    order_date_key            TEXT NOT NULL
                              REFERENCES dim_date(date_key)
                              ON UPDATE CASCADE ON DELETE RESTRICT,
    order_ts                  TEXT NOT NULL
                              CHECK (order_ts GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T*'),
    ownership_type            TEXT NOT NULL
                              CHECK (ownership_type IN ('DIRECT', 'FRANCHISE')),
    royalty_rate_applied      REAL NOT NULL DEFAULT 0
                              CHECK (royalty_rate_applied >= 0 AND royalty_rate_applied <= 1),
    status                    TEXT NOT NULL
                              CHECK (status IN ('PAID', 'COMPLETED', 'CANCELLED', 'PAYMENT_FAILED', 'PARTIAL_REFUND', 'REFUNDED')),
    gross_amount_cents        INTEGER NOT NULL DEFAULT 0 CHECK (gross_amount_cents >= 0),
    discount_amount_cents     INTEGER NOT NULL DEFAULT 0 CHECK (discount_amount_cents >= 0),
    net_amount_cents          INTEGER NOT NULL DEFAULT 0 CHECK (net_amount_cents >= 0),
    paid_amount_cents         INTEGER NOT NULL DEFAULT 0 CHECK (paid_amount_cents >= 0),
    refund_amount_cents       INTEGER NOT NULL DEFAULT 0 CHECK (refund_amount_cents >= 0),
    delivery_fee_cents        INTEGER NOT NULL DEFAULT 0 CHECK (delivery_fee_cents >= 0),
    packaging_fee_cents       INTEGER NOT NULL DEFAULT 0 CHECK (packaging_fee_cents >= 0),
    platform_commission_cents INTEGER NOT NULL DEFAULT 0 CHECK (platform_commission_cents >= 0),
    item_count                INTEGER NOT NULL DEFAULT 0 CHECK (item_count >= 0),
    total_qty                 INTEGER NOT NULL DEFAULT 0 CHECK (total_qty >= 0),
    cancel_reason             TEXT,
    created_at                TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at                TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),

    order_month_key           TEXT GENERATED ALWAYS AS (substr(order_date_key, 1, 7)) STORED,
    is_member_order           INTEGER GENERATED ALWAYS AS
                              (CASE WHEN customer_id IS NULL THEN 0 ELSE 1 END) STORED,
    net_sales_cents           INTEGER GENERATED ALWAYS AS
                              (net_amount_cents - refund_amount_cents) STORED,
    brand_revenue_cents       INTEGER GENERATED ALWAYS AS (
        CASE
            WHEN status IN ('CANCELLED', 'PAYMENT_FAILED') THEN 0
            WHEN ownership_type = 'DIRECT' THEN net_amount_cents - refund_amount_cents
            WHEN ownership_type = 'FRANCHISE' THEN
                CAST(ROUND((net_amount_cents - refund_amount_cents) * royalty_rate_applied) AS INTEGER)
            ELSE 0
        END
    ) STORED,
    franchisee_revenue_cents  INTEGER GENERATED ALWAYS AS (
        CASE
            WHEN ownership_type = 'FRANCHISE'
                 AND status NOT IN ('CANCELLED', 'PAYMENT_FAILED')
            THEN net_amount_cents - refund_amount_cents
            ELSE 0
        END
    ) STORED,

    CHECK (discount_amount_cents <= gross_amount_cents),
    CHECK (net_amount_cents = gross_amount_cents - discount_amount_cents),
    CHECK (refund_amount_cents <= net_amount_cents),
    CHECK (paid_amount_cents <= net_amount_cents),
    CHECK (refund_amount_cents <= paid_amount_cents),
    CHECK (net_sales_cents >= 0),
    CHECK (brand_revenue_cents >= 0),
    CHECK (franchisee_revenue_cents >= 0),
    CHECK (brand_revenue_cents <= net_sales_cents),
    CHECK (franchisee_revenue_cents <= net_sales_cents),
    CHECK (total_qty >= item_count),
    CHECK (status <> 'PAYMENT_FAILED' OR (paid_amount_cents = 0 AND refund_amount_cents = 0)),
    CHECK (status <> 'REFUNDED' OR net_sales_cents = 0),
    CHECK (status = 'CANCELLED' OR cancel_reason IS NULL),
    CHECK (
        (ownership_type = 'DIRECT' AND royalty_rate_applied = 0)
        OR
        (ownership_type = 'FRANCHISE' AND royalty_rate_applied > 0 AND royalty_rate_applied <= 1)
    )
) STRICT;

-- ---------------------------------------------------------------------------
-- 10. fact_order_items
-- Grain: one product line within one order.
-- Derived amounts are generated columns to prevent arithmetic drift.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_order_items (
    order_item_id        INTEGER PRIMARY KEY,
    order_id             INTEGER NOT NULL
                         REFERENCES fact_orders(order_id)
                         ON UPDATE CASCADE ON DELETE CASCADE,
    product_id           INTEGER NOT NULL
                         REFERENCES dim_product(product_id)
                         ON UPDATE CASCADE ON DELETE RESTRICT,
    quantity             INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents     INTEGER NOT NULL CHECK (unit_price_cents >= 0),
    discount_amount_cents INTEGER NOT NULL DEFAULT 0 CHECK (discount_amount_cents >= 0),
    unit_cost_cents      INTEGER NOT NULL CHECK (unit_cost_cents >= 0),
    refund_qty           INTEGER NOT NULL DEFAULT 0 CHECK (refund_qty >= 0),
    refund_amount_cents  INTEGER NOT NULL DEFAULT 0 CHECK (refund_amount_cents >= 0),
    item_note            TEXT,
    created_at           TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),

    gross_amount_cents   INTEGER GENERATED ALWAYS AS
                         (quantity * unit_price_cents) STORED,
    net_amount_cents     INTEGER GENERATED ALWAYS AS
                         (quantity * unit_price_cents - discount_amount_cents) STORED,
    cost_amount_cents    INTEGER GENERATED ALWAYS AS
                         (quantity * unit_cost_cents) STORED,
    gross_profit_cents   INTEGER GENERATED ALWAYS AS
                         (quantity * unit_price_cents - discount_amount_cents - quantity * unit_cost_cents) STORED,

    CHECK (discount_amount_cents <= quantity * unit_price_cents),
    CHECK (refund_qty <= quantity),
    CHECK (refund_amount_cents <= quantity * unit_price_cents - discount_amount_cents)
) STRICT;

-- ---------------------------------------------------------------------------
-- 11. fact_payments
-- Grain: one payment attempt per row.
-- Only payment_status = 'SUCCESS' contributes to order paid_amount.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_payments (
    payment_id       INTEGER PRIMARY KEY,
    order_id         INTEGER NOT NULL
                     REFERENCES fact_orders(order_id)
                     ON UPDATE CASCADE ON DELETE CASCADE,
    payment_no       TEXT NOT NULL UNIQUE,
    payment_method   TEXT NOT NULL
                     CHECK (payment_method IN ('WECHAT', 'ALIPAY', 'CASH', 'CARD', 'OTHER')),
    payment_status   TEXT NOT NULL
                     CHECK (payment_status IN ('SUCCESS', 'FAILED', 'PENDING')),
    amount_cents     INTEGER NOT NULL CHECK (amount_cents >= 0),
    paid_at          TEXT NOT NULL
                     CHECK (paid_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T*'),
    payment_date_key TEXT NOT NULL
                     REFERENCES dim_date(date_key)
                     ON UPDATE CASCADE ON DELETE RESTRICT,
    transaction_ref  TEXT,
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (payment_status <> 'SUCCESS' OR amount_cents > 0)
) STRICT;

-- ---------------------------------------------------------------------------
-- 12. fact_refunds
-- Grain: one refund attempt per row.
-- Only refund_status = 'SUCCESS' contributes to order refund_amount.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_refunds (
    refund_id           INTEGER PRIMARY KEY,
    order_id            INTEGER NOT NULL
                        REFERENCES fact_orders(order_id)
                        ON UPDATE CASCADE ON DELETE CASCADE,
    payment_id          INTEGER
                        REFERENCES fact_payments(payment_id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    refund_no           TEXT NOT NULL UNIQUE,
    refund_amount_cents INTEGER NOT NULL CHECK (refund_amount_cents > 0),
    refund_reason       TEXT NOT NULL
                        CHECK (refund_reason IN ('CUSTOMER_REQUEST', 'QUALITY_ISSUE', 'WRONG_ITEM', 'DELIVERY_ISSUE', 'OTHER')),
    refund_status       TEXT NOT NULL
                        CHECK (refund_status IN ('SUCCESS', 'FAILED', 'PENDING')),
    refunded_at         TEXT NOT NULL
                        CHECK (refunded_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T*'),
    refund_date_key     TEXT NOT NULL
                        REFERENCES dim_date(date_key)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    cost_bearer         TEXT NOT NULL
                        CHECK (cost_bearer IN ('BRAND', 'FRANCHISE', 'PLATFORM', 'SHARED')),
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;

-- ---------------------------------------------------------------------------
-- 13. fact_store_expenses
-- Grain: one store/month/expense-type/scope row.
-- DIRECT_STORE: brand bears cost.
-- FRANCHISE_STORE: franchisee bears cost; kept for store-economics analysis.
-- FRANCHISE_SUPPORT / REGION / HQ: brand-level cost, store_id is null.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_store_expenses (
    expense_id     INTEGER PRIMARY KEY,
    store_id       INTEGER
                   REFERENCES dim_store(store_id)
                   ON UPDATE CASCADE ON DELETE RESTRICT,
    month_key      TEXT NOT NULL
                   CHECK (month_key GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    expense_type   TEXT NOT NULL
                   CHECK (expense_type IN ('RENT', 'LABOR', 'UTILITIES', 'MARKETING', 'PLATFORM_COMMISSION', 'DEPRECIATION', 'ROYALTY', 'SUPPLY_COST', 'COGS', 'SUPPORT', 'OTHER')),
    expense_scope  TEXT NOT NULL
                   CHECK (expense_scope IN ('DIRECT_STORE', 'FRANCHISE_STORE', 'FRANCHISE_SUPPORT', 'REGION', 'HQ')),
    cost_bearer    TEXT NOT NULL
                   CHECK (cost_bearer IN ('BRAND', 'FRANCHISEE', 'SHARED')),
    amount_cents   INTEGER NOT NULL CHECK (amount_cents >= 0),
    notes          TEXT,
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (
        (expense_scope = 'DIRECT_STORE'
            AND cost_bearer = 'BRAND'
            AND store_id IS NOT NULL)
        OR
        (expense_scope = 'FRANCHISE_STORE'
            AND cost_bearer = 'FRANCHISEE'
            AND store_id IS NOT NULL)
        OR
        (expense_scope = 'FRANCHISE_SUPPORT'
            AND cost_bearer = 'BRAND'
            AND store_id IS NULL)
        OR
        (expense_scope = 'REGION'
            AND cost_bearer IN ('BRAND', 'SHARED')
            AND store_id IS NULL)
        OR
        (expense_scope = 'HQ'
            AND cost_bearer IN ('BRAND', 'SHARED')
            AND store_id IS NULL)
    )
) STRICT;

-- ---------------------------------------------------------------------------
-- 14. fact_budget
-- Grain: one store/month/budget-type/scope/version row.
-- Only budget amount is stored; actuals are derived from orders/expenses.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_budget (
    budget_id           INTEGER PRIMARY KEY,
    store_id            INTEGER
                        REFERENCES dim_store(store_id)
                        ON UPDATE CASCADE ON DELETE RESTRICT,
    month_key           TEXT NOT NULL
                        CHECK (month_key GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    budget_type         TEXT NOT NULL
                        CHECK (budget_type IN ('REVENUE', 'COGS', 'RENT', 'LABOR', 'MARKETING', 'PLATFORM_COMMISSION', 'OTHER')),
    budget_scope        TEXT NOT NULL
                        CHECK (budget_scope IN ('DIRECT_STORE', 'FRANCHISE_STORE', 'FRANCHISE_SUPPORT', 'REGION', 'HQ')),
    budget_amount_cents INTEGER NOT NULL CHECK (budget_amount_cents >= 0),
    version             TEXT NOT NULL DEFAULT 'V1',
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (
        (budget_scope IN ('DIRECT_STORE', 'FRANCHISE_STORE') AND store_id IS NOT NULL)
        OR
        (budget_scope IN ('FRANCHISE_SUPPORT', 'REGION', 'HQ') AND store_id IS NULL)
    )
) STRICT;

-- ---------------------------------------------------------------------------
-- 15. fact_coupon_usage
-- Grain: one issued coupon per row.
-- status=USED means redeemed; this supports issuance/redemption rate.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_coupon_usage (
    usage_id             INTEGER PRIMARY KEY,
    coupon_code          TEXT NOT NULL UNIQUE,
    campaign_id          INTEGER NOT NULL
                         REFERENCES dim_campaign(campaign_id)
                         ON UPDATE CASCADE ON DELETE RESTRICT,
    customer_id          INTEGER NOT NULL
                         REFERENCES dim_customer(customer_id)
                         ON UPDATE CASCADE ON DELETE RESTRICT,
    issued_at            TEXT NOT NULL
                         CHECK (issued_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T*'),
    issued_date_key      TEXT NOT NULL
                         REFERENCES dim_date(date_key)
                         ON UPDATE CASCADE ON DELETE RESTRICT,
    used_at              TEXT
                         CHECK (used_at IS NULL OR used_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T*'),
    used_date_key        TEXT
                         REFERENCES dim_date(date_key)
                         ON UPDATE CASCADE ON DELETE RESTRICT,
    order_id             INTEGER
                         REFERENCES fact_orders(order_id)
                         ON UPDATE CASCADE ON DELETE RESTRICT,
    discount_amount_cents INTEGER NOT NULL DEFAULT 0 CHECK (discount_amount_cents >= 0),
    status               TEXT NOT NULL
                         CHECK (status IN ('ISSUED', 'USED', 'EXPIRED', 'CANCELLED')),
    created_at           TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (
        (status = 'USED'
            AND used_at IS NOT NULL
            AND used_date_key IS NOT NULL
            AND order_id IS NOT NULL)
        OR
        (status <> 'USED'
            AND used_at IS NULL
            AND used_date_key IS NULL
            AND order_id IS NULL)
    ),
    CHECK (status = 'USED' OR discount_amount_cents = 0)
) STRICT;

-- ---------------------------------------------------------------------------
-- Indexes
-- ---------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_dim_branch_region ON dim_branch(region_id);
CREATE INDEX IF NOT EXISTS idx_dim_store_region ON dim_store(region_id);
CREATE INDEX IF NOT EXISTS idx_dim_store_branch ON dim_store(branch_id);
CREATE INDEX IF NOT EXISTS idx_dim_store_ownership ON dim_store(ownership_type, status);
CREATE INDEX IF NOT EXISTS idx_dim_product_category ON dim_product(category, status);
CREATE INDEX IF NOT EXISTS idx_dim_customer_register_date ON dim_customer(register_date);
CREATE INDEX IF NOT EXISTS idx_dim_customer_level ON dim_customer(member_level, status);
CREATE INDEX IF NOT EXISTS idx_dim_customer_store ON dim_customer(register_store_id);
CREATE INDEX IF NOT EXISTS idx_dim_campaign_dates ON dim_campaign(start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_dim_campaign_status ON dim_campaign(status);

CREATE INDEX IF NOT EXISTS idx_orders_store_date ON fact_orders(store_id, order_date_key);
CREATE INDEX IF NOT EXISTS idx_orders_date_store_status ON fact_orders(order_date_key, store_id, status);
CREATE INDEX IF NOT EXISTS idx_orders_customer_date ON fact_orders(customer_id, order_date_key);
CREATE INDEX IF NOT EXISTS idx_orders_channel_date ON fact_orders(channel_id, order_date_key);
CREATE INDEX IF NOT EXISTS idx_orders_campaign ON fact_orders(campaign_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON fact_orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_month ON fact_orders(order_month_key);

CREATE INDEX IF NOT EXISTS idx_order_items_order ON fact_order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_product ON fact_order_items(product_id);

CREATE INDEX IF NOT EXISTS idx_payments_order ON fact_payments(order_id);
CREATE INDEX IF NOT EXISTS idx_payments_date ON fact_payments(payment_date_key);
CREATE INDEX IF NOT EXISTS idx_payments_status ON fact_payments(payment_status);

CREATE INDEX IF NOT EXISTS idx_refunds_order ON fact_refunds(order_id);
CREATE INDEX IF NOT EXISTS idx_refunds_date ON fact_refunds(refund_date_key);
CREATE INDEX IF NOT EXISTS idx_refunds_status ON fact_refunds(refund_status);

CREATE INDEX IF NOT EXISTS idx_expenses_store_month ON fact_store_expenses(store_id, month_key);
CREATE INDEX IF NOT EXISTS idx_expenses_type ON fact_store_expenses(expense_type);
CREATE INDEX IF NOT EXISTS idx_expenses_scope ON fact_store_expenses(expense_scope, cost_bearer);

CREATE INDEX IF NOT EXISTS idx_budget_store_month ON fact_budget(store_id, month_key);
CREATE UNIQUE INDEX IF NOT EXISTS ux_budget_grain
    ON fact_budget(COALESCE(store_id, 0), month_key, budget_type, budget_scope, version);

CREATE INDEX IF NOT EXISTS idx_coupon_campaign ON fact_coupon_usage(campaign_id);
CREATE INDEX IF NOT EXISTS idx_coupon_customer ON fact_coupon_usage(customer_id);
CREATE INDEX IF NOT EXISTS idx_coupon_order ON fact_coupon_usage(order_id);
CREATE INDEX IF NOT EXISTS idx_coupon_status ON fact_coupon_usage(status);
CREATE INDEX IF NOT EXISTS idx_coupon_used_date ON fact_coupon_usage(used_date_key);

-- ---------------------------------------------------------------------------
-- Views: pre-aggregate one-to-many facts before joining to avoid fan-out.
-- ---------------------------------------------------------------------------

DROP VIEW IF EXISTS v_order_item_summary;
CREATE VIEW v_order_item_summary AS
SELECT
    order_id,
    COUNT(*)                         AS item_count,
    COALESCE(SUM(quantity), 0)       AS total_qty,
    COALESCE(SUM(gross_amount_cents), 0)    AS gross_amount_cents,
    COALESCE(SUM(discount_amount_cents), 0) AS discount_amount_cents,
    COALESCE(SUM(net_amount_cents), 0)      AS net_amount_cents,
    COALESCE(SUM(cost_amount_cents), 0)     AS cost_amount_cents,
    COALESCE(SUM(gross_profit_cents), 0)    AS gross_profit_cents,
    COALESCE(SUM(refund_amount_cents), 0)   AS item_refund_amount_cents
FROM fact_order_items
GROUP BY order_id;

DROP VIEW IF EXISTS v_order_payment_summary;
CREATE VIEW v_order_payment_summary AS
SELECT
    order_id,
    COALESCE(SUM(CASE WHEN payment_status = 'SUCCESS' THEN amount_cents ELSE 0 END), 0)
        AS payment_sum_cents,
    COUNT(CASE WHEN payment_status = 'SUCCESS' THEN 1 END)
        AS successful_payment_count,
    COUNT(*) AS payment_attempt_count
FROM fact_payments
GROUP BY order_id;

DROP VIEW IF EXISTS v_order_refund_summary;
CREATE VIEW v_order_refund_summary AS
SELECT
    order_id,
    COALESCE(SUM(CASE WHEN refund_status = 'SUCCESS' THEN refund_amount_cents ELSE 0 END), 0)
        AS refund_sum_cents,
    COUNT(CASE WHEN refund_status = 'SUCCESS' THEN 1 END)
        AS successful_refund_count,
    COUNT(*) AS refund_attempt_count
FROM fact_refunds
GROUP BY order_id;

DROP VIEW IF EXISTS v_order_financials;
CREATE VIEW v_order_financials AS
SELECT
    o.*,
    COALESCE(p.payment_sum_cents, 0) AS payment_sum_cents,
    COALESCE(r.refund_sum_cents, 0)  AS refund_sum_cents,
    o.paid_amount_cents - COALESCE(p.payment_sum_cents, 0) AS paid_diff_cents,
    o.refund_amount_cents - COALESCE(r.refund_sum_cents, 0) AS refund_diff_cents
FROM fact_orders o
LEFT JOIN v_order_payment_summary p ON p.order_id = o.order_id
LEFT JOIN v_order_refund_summary r ON r.order_id = o.order_id;

-- One row per detected issue. P2 structure checks and P3 data-quality tests
-- query this view; an empty result means no detected inconsistency.
DROP VIEW IF EXISTS v_data_quality_issues;
CREATE VIEW v_data_quality_issues AS
SELECT
    'ORDER_ITEM_TOTAL_MISMATCH' AS issue_type,
    o.order_id AS entity_id,
    printf(
        'header gross=%d discount=%d net=%d items=%d; item summary gross=%d discount=%d net=%d',
        o.gross_amount_cents,
        o.discount_amount_cents,
        o.net_amount_cents,
        o.item_count,
        COALESCE(s.gross_amount_cents, 0),
        COALESCE(s.discount_amount_cents, 0),
        COALESCE(s.net_amount_cents, 0)
    ) AS detail
FROM fact_orders o
LEFT JOIN v_order_item_summary s ON s.order_id = o.order_id
WHERE o.gross_amount_cents <> COALESCE(s.gross_amount_cents, 0)
   OR o.discount_amount_cents <> COALESCE(s.discount_amount_cents, 0)
   OR o.net_amount_cents <> COALESCE(s.net_amount_cents, 0)
   OR o.item_count <> COALESCE(s.item_count, 0)
   OR o.total_qty <> COALESCE(s.total_qty, 0)

UNION ALL

SELECT
    'ORDER_ITEM_REFUND_MISMATCH',
    o.order_id,
    printf(
        'header refund=%d; item-level refunds=%d',
        o.refund_amount_cents,
        COALESCE(s.item_refund_amount_cents, 0)
    )
FROM fact_orders o
LEFT JOIN v_order_item_summary s ON s.order_id = o.order_id
WHERE o.refund_amount_cents <> COALESCE(s.item_refund_amount_cents, 0)

UNION ALL

SELECT
    'ORDER_PAYMENT_MISMATCH',
    o.order_id,
    printf(
        'header paid=%d; successful payments=%d',
        o.paid_amount_cents,
        COALESCE(p.payment_sum_cents, 0)
    )
FROM fact_orders o
LEFT JOIN v_order_payment_summary p ON p.order_id = o.order_id
WHERE o.paid_amount_cents <> COALESCE(p.payment_sum_cents, 0)

UNION ALL

SELECT
    'ORDER_REFUND_MISMATCH',
    o.order_id,
    printf(
        'header refund=%d; successful refunds=%d',
        o.refund_amount_cents,
        COALESCE(r.refund_sum_cents, 0)
    )
FROM fact_orders o
LEFT JOIN v_order_refund_summary r ON r.order_id = o.order_id
WHERE o.refund_amount_cents <> COALESCE(r.refund_sum_cents, 0)

UNION ALL

SELECT
    'ORDER_OWNERSHIP_MISMATCH',
    o.order_id,
    printf(
        'order ownership=%s; store ownership=%s',
        o.ownership_type,
        st.ownership_type
    )
FROM fact_orders o
JOIN dim_store st ON st.store_id = o.store_id
WHERE o.ownership_type <> st.ownership_type;

-- ---------------------------------------------------------------------------
-- Triggers
-- ---------------------------------------------------------------------------

DROP TRIGGER IF EXISTS trg_order_items_ai;
CREATE TRIGGER trg_order_items_ai
AFTER INSERT ON fact_order_items
BEGIN
    UPDATE fact_orders
    SET
        gross_amount_cents = (
            SELECT COALESCE(SUM(gross_amount_cents), 0)
            FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        discount_amount_cents = (
            SELECT COALESCE(SUM(discount_amount_cents), 0)
            FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        net_amount_cents = (
            SELECT COALESCE(SUM(net_amount_cents), 0)
            FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        item_count = (
            SELECT COUNT(*) FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        total_qty = (
            SELECT COALESCE(SUM(quantity), 0)
            FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = NEW.order_id;
END;

DROP TRIGGER IF EXISTS trg_order_items_au;
CREATE TRIGGER trg_order_items_au
AFTER UPDATE ON fact_order_items
BEGIN
    UPDATE fact_orders
    SET
        gross_amount_cents = (
            SELECT COALESCE(SUM(gross_amount_cents), 0)
            FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        discount_amount_cents = (
            SELECT COALESCE(SUM(discount_amount_cents), 0)
            FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        net_amount_cents = (
            SELECT COALESCE(SUM(net_amount_cents), 0)
            FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        item_count = (
            SELECT COUNT(*) FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        total_qty = (
            SELECT COALESCE(SUM(quantity), 0)
            FROM fact_order_items WHERE order_id = NEW.order_id
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = NEW.order_id;
END;

DROP TRIGGER IF EXISTS trg_order_items_ad;
CREATE TRIGGER trg_order_items_ad
AFTER DELETE ON fact_order_items
BEGIN
    UPDATE fact_orders
    SET
        gross_amount_cents = (
            SELECT COALESCE(SUM(gross_amount_cents), 0)
            FROM fact_order_items WHERE order_id = OLD.order_id
        ),
        discount_amount_cents = (
            SELECT COALESCE(SUM(discount_amount_cents), 0)
            FROM fact_order_items WHERE order_id = OLD.order_id
        ),
        net_amount_cents = (
            SELECT COALESCE(SUM(net_amount_cents), 0)
            FROM fact_order_items WHERE order_id = OLD.order_id
        ),
        item_count = (
            SELECT COUNT(*) FROM fact_order_items WHERE order_id = OLD.order_id
        ),
        total_qty = (
            SELECT COALESCE(SUM(quantity), 0)
            FROM fact_order_items WHERE order_id = OLD.order_id
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = OLD.order_id;
END;

DROP TRIGGER IF EXISTS trg_payments_ai;
CREATE TRIGGER trg_payments_ai
AFTER INSERT ON fact_payments
BEGIN
    UPDATE fact_orders
    SET
        paid_amount_cents = (
            SELECT COALESCE(SUM(amount_cents), 0)
            FROM fact_payments
            WHERE order_id = NEW.order_id AND payment_status = 'SUCCESS'
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = NEW.order_id;
END;

DROP TRIGGER IF EXISTS trg_payments_au;
CREATE TRIGGER trg_payments_au
AFTER UPDATE ON fact_payments
BEGIN
    UPDATE fact_orders
    SET
        paid_amount_cents = (
            SELECT COALESCE(SUM(amount_cents), 0)
            FROM fact_payments
            WHERE order_id = NEW.order_id AND payment_status = 'SUCCESS'
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = NEW.order_id;
END;

DROP TRIGGER IF EXISTS trg_payments_ad;
CREATE TRIGGER trg_payments_ad
AFTER DELETE ON fact_payments
BEGIN
    UPDATE fact_orders
    SET
        paid_amount_cents = (
            SELECT COALESCE(SUM(amount_cents), 0)
            FROM fact_payments
            WHERE order_id = OLD.order_id AND payment_status = 'SUCCESS'
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = OLD.order_id;
END;

DROP TRIGGER IF EXISTS trg_refunds_ai;
CREATE TRIGGER trg_refunds_ai
AFTER INSERT ON fact_refunds
BEGIN
    UPDATE fact_orders
    SET
        refund_amount_cents = (
            SELECT COALESCE(SUM(refund_amount_cents), 0)
            FROM fact_refunds
            WHERE order_id = NEW.order_id AND refund_status = 'SUCCESS'
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = NEW.order_id;
END;

DROP TRIGGER IF EXISTS trg_refunds_au;
CREATE TRIGGER trg_refunds_au
AFTER UPDATE ON fact_refunds
BEGIN
    UPDATE fact_orders
    SET
        refund_amount_cents = (
            SELECT COALESCE(SUM(refund_amount_cents), 0)
            FROM fact_refunds
            WHERE order_id = NEW.order_id AND refund_status = 'SUCCESS'
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = NEW.order_id;
END;

DROP TRIGGER IF EXISTS trg_refunds_ad;
CREATE TRIGGER trg_refunds_ad
AFTER DELETE ON fact_refunds
BEGIN
    UPDATE fact_orders
    SET
        refund_amount_cents = (
            SELECT COALESCE(SUM(refund_amount_cents), 0)
            FROM fact_refunds
            WHERE order_id = OLD.order_id AND refund_status = 'SUCCESS'
        ),
        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
    WHERE order_id = OLD.order_id;
END;

DROP TRIGGER IF EXISTS trg_orders_store_open_bi;
CREATE TRIGGER trg_orders_store_open_bi
BEFORE INSERT ON fact_orders
BEGIN
    SELECT CASE
        WHEN NEW.order_date_key < (SELECT open_date FROM dim_store WHERE store_id = NEW.store_id)
            THEN RAISE(ABORT, 'order date is before store open date')
        WHEN (SELECT close_date FROM dim_store WHERE store_id = NEW.store_id) IS NOT NULL
             AND NEW.order_date_key > (SELECT close_date FROM dim_store WHERE store_id = NEW.store_id)
            THEN RAISE(ABORT, 'order date is after store close date')
    END;
END;

DROP TRIGGER IF EXISTS trg_orders_store_open_bu;
CREATE TRIGGER trg_orders_store_open_bu
BEFORE UPDATE OF store_id, order_date_key ON fact_orders
BEGIN
    SELECT CASE
        WHEN NEW.order_date_key < (SELECT open_date FROM dim_store WHERE store_id = NEW.store_id)
            THEN RAISE(ABORT, 'order date is before store open date')
        WHEN (SELECT close_date FROM dim_store WHERE store_id = NEW.store_id) IS NOT NULL
             AND NEW.order_date_key > (SELECT close_date FROM dim_store WHERE store_id = NEW.store_id)
            THEN RAISE(ABORT, 'order date is after store close date')
    END;
END;

DROP TRIGGER IF EXISTS trg_orders_ownership_bi;
CREATE TRIGGER trg_orders_ownership_bi
BEFORE INSERT ON fact_orders
BEGIN
    SELECT CASE
        WHEN NEW.ownership_type <> (
            SELECT ownership_type FROM dim_store WHERE store_id = NEW.store_id
        )
        THEN RAISE(ABORT, 'order ownership_type does not match store')
    END;
END;

DROP TRIGGER IF EXISTS trg_orders_ownership_bu;
CREATE TRIGGER trg_orders_ownership_bu
BEFORE UPDATE OF store_id, ownership_type ON fact_orders
BEGIN
    SELECT CASE
        WHEN NEW.ownership_type <> (
            SELECT ownership_type FROM dim_store WHERE store_id = NEW.store_id
        )
        THEN RAISE(ABORT, 'order ownership_type does not match store')
    END;
END;

DROP TRIGGER IF EXISTS trg_order_items_order_id_immutable;
CREATE TRIGGER trg_order_items_order_id_immutable
BEFORE UPDATE OF order_id ON fact_order_items
BEGIN
    SELECT RAISE(ABORT, 'order_item.order_id cannot be changed');
END;

DROP TRIGGER IF EXISTS trg_payments_order_id_immutable;
CREATE TRIGGER trg_payments_order_id_immutable
BEFORE UPDATE OF order_id ON fact_payments
BEGIN
    SELECT RAISE(ABORT, 'payment.order_id cannot be changed');
END;

DROP TRIGGER IF EXISTS trg_refunds_order_id_immutable;
CREATE TRIGGER trg_refunds_order_id_immutable
BEFORE UPDATE OF order_id ON fact_refunds
BEGIN
    SELECT RAISE(ABORT, 'refund.order_id cannot be changed');
END;

-- ---------------------------------------------------------------------------
-- Schema version and metadata
-- ---------------------------------------------------------------------------

INSERT OR IGNORE INTO schema_version (version, applied_at, description)
VALUES (
    1,
    strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
    'P1 foundation: schema_version and app_meta'
);

INSERT OR IGNORE INTO schema_version (version, applied_at, description)
VALUES (
    2,
    strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
    'P2 V1 business schema: 15 tables, indexes, views, triggers'
);

INSERT OR IGNORE INTO app_meta (key, value, updated_at) VALUES
    ('data_status', 'NOT_GENERATED', strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ('currency', 'CNY', strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ('timezone', 'Asia/Shanghai', strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));

INSERT INTO app_meta (key, value, updated_at) VALUES
    ('phase', 'P2', strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ('schema_phase', 'P2_BUSINESS_V1', strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ('simulation_period_start', '2026-01-01', strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ('simulation_period_end', '2026-12-31', strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
ON CONFLICT(key) DO UPDATE SET
    value = excluded.value,
    updated_at = excluded.updated_at;
