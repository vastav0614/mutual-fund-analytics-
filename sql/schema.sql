-- =====================================================================
-- Bluestock Capstone Project I - Mutual Fund Analytics
-- Day 2: SQLite Star Schema (bluestock_mf.db)
-- =====================================================================

PRAGMA foreign_keys = ON;

-- Drop fact tables first (respecting foreign key dependencies)
DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_aum;
DROP TABLE IF EXISTS fact_portfolio_holdings;
DROP TABLE IF EXISTS fact_benchmark_indices;
DROP TABLE IF EXISTS fact_category_inflows;
DROP TABLE IF EXISTS fact_monthly_sip;
DROP TABLE IF EXISTS fact_industry_folios;
DROP TABLE IF EXISTS dim_fund;
DROP TABLE IF EXISTS dim_date;

-- ---------------------------------------------------------------------
-- DIMENSION TABLES
-- ---------------------------------------------------------------------

CREATE TABLE dim_fund (
    amfi_code           INTEGER PRIMARY KEY,
    fund_house          TEXT NOT NULL,
    scheme_name         TEXT NOT NULL,
    category            TEXT NOT NULL,
    sub_category        TEXT NOT NULL,
    plan                TEXT NOT NULL CHECK (plan IN ('Direct', 'Regular')),
    launch_date         TEXT,
    benchmark           TEXT,
    expense_ratio_pct   REAL,
    exit_load_pct       REAL,
    min_sip_amount      REAL,
    min_lumpsum_amount  REAL,
    fund_manager        TEXT,
    risk_category       TEXT,
    sebi_category_code  TEXT
);

CREATE TABLE dim_date (
    date                TEXT PRIMARY KEY,  -- ISO format: YYYY-MM-DD
    year                INTEGER NOT NULL,
    quarter             INTEGER NOT NULL,
    month               INTEGER NOT NULL,
    month_name          TEXT NOT NULL,
    year_month          TEXT NOT NULL,     -- YYYY-MM
    day                 INTEGER NOT NULL,
    day_of_week         TEXT NOT NULL,
    is_weekend          INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

-- ---------------------------------------------------------------------
-- CORE STAR-SCHEMA FACT TABLES
-- ---------------------------------------------------------------------

CREATE TABLE fact_nav (
    amfi_code           INTEGER NOT NULL,
    date                TEXT NOT NULL,
    nav                 REAL NOT NULL CHECK (nav > 0),
    is_ffill            INTEGER NOT NULL DEFAULT 0 CHECK (is_ffill IN (0, 1)),
    PRIMARY KEY (amfi_code, date),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

CREATE TABLE fact_transactions (
    transaction_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    investor_id         TEXT NOT NULL,
    transaction_date    TEXT NOT NULL,
    amfi_code           INTEGER NOT NULL,
    transaction_type    TEXT NOT NULL CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption')),
    amount_inr          REAL NOT NULL CHECK (amount_inr > 0),
    state               TEXT,
    city                TEXT,
    city_tier           TEXT,
    age_group           TEXT,
    gender              TEXT,
    annual_income_lakh  REAL,
    payment_mode        TEXT,
    kyc_status          TEXT NOT NULL CHECK (kyc_status IN ('Verified', 'Pending')),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (transaction_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_performance (
    amfi_code           INTEGER PRIMARY KEY,
    scheme_name         TEXT NOT NULL,
    fund_house          TEXT NOT NULL,
    category            TEXT NOT NULL,
    plan                TEXT NOT NULL CHECK (plan IN ('Direct', 'Regular')),
    return_1yr_pct      REAL,
    return_3yr_pct      REAL,
    return_5yr_pct      REAL,
    benchmark_3yr_pct   REAL,
    alpha               REAL,
    beta                REAL,
    sharpe_ratio        REAL,
    sortino_ratio       REAL,
    std_dev_ann_pct     REAL,
    max_drawdown_pct    REAL,
    aum_crore           REAL,
    expense_ratio_pct   REAL,
    morningstar_rating  INTEGER,
    risk_grade          TEXT,
    expense_ratio_valid INTEGER NOT NULL DEFAULT 1 CHECK (expense_ratio_valid IN (0, 1)),
    anomaly_flag        TEXT,
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code)
);

CREATE TABLE fact_aum (
    date                TEXT NOT NULL,
    fund_house          TEXT NOT NULL,
    aum_lakh_crore      REAL,
    aum_crore           REAL,
    num_schemes         INTEGER,
    PRIMARY KEY (date, fund_house),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

-- ---------------------------------------------------------------------
-- SUPPORTING FACT TABLES (REMAINING 5 CLEANED CSVs)
-- ---------------------------------------------------------------------

CREATE TABLE fact_monthly_sip (
    month                       TEXT PRIMARY KEY,  -- YYYY-MM
    sip_inflow_crore            REAL,
    active_sip_accounts_crore   REAL,
    new_sip_accounts_lakh       REAL,
    sip_aum_lakh_crore          REAL,
    yoy_growth_pct              REAL
);

CREATE TABLE fact_category_inflows (
    month               TEXT NOT NULL,
    category            TEXT NOT NULL,
    net_inflow_crore    REAL,
    PRIMARY KEY (month, category)
);

CREATE TABLE fact_industry_folios (
    month                   TEXT PRIMARY KEY,
    total_folios_crore      REAL,
    equity_folios_crore     REAL,
    debt_folios_crore       REAL,
    hybrid_folios_crore     REAL,
    others_folios_crore     REAL
);

CREATE TABLE fact_portfolio_holdings (
    holding_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    amfi_code           INTEGER NOT NULL,
    stock_symbol        TEXT NOT NULL,
    stock_name          TEXT,
    sector              TEXT,
    weight_pct          REAL,
    market_value_cr     REAL,
    current_price_inr   REAL,
    portfolio_date      TEXT NOT NULL,
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (portfolio_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_benchmark_indices (
    date                TEXT NOT NULL,
    index_name          TEXT NOT NULL,
    close_value         REAL,
    PRIMARY KEY (date, index_name),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

-- Helpful indexes for faster analytical queries
CREATE INDEX idx_fact_nav_date ON fact_nav(date);
CREATE INDEX idx_fact_tx_date ON fact_transactions(transaction_date);
CREATE INDEX idx_fact_tx_state ON fact_transactions(state);
CREATE INDEX idx_fact_tx_amfi ON fact_transactions(amfi_code);
CREATE INDEX idx_holdings_amfi ON fact_portfolio_holdings(amfi_code);
