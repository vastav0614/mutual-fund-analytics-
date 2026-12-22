# Data Dictionary — Mutual Fund Analytics (Bluestock Capstone Project I)

This document defines all tables, columns, data types, keys, business meanings, and source CSV files loaded into **`bluestock_mf.db`** (SQLite star schema).

---

## 1. `dim_fund`
**Source:** `01_fund_master.csv` → `data/processed/01_fund_master_clean.csv`  
**Description:** Master catalog of all 40 mutual fund schemes across 10 Indian Asset Management Companies (AMCs).

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | PRIMARY KEY | Unique numeric AMFI scheme identifier |
| `fund_house` | TEXT | NOT NULL | Name of the Asset Management Company (AMC) |
| `scheme_name` | TEXT | NOT NULL | Official scheme name including plan and option |
| `category` | TEXT | NOT NULL | Broad asset class (`Equity` or `Debt`) |
| `sub_category` | TEXT | NOT NULL | Detailed SEBI-style sub-category (e.g., Large Cap, Small Cap, Liquid, Gilt) |
| `plan` | TEXT | CHECK (`Direct`, `Regular`) | Distribution plan (Direct has lower expense ratio) |
| `launch_date` | TEXT | ISO `YYYY-MM-DD` | Date the scheme was launched |
| `benchmark` | TEXT | — | Benchmark index used to evaluate performance |
| `expense_ratio_pct` | REAL | — | Annual fund management fee as % of AUM |
| `exit_load_pct` | REAL | — | Penalty % charged for early redemption |
| `min_sip_amount` | REAL | INR | Minimum monthly SIP investment amount |
| `min_lumpsum_amount` | REAL | INR | Minimum one-time lumpsum investment amount |
| `fund_manager` | TEXT | — | Primary portfolio manager name |
| `risk_category` | TEXT | — | Fund risk level (Low, Moderate, Moderately High, High, Very High) |
| `sebi_category_code` | TEXT | — | Internal/SEBI category code (e.g., `EC01`, `DC01`) |

---

## 2. `dim_date`
**Source:** Generated dynamically by `data_cleaning_and_load.py`  
**Description:** Calendar dimension supporting time-series joins across all fact tables.

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `date` | TEXT | PRIMARY KEY (`YYYY-MM-DD`) | Calendar date |
| `year` | INTEGER | NOT NULL | 4-digit calendar year |
| `quarter` | INTEGER | NOT NULL | Calendar quarter (1–4) |
| `month` | INTEGER | NOT NULL | Month number (1–12) |
| `month_name` | TEXT | NOT NULL | Full English month name |
| `year_month` | TEXT | NOT NULL (`YYYY-MM`) | Year-month label for monthly aggregations |
| `day` | INTEGER | NOT NULL | Day of month (1–31) |
| `day_of_week` | TEXT | NOT NULL | Weekday name (Monday–Sunday) |
| `is_weekend` | INTEGER | CHECK (`0`, `1`) | `1` for Saturday/Sunday, `0` for weekdays |

---

## 3. `fact_nav`
**Source:** `02_nav_history.csv` → `data/processed/02_nav_history_clean.csv`  
**Description:** Daily Net Asset Value (NAV) history per scheme, forward-filled across weekends and market holidays.

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | PK (part 1), FK → `dim_fund` | Scheme identifier |
| `date` | TEXT | PK (part 2), FK → `dim_date` | Valuation date (`YYYY-MM-DD`) |
| `nav` | REAL | NOT NULL, CHECK (`nav > 0`) | Net Asset Value per unit in INR |
| `is_ffill` | INTEGER | CHECK (`0`, `1`) | `1` if forward-filled for a weekend/holiday, `0` if originally published |

---

