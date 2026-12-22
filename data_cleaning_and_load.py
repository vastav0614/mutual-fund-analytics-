"""
Day 2: Data Cleaning + SQLite Star-Schema Database Loader
Project: Capstone Project I - Mutual Fund Analytics (Bluestock)

What this script does:
1. Cleans all 10 raw CSV datasets and saves them into data/processed/.
   - nav_history: parse dates, remove duplicates, forward-fill missing NAVs for
     weekends/holidays per scheme, sort by amfi_code + date, validate NAV > 0.
   - investor_transactions: standardize transaction_type (SIP/Lumpsum/Redemption),
     validate amount_inr > 0, fix date formats, validate kyc_status enum.
   - scheme_performance: validate numeric return/risk metrics, check expense_ratio
     range (0.1% - 2.5%), flag anomalies.
   - Standardizes dates, whitespace, and numeric types across the remaining 7 CSVs.
2. Creates SQLite database bluestock_mf.db using sql/schema.sql (with PKs & FKs).
3. Loads all cleaned datasets + generated dim_date using SQLAlchemy + df.to_sql().
4. Verifies SQLite row counts match the cleaned source CSVs.
"""

from pathlib import Path
import sqlite3
import pandas as pd
from sqlalchemy import create_engine, text

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
SQL_DIR = BASE_DIR / "sql"
SCHEMA_PATH = SQL_DIR / "schema.sql"
DB_PATH = BASE_DIR / "bluestock_mf.db"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def find_raw_csv(keyword: str) -> Path:
    """Locate a raw CSV matching a keyword (handles timestamp prefixes)."""
    matches = sorted(RAW_DIR.glob(f"*{keyword}*.csv"))
    if not matches:
        raise FileNotFoundError(f"Could not find '*{keyword}*.csv' in {RAW_DIR}")
    return matches[0]


