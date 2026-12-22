# Day 1 Data Quality Summary

## 1. Dataset Overview

| Dataset | Rows | Columns | Missing Values | Duplicate Rows |
|---|---:|---:|---|---:|
| `01_fund_master` | 40 | 15 | None | 0 |
| `02_nav_history` | 46,000 | 3 | None | 0 |
| `03_aum_by_fund_house` | 90 | 5 | None | 0 |
| `04_monthly_sip_inflows` | 48 | 6 | `yoy_growth_pct` (12) | 0 |
| `05_category_inflows` | 144 | 3 | None | 0 |
| `06_industry_folio_count` | 21 | 6 | None | 0 |
| `07_scheme_performance` | 40 | 19 | None | 0 |
| `08_investor_transactions` | 32,778 | 13 | None | 0 |
| `09_portfolio_holdings` | 322 | 8 | None | 0 |
| `10_benchmark_indices` | 8,050 | 3 | None | 0 |

## 2. AMFI Code Validation

- Unique AMFI codes in `fund_master`: **40**
- Unique AMFI codes in `nav_history`: **40**
- Codes in `fund_master` missing from `nav_history`: **0**
- Extra codes in `nav_history` not in `fund_master`: **0**
- Validation status: **PASS (100% match)**

## 3. Fund Master Snapshot

- **Fund houses (10):** Aditya Birla Sun Life MF, Axis Mutual Fund, DSP Mutual Fund, HDFC Mutual Fund, ICICI Prudential MF, Kotak Mahindra MF, Mirae Asset MF, Nippon India MF, SBI Mutual Fund, UTI Mutual Fund
- **Categories:** Debt, Equity
- **Sub-categories (12):** ELSS, Flexi Cap, Gilt, Index, Index/ETF, Large & Mid Cap, Large Cap, Liquid, Mid Cap, Short Duration, Small Cap, Value
- **Plans:** Direct, Regular
- **Risk grades:** High, Low, Moderate, Moderately High, Very High

## 4. Key Anomalies & Notes

- **Date columns loaded as text (`object`):** Convert `date`, `transaction_date`, `launch_date`, `portfolio_date`, and `month` to `datetime` during cleaning (Day 2).
- **Missing YoY growth (`04_monthly_sip_inflows`):** First 12 months (`2022-01` to `2022-12`) have blank `yoy_growth_pct` — expected because prior-year 2021 data is not present.
- **Sub-category naming consistency (`01_fund_master`):** Both `Index` and `Index/ETF` appear — worth verifying whether they should stay separate.
- **Portfolio holdings coverage (`09_portfolio_holdings`):** 6 schemes from `fund_master` are not present (debt/non-equity schemes typically have no stock holdings).
- **NAV sanity check (`02_nav_history`):** Non-positive NAV count = **0**, date range = `2022-01-03` to `2026-05-29`.