## 4. `fact_transactions`
**Source:** `08_investor_transactions.csv` → `data/processed/08_investor_transactions_clean.csv`  
**Description:** Individual investor transactions across India (SIP, Lumpsum, and Redemption).

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `transaction_id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Surrogate key for each transaction row |
| `investor_id` | TEXT | NOT NULL | Anonymized investor ID (e.g., `INV003054`) |
| `transaction_date` | TEXT | FK → `dim_date` | Date of transaction (`YYYY-MM-DD`) |
| `amfi_code` | INTEGER | FK → `dim_fund` | Mutual fund scheme transacted |
| `transaction_type` | TEXT | CHECK (`SIP`, `Lumpsum`, `Redemption`) | Standardized transaction category |
| `amount_inr` | REAL | CHECK (`amount_inr > 0`) | Transaction amount in Indian Rupees |
| `state` | TEXT | — | Investor's Indian state |
| `city` | TEXT | — | Investor's city |
| `city_tier` | TEXT | — | AMFI classification (`T30` top 30 cities vs `B30` beyond top 30) |
| `age_group` | TEXT | — | Investor age bracket (e.g., `18-25`, `36-45`, `56+`) |
| `gender` | TEXT | — | Investor gender |
| `annual_income_lakh` | REAL | — | Self-reported annual income in INR Lakhs |
| `payment_mode` | TEXT | — | Payment channel (e.g., UPI, Mandate, Cheque) |
| `kyc_status` | TEXT | CHECK (`Verified`, `Pending`) | Know Your Customer verification status |

---

## 5. `fact_performance`
**Source:** `07_scheme_performance.csv` → `data/processed/07_scheme_performance_clean.csv`  
**Description:** Trailing return, risk-adjusted ratios, ratings, and data-quality flags for all 40 schemes.

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `amfi_code` | INTEGER | PRIMARY KEY, FK → `dim_fund` | Scheme identifier |
| `scheme_name` | TEXT | NOT NULL | Official scheme name |
| `fund_house` | TEXT | NOT NULL | AMC name |
| `category` | TEXT | NOT NULL | Fund sub-category |
| `plan` | TEXT | CHECK (`Direct`, `Regular`) | Distribution plan |
| `return_1yr_pct` | REAL | — | 1-year annualized return (%) |
| `return_3yr_pct` | REAL | — | 3-year CAGR return (%) |
| `return_5yr_pct` | REAL | — | 5-year CAGR return (%) |
| `benchmark_3yr_pct` | REAL | — | Benchmark 3-year CAGR return (%) |
| `alpha` | REAL | — | Excess return over benchmark after adjusting for beta |
| `beta` | REAL | — | Sensitivity/volatility relative to benchmark |
| `sharpe_ratio` | REAL | — | Risk-adjusted return per unit of total volatility |
| `sortino_ratio` | REAL | — | Risk-adjusted return per unit of downside volatility |
| `std_dev_ann_pct` | REAL | — | Annualized standard deviation (%) |
| `max_drawdown_pct` | REAL | — | Largest peak-to-trough decline (%) |
| `aum_crore` | REAL | — | Assets Under Management in INR Crore |
| `expense_ratio_pct` | REAL | — | Annual expense ratio (%) |
| `morningstar_rating` | INTEGER | — | Star rating (1–5) |
| `risk_grade` | TEXT | — | Qualitative risk classification |
| `expense_ratio_valid` | INTEGER | CHECK (`0`, `1`) | `1` if `expense_ratio_pct` is within `0.1%–2.5%` |
| `anomaly_flag` | TEXT | — | Quality flag (`OK`, `high_sharpe_low_vol_debt`, etc.) |

---

## 6. `fact_aum`
**Source:** `03_aum_by_fund_house.csv` → `data/processed/03_aum_by_fund_house_clean.csv`  
**Description:** Periodic Assets Under Management snapshots by fund house (AMC).

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `date` | TEXT | PK (part 1), FK → `dim_date` | Snapshot date (`YYYY-MM-DD`) |
| `fund_house` | TEXT | PK (part 2) | AMC name |
| `aum_lakh_crore` | REAL | — | Total AMC AUM in INR Lakh Crore |
| `aum_crore` | REAL | — | Total AMC AUM in INR Crore |
| `num_schemes` | INTEGER | — | Number of active schemes managed by the AMC |

---

## 7. `fact_monthly_sip`
**Source:** `04_monthly_sip_inflows.csv` → `data/processed/04_monthly_sip_inflows_clean.csv`  
**Description:** Industry-level monthly SIP contribution and account growth trends.

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `month` | TEXT | PRIMARY KEY (`YYYY-MM`) | Reporting month |
| `sip_inflow_crore` | REAL | — | Monthly SIP inflows in INR Crore |
| `active_sip_accounts_crore` | REAL | — | Active SIP accounts in Crores |
| `new_sip_accounts_lakh` | REAL | — | New SIP accounts opened during the month (Lakhs) |
| `sip_aum_lakh_crore` | REAL | — | Total SIP-linked AUM in INR Lakh Crore |
| `yoy_growth_pct` | REAL | NULL for 2022 | Year-over-year SIP inflow growth (%) |

---

## 8. `fact_category_inflows`
**Source:** `05_category_inflows.csv` → `data/processed/05_category_inflows_clean.csv`  
**Description:** Monthly net inflows by mutual fund category.

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `month` | TEXT | PK (part 1) | Reporting month (`YYYY-MM`) |
| `category` | TEXT | PK (part 2) | Fund category (e.g., Large Cap, Mid Cap, Small Cap, Hybrid) |
| `net_inflow_crore` | REAL | — | Net inflow (inflows minus redemptions) in INR Crore |

---

## 9. `fact_industry_folios`
**Source:** `06_industry_folio_count.csv` → `data/processed/06_industry_folio_count_clean.csv`  
**Description:** Total industry mutual fund folios segmented by broad asset class.

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `month` | TEXT | PRIMARY KEY (`YYYY-MM`) | Reporting month |
| `total_folios_crore` | REAL | — | Total folios in Crores |
| `equity_folios_crore` | REAL | — | Equity scheme folios in Crores |
| `debt_folios_crore` | REAL | — | Debt scheme folios in Crores |
| `hybrid_folios_crore` | REAL | — | Hybrid scheme folios in Crores |
| `others_folios_crore` | REAL | — | Other/solution/passive folios in Crores |

---

## 10. `fact_portfolio_holdings`
**Source:** `09_portfolio_holdings.csv` → `data/processed/09_portfolio_holdings_clean.csv`  
**Description:** Stock-level portfolio holdings for the 34 equity schemes (debt schemes have no equity stock rows).

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `holding_id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Surrogate key |
| `amfi_code` | INTEGER | FK → `dim_fund` | Holding mutual fund scheme |
| `stock_symbol` | TEXT | NOT NULL | Stock ticker symbol (e.g., `HDFCBANK`) |
| `stock_name` | TEXT | — | Company name |
| `sector` | TEXT | — | Industry sector (e.g., Banking, Utilities) |
| `weight_pct` | REAL | — | Portfolio weight (%) |
| `market_value_cr` | REAL | — | Holding value in INR Crore |
| `current_price_inr` | REAL | — | Share price in INR at snapshot date |
| `portfolio_date` | TEXT | FK → `dim_date` | Portfolio disclosure date (`YYYY-MM-DD`) |

---

## 11. `fact_benchmark_indices`
**Source:** `10_benchmark_indices.csv` → `data/processed/10_benchmark_indices_clean.csv`  
**Description:** Historical daily closing levels for 7 market benchmark indices.

| Column | SQLite Type | Key / Constraint | Business Definition |
|---|---|---|---|
| `date` | TEXT | PK (part 1), FK → `dim_date` | Trading date (`YYYY-MM-DD`) |
| `index_name` | TEXT | PK (part 2) | Index identifier (e.g., `NIFTY50`, `NIFTY500`, `CRISIL_LIQUID`) |
| `close_value` | REAL | — | Closing index level |