def trim_object_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Strip leading/trailing whitespace from all text columns."""
    df = df.copy()
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()
        df.loc[df[col].isin(["nan", "None", ""]), col] = pd.NA
    return df


def clean_fund_master() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("01_fund_master")))
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("Int64")
    df["launch_date"] = pd.to_datetime(df["launch_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    num_cols = ["expense_ratio_pct", "exit_load_pct", "min_sip_amount", "min_lumpsum_amount"]
    for col in num_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.drop_duplicates(subset=["amfi_code"]).sort_values("amfi_code").reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "01_fund_master_clean.csv", index=False)
    print(f"[01_fund_master] Cleaned -> {len(df):,} rows")
    return df


def clean_nav_history() -> pd.DataFrame:
    df = pd.read_csv(find_raw_csv("02_nav_history"))
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("Int64")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")

    raw_rows = len(df)
    df = df.dropna(subset=["amfi_code", "date"])
    df = df.drop_duplicates(subset=["amfi_code", "date"], keep="last")
    dup_removed = raw_rows - len(df)

    # Validate NAV > 0 (replace non-positive values with NaN so they get flagged/dropped)
    invalid_nav_count = int((df["nav"] <= 0).sum())
    df.loc[df["nav"] <= 0, "nav"] = pd.NA

    df = df.sort_values(["amfi_code", "date"]).reset_index(drop=True)

    # Forward-fill missing NAVs for weekends/holidays per scheme
    filled_parts: list[pd.DataFrame] = []
    for code, grp in df.groupby("amfi_code"):
        grp = grp.set_index("date").sort_index()
        full_idx = pd.date_range(grp.index.min(), grp.index.max(), freq="D")
        grp = grp.reindex(full_idx)
        grp.index.name = "date"
        grp["amfi_code"] = int(code)
        grp["is_ffill"] = grp["nav"].isna().astype(int)
        grp["nav"] = grp["nav"].ffill()
        filled_parts.append(grp.reset_index())

    clean_df = pd.concat(filled_parts, ignore_index=True)
    clean_df = clean_df.dropna(subset=["nav"])
    clean_df = clean_df[clean_df["nav"] > 0].copy()
    clean_df["date"] = clean_df["date"].dt.strftime("%Y-%m-%d")
    clean_df["nav"] = clean_df["nav"].round(4)
    clean_df = clean_df[["amfi_code", "date", "nav", "is_ffill"]]
    clean_df = clean_df.sort_values(["amfi_code", "date"]).reset_index(drop=True)

    clean_df.to_csv(PROCESSED_DIR / "02_nav_history_clean.csv", index=False)
    ffill_rows = int(clean_df["is_ffill"].sum())
    print(
        f"[02_nav_history] Raw: {raw_rows:,} | Duplicates removed: {dup_removed} | "
        f"Invalid NAV<=0: {invalid_nav_count} | Holiday/weekend ffill added: {ffill_rows:,} | "
        f"Clean rows: {len(clean_df):,}"
    )
    return clean_df


def clean_aum_by_fund_house() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("03_aum_by_fund_house")))
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["aum_lakh_crore", "aum_crore"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["num_schemes"] = pd.to_numeric(df["num_schemes"], errors="coerce").astype("Int64")
    df = df.drop_duplicates(subset=["date", "fund_house"]).sort_values(["date", "fund_house"]).reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "03_aum_by_fund_house_clean.csv", index=False)
    print(f"[03_aum_by_fund_house] Cleaned -> {len(df):,} rows")
    return df


def clean_monthly_sip_inflows() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("04_monthly_sip_inflows")))
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m", errors="coerce").dt.strftime("%Y-%m")
    for col in ["sip_inflow_crore", "active_sip_accounts_crore", "new_sip_accounts_lakh", "sip_aum_lakh_crore", "yoy_growth_pct"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.drop_duplicates(subset=["month"]).sort_values("month").reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "04_monthly_sip_inflows_clean.csv", index=False)
    print(f"[04_monthly_sip_inflows] Cleaned -> {len(df):,} rows (null yoy_growth_pct: {int(df['yoy_growth_pct'].isna().sum())})")
    return df


def clean_category_inflows() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("05_category_inflows")))
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m", errors="coerce").dt.strftime("%Y-%m")
    df["net_inflow_crore"] = pd.to_numeric(df["net_inflow_crore"], errors="coerce")
    df = df.drop_duplicates(subset=["month", "category"]).sort_values(["month", "category"]).reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "05_category_inflows_clean.csv", index=False)
    print(f"[05_category_inflows] Cleaned -> {len(df):,} rows")
    return df


def clean_industry_folio_count() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("06_industry_folio_count")))
    df["month"] = pd.to_datetime(df["month"], format="%Y-%m", errors="coerce").dt.strftime("%Y-%m")
    for col in ["total_folios_crore", "equity_folios_crore", "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.drop_duplicates(subset=["month"]).sort_values("month").reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "06_industry_folio_count_clean.csv", index=False)
    print(f"[06_industry_folio_count] Cleaned -> {len(df):,} rows")
    return df


def clean_scheme_performance() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("07_scheme_performance")))
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("Int64")

    numeric_cols = [
        "return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct",
        "alpha", "beta", "sharpe_ratio", "sortino_ratio", "std_dev_ann_pct",
        "max_drawdown_pct", "aum_crore", "expense_ratio_pct",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["morningstar_rating"] = pd.to_numeric(df["morningstar_rating"], errors="coerce").astype("Int64")

    # Validate expense_ratio range: 0.1% - 2.5%
    df["expense_ratio_valid"] = df["expense_ratio_pct"].between(0.1, 2.5, inclusive="both").astype(int)

    # Flag anomalies for analyst review
    def build_flag(row: pd.Series) -> str:
        flags = []
        if row["expense_ratio_valid"] == 0:
            flags.append("expense_ratio_out_of_range")
        if pd.notna(row["sharpe_ratio"]) and row["sharpe_ratio"] > 3.0:
            flags.append("high_sharpe_low_vol_debt")
        if pd.notna(row["return_1yr_pct"]) and (row["return_1yr_pct"] < -50 or row["return_1yr_pct"] > 100):
            flags.append("extreme_1yr_return")
        if pd.notna(row["max_drawdown_pct"]) and row["max_drawdown_pct"] > 0:
            flags.append("positive_drawdown")
        return "; ".join(flags) if flags else "OK"

    df["anomaly_flag"] = df.apply(build_flag, axis=1)
    df = df.drop_duplicates(subset=["amfi_code"]).sort_values("amfi_code").reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "07_scheme_performance_clean.csv", index=False)

    out_of_range = int((df["expense_ratio_valid"] == 0).sum())
    flagged = int((df["anomaly_flag"] != "OK").sum())
    print(
        f"[07_scheme_performance] Cleaned -> {len(df):,} rows | "
        f"Expense ratio out of [0.1%, 2.5%]: {out_of_range} | Anomaly-flagged rows: {flagged}"
    )
    return df


def clean_investor_transactions() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("08_investor_transactions")))
    raw_rows = len(df)

    df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("Int64")
    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce")
    df["annual_income_lakh"] = pd.to_numeric(df["annual_income_lakh"], errors="coerce")

    # Standardize transaction_type enum
    tx_map = {
        "sip": "SIP",
        "systematic investment plan": "SIP",
        "lumpsum": "Lumpsum",
        "lump sum": "Lumpsum",
        "redemption": "Redemption",
        "redeem": "Redemption",
    }
    df["transaction_type"] = df["transaction_type"].str.lower().map(tx_map).fillna(df["transaction_type"])

    # Standardize kyc_status enum
    kyc_map = {
        "verified": "Verified",
        "pending": "Pending",
    }
    df["kyc_status"] = df["kyc_status"].str.lower().map(kyc_map).fillna(df["kyc_status"])

    # Validate enums and amount > 0
    valid_tx = df["transaction_type"].isin(["SIP", "Lumpsum", "Redemption"])
    valid_kyc = df["kyc_status"].isin(["Verified", "Pending"])
    valid_amt = df["amount_inr"] > 0
    df = df[valid_tx & valid_kyc & valid_amt & df["transaction_date"].notna() & df["amfi_code"].notna()].copy()

    df = df.sort_values(["transaction_date", "investor_id"]).reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "08_investor_transactions_clean.csv", index=False)
    print(
        f"[08_investor_transactions] Raw: {raw_rows:,} | Clean: {len(df):,} | "
        f"Dropped invalid: {raw_rows - len(df)} | "
        f"Types: {df['transaction_type'].value_counts().to_dict()} | "
        f"KYC: {df['kyc_status'].value_counts().to_dict()}"
    )
    return df


def clean_portfolio_holdings() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("09_portfolio_holdings")))
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("Int64")
    df["portfolio_date"] = pd.to_datetime(df["portfolio_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for col in ["weight_pct", "market_value_cr", "current_price_inr"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.drop_duplicates().sort_values(["amfi_code", "weight_pct"], ascending=[True, False]).reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "09_portfolio_holdings_clean.csv", index=False)
    print(f"[09_portfolio_holdings] Cleaned -> {len(df):,} rows")
    return df


def clean_benchmark_indices() -> pd.DataFrame:
    df = trim_object_columns(pd.read_csv(find_raw_csv("10_benchmark_indices")))
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["close_value"] = pd.to_numeric(df["close_value"], errors="coerce")
    df = df.drop_duplicates(subset=["date", "index_name"]).sort_values(["index_name", "date"]).reset_index(drop=True)
    df.to_csv(PROCESSED_DIR / "10_benchmark_indices_clean.csv", index=False)
    print(f"[10_benchmark_indices] Cleaned -> {len(df):,} rows")
    return df


def build_dim_date(date_series_list: list[pd.Series]) -> pd.DataFrame:
    """Build a continuous calendar dimension table covering all dataset dates."""
    all_dates = pd.concat([pd.to_datetime(s, errors="coerce") for s in date_series_list]).dropna()
    date_range = pd.date_range(all_dates.min(), all_dates.max(), freq="D")
    dim_date = pd.DataFrame({"dt": date_range})
    dim_date["date"] = dim_date["dt"].dt.strftime("%Y-%m-%d")
    dim_date["year"] = dim_date["dt"].dt.year
    dim_date["quarter"] = dim_date["dt"].dt.quarter
    dim_date["month"] = dim_date["dt"].dt.month
    dim_date["month_name"] = dim_date["dt"].dt.strftime("%B")
    dim_date["year_month"] = dim_date["dt"].dt.strftime("%Y-%m")
    dim_date["day"] = dim_date["dt"].dt.day
    dim_date["day_of_week"] = dim_date["dt"].dt.strftime("%A")
    dim_date["is_weekend"] = (dim_date["dt"].dt.dayofweek >= 5).astype(int)
    dim_date = dim_date.drop(columns=["dt"])
    print(f"[dim_date] Generated -> {len(dim_date):,} days ({dim_date['date'].min()} to {dim_date['date'].max()})")
    return dim_date


def create_and_load_sqlite(tables: dict[str, pd.DataFrame]) -> None:
    """Execute schema.sql to build PK/FK constraints, load via SQLAlchemy, and verify counts."""
    print("\n" + "=" * 70)
    print("BUILDING & LOADING SQLITE DATABASE: bluestock_mf.db")
    print("=" * 70)

    if DB_PATH.exists():
        DB_PATH.unlink()

    # Step 1: Execute schema.sql (defines PRIMARY KEY & FOREIGN KEY constraints)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()

    # Step 2: Load tables using SQLAlchemy create_engine + df.to_sql()
    engine = create_engine(f"sqlite:///{DB_PATH}")
    load_order = [
        "dim_fund",
        "dim_date",
        "fact_nav",
        "fact_transactions",
        "fact_performance",
        "fact_aum",
        "fact_monthly_sip",
        "fact_category_inflows",
        "fact_industry_folios",
        "fact_portfolio_holdings",
        "fact_benchmark_indices",
    ]

    with engine.begin() as sa_conn:
        sa_conn.execute(text("PRAGMA foreign_keys = ON;"))
        for table_name in load_order:
            df = tables[table_name]
            df.to_sql(table_name, con=sa_conn, if_exists="append", index=False)

    # Step 3: Verify row counts match source DataFrames
    print("\nRow Count Verification (CSV / DataFrame vs SQLite):")
    all_matched = True
    with engine.connect() as sa_conn:
        for table_name in load_order:
            expected = len(tables[table_name])
            actual = sa_conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
            status = "MATCH" if expected == actual else "MISMATCH"
            if expected != actual:
                all_matched = False
            print(f"  {table_name:<25} | Expected: {expected:>7,} | SQLite: {actual:>7,} | {status}")

    if all_matched:
        print(f"\nPASS: All {len(load_order)} tables loaded into {DB_PATH.name} with 100% matching row counts!")
    else:
        print("\nWARNING: Row count mismatch detected!")


def main() -> None:
    print("=" * 70)
    print("DAY 2: CLEANING ALL 10 DATASETS")
    print("=" * 70)

    dim_fund = clean_fund_master()
    fact_nav = clean_nav_history()
    fact_aum = clean_aum_by_fund_house()
    fact_monthly_sip = clean_monthly_sip_inflows()
    fact_category_inflows = clean_category_inflows()
    fact_industry_folios = clean_industry_folio_count()
    fact_performance = clean_scheme_performance()
    fact_transactions = clean_investor_transactions()
    fact_portfolio_holdings = clean_portfolio_holdings()
    fact_benchmark_indices = clean_benchmark_indices()

    dim_date = build_dim_date([
        fact_nav["date"],
        fact_transactions["transaction_date"],
        fact_aum["date"],
        fact_portfolio_holdings["portfolio_date"],
        fact_benchmark_indices["date"],
    ])

    tables = {
        "dim_fund": dim_fund,
        "dim_date": dim_date,
        "fact_nav": fact_nav,
        "fact_transactions": fact_transactions,
        "fact_performance": fact_performance,
        "fact_aum": fact_aum,
        "fact_monthly_sip": fact_monthly_sip,
        "fact_category_inflows": fact_category_inflows,
        "fact_industry_folios": fact_industry_folios,
        "fact_portfolio_holdings": fact_portfolio_holdings,
        "fact_benchmark_indices": fact_benchmark_indices,
    }
    create_and_load_sqlite(tables)
    print("\nDay 2 cleaning + SQLite load complete!")


if __name__ == "__main__":
    main()
