-- =====================================================================
-- Bluestock Capstone Project I - Mutual Fund Analytics
-- Day 2: 10 Analytical SQL Queries (SQLite)
-- =====================================================================

-- ---------------------------------------------------------------------
-- QUERY 1: Top 5 Funds by AUM
-- ---------------------------------------------------------------------
SELECT
    p.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.sub_category,
    f.plan,
    ROUND(p.aum_crore, 2) AS aum_crore
FROM fact_performance AS p
JOIN dim_fund AS f
    ON p.amfi_code = f.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- ---------------------------------------------------------------------
-- QUERY 2: Average NAV per Month (across all schemes, most recent first)
-- ---------------------------------------------------------------------
SELECT
    d.year_month,
    COUNT(DISTINCT n.amfi_code) AS schemes_tracked,
    ROUND(AVG(n.nav), 4) AS avg_nav,
    ROUND(MIN(n.nav), 4) AS min_nav,
    ROUND(MAX(n.nav), 4) AS max_nav
FROM fact_nav AS n
JOIN dim_date AS d
    ON n.date = d.date
GROUP BY d.year_month
ORDER BY d.year_month DESC;

-- ---------------------------------------------------------------------
-- QUERY 3: SIP YoY Growth (excluding initial baseline months with NULL)
-- ---------------------------------------------------------------------
SELECT
    month,
    ROUND(sip_inflow_crore, 2) AS sip_inflow_crore,
    ROUND(active_sip_accounts_crore, 2) AS active_sip_accounts_crore,
    ROUND(yoy_growth_pct, 2) AS yoy_growth_pct
FROM fact_monthly_sip
WHERE yoy_growth_pct IS NOT NULL
ORDER BY month;

-- ---------------------------------------------------------------------
-- QUERY 4: Investor Transactions by State (count & total value)
-- ---------------------------------------------------------------------
SELECT
    state,
    COUNT(*) AS total_transactions,
    ROUND(SUM(amount_inr) / 10000000.0, 2) AS total_amount_crore,
    ROUND(AVG(amount_inr), 2) AS avg_ticket_inr
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_crore DESC;

-- ---------------------------------------------------------------------
-- QUERY 5: Funds with Expense Ratio < 1%
-- ---------------------------------------------------------------------
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.sub_category,
    f.plan,
    f.expense_ratio_pct,
    p.return_3yr_pct
FROM dim_fund AS f
JOIN fact_performance AS p
    ON f.amfi_code = p.amfi_code
WHERE f.expense_ratio_pct < 1.0
ORDER BY f.expense_ratio_pct ASC;

-- ---------------------------------------------------------------------
-- QUERY 6: Direct vs Regular Plan Comparison
-- ---------------------------------------------------------------------
SELECT
    f.plan,
    COUNT(*) AS scheme_count,
    ROUND(AVG(f.expense_ratio_pct), 2) AS avg_expense_ratio_pct,
    ROUND(AVG(p.return_1yr_pct), 2) AS avg_1yr_return_pct,
    ROUND(AVG(p.return_3yr_pct), 2) AS avg_3yr_return_pct,
    ROUND(AVG(p.return_5yr_pct), 2) AS avg_5yr_return_pct
FROM dim_fund AS f
JOIN fact_performance AS p
    ON f.amfi_code = p.amfi_code
GROUP BY f.plan
ORDER BY avg_expense_ratio_pct ASC;

-- ---------------------------------------------------------------------
-- QUERY 7: Top 5 Fund Houses (AMCs) by Latest Total AUM
-- ---------------------------------------------------------------------
SELECT
    fund_house,
    date AS snapshot_date,
    ROUND(aum_lakh_crore, 2) AS aum_lakh_crore,
    ROUND(aum_crore, 2) AS aum_crore,
    num_schemes
FROM fact_aum
WHERE date = (SELECT MAX(date) FROM fact_aum)
ORDER BY aum_crore DESC
LIMIT 5;

-- ---------------------------------------------------------------------
-- QUERY 8: Transaction Breakdown by Type & KYC Status
-- ---------------------------------------------------------------------
SELECT
    transaction_type,
    kyc_status,
    COUNT(*) AS tx_count,
    ROUND(SUM(amount_inr) / 10000000.0, 2) AS total_amount_crore,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM fact_transactions), 2) AS pct_of_all_tx
FROM fact_transactions
GROUP BY transaction_type, kyc_status
ORDER BY transaction_type, kyc_status;

-- ---------------------------------------------------------------------
-- QUERY 9: Top 10 Sectors by Total Portfolio Market Value
-- ---------------------------------------------------------------------
SELECT
    sector,
    COUNT(DISTINCT amfi_code) AS schemes_holding,
    COUNT(DISTINCT stock_symbol) AS unique_stocks,
    ROUND(AVG(weight_pct), 2) AS avg_weight_pct,
    ROUND(SUM(market_value_cr), 2) AS total_market_value_cr
FROM fact_portfolio_holdings
GROUP BY sector
ORDER BY total_market_value_cr DESC
LIMIT 10;

-- ---------------------------------------------------------------------
-- QUERY 10: Best Risk-Adjusted Fund in Each Sub-Category (Highest Sharpe)
-- ---------------------------------------------------------------------
WITH ranked_funds AS (
    SELECT
        f.sub_category,
        f.scheme_name,
        f.plan,
        p.return_3yr_pct,
        p.alpha,
        p.sharpe_ratio,
        p.risk_grade,
        ROW_NUMBER() OVER (
            PARTITION BY f.sub_category
            ORDER BY p.sharpe_ratio DESC
        ) AS rn
    FROM dim_fund AS f
    JOIN fact_performance AS p
        ON f.amfi_code = p.amfi_code
)
SELECT
    sub_category,
    scheme_name,
    plan,
    return_3yr_pct,
    alpha,
    sharpe_ratio,
    risk_grade
FROM ranked_funds
WHERE rn = 1
ORDER BY sharpe_ratio DESC;
