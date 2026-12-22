"""
Day 1: Data Ingestion & Initial Exploration
Project: Capstone Project I - Mutual Fund Analytics (Bluestock)

What this script does:
1. Loads all 10 provided CSV datasets from data/raw/ using pandas.
2. Prints .shape, .dtypes, .head(), missing values, and duplicate counts for each file.
3. Explores fund_master (unique fund houses, categories, sub-categories, risk grades, AMFI codes).
4. Validates AMFI scheme codes: confirms every code in fund_master exists in nav_history.
5. Saves a concise data quality summary to reports/data_quality_summary.md.
"""

from pathlib import Path
import pandas as pd

# Project folders (relative to this script's location so it works anywhere)
BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
REPORTS_DIR = BASE_DIR / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def find_csv(keyword: str) -> Path:
    """Find a CSV file inside data/raw/ matching a keyword (works with timestamp prefixes)."""
    matches = sorted(RAW_DIR.glob(f"*{keyword}*.csv"))
    if not matches:
        raise FileNotFoundError(f"Could not find a CSV matching '*{keyword}*.csv' in {RAW_DIR}")
    return matches[0]


def load_all_datasets() -> dict[str, pd.DataFrame]:
    """Load the 10 provided Bluestock CSV datasets into a dictionary."""
    dataset_keys = [
        "01_fund_master",
        "02_nav_history",
        "03_aum_by_fund_house",
        "04_monthly_sip_inflows",
        "05_category_inflows",
        "06_industry_folio_count",
        "07_scheme_performance",
        "08_investor_transactions",
        "09_portfolio_holdings",
        "10_benchmark_indices",
    ]

    datasets: dict[str, pd.DataFrame] = {}

    print("=" * 70)
    print("STEP 1: LOADING ALL 10 PROVIDED CSV DATASETS")
    print("=" * 70)

    for key in dataset_keys:
        file_path = find_csv(key)
        df = pd.read_csv(file_path)
        datasets[key] = df

        print(f"\n--- {key} ({file_path.name}) ---")
        print(f"Shape: {df.shape[0]:,} rows x {df.shape[1]} columns")
        print("\nData Types:")
        print(df.dtypes.to_string())
        print("\nFirst 5 Rows:")
        print(df.head().to_string(index=False))

        missing = df.isnull().sum()
        missing = missing[missing > 0]
        dup_count = int(df.duplicated().sum())
        print(f"\nMissing values: {missing.to_dict() if not missing.empty else 'None'}")
        print(f"Exact duplicate rows: {dup_count}")

    return datasets


def explore_fund_master(fund_master: pd.DataFrame, scheme_perf: pd.DataFrame) -> None:
    """Print unique fund houses, categories, sub-categories, risk grades, and AMFI info."""
    print("\n" + "=" * 70)
    print("STEP 2: EXPLORING FUND MASTER")
    print("=" * 70)

    fund_houses = sorted(fund_master["fund_house"].dropna().unique())
    categories = sorted(fund_master["category"].dropna().unique())
    sub_categories = sorted(fund_master["sub_category"].dropna().unique())
    plans = sorted(fund_master["plan"].dropna().unique())
    risk_categories = sorted(fund_master["risk_category"].dropna().unique())
    sebi_codes = sorted(fund_master["sebi_category_code"].dropna().unique())
    risk_grades = sorted(scheme_perf["risk_grade"].dropna().unique())

    print(f"\nUnique Fund Houses ({len(fund_houses)}):")
    for fh in fund_houses:
        print(f"  - {fh}")

    print(f"\nCategories ({len(categories)}): {categories}")
    print(f"Sub-categories ({len(sub_categories)}): {sub_categories}")
    print(f"Plans ({len(plans)}): {plans}")
    print(f"Risk Categories (fund_master): {risk_categories}")
    print(f"Risk Grades (scheme_performance): {risk_grades}")
    print(f"SEBI Category Codes ({len(sebi_codes)}): {sebi_codes}")

    print("\nUnderstanding AMFI Scheme Codes:")
    print(
        "  Each mutual fund scheme plan (e.g., Regular vs Direct, Growth vs IDCW) has a\n"
        "  unique 5-to-6 digit numeric AMFI code. For example:"
    )
    sample = fund_master[["amfi_code", "scheme_name", "plan", "sub_category"]].head(4)
    print(sample.to_string(index=False))


def validate_amfi_codes(
    fund_master: pd.DataFrame,
    nav_history: pd.DataFrame,
    scheme_perf: pd.DataFrame,
    investor_tx: pd.DataFrame,
    portfolio_holdings: pd.DataFrame,
) -> dict:
    """Confirm every AMFI code in fund_master exists in nav_history (and check other tables)."""
    print("\n" + "=" * 70)
    print("STEP 3: VALIDATING AMFI CODES")
    print("=" * 70)

    fm_codes = set(fund_master["amfi_code"].astype(str).unique())
    nav_codes = set(nav_history["amfi_code"].astype(str).unique())
    sp_codes = set(scheme_perf["amfi_code"].astype(str).unique())
    tx_codes = set(investor_tx["amfi_code"].astype(str).unique())
    ph_codes = set(portfolio_holdings["amfi_code"].astype(str).unique())

    missing_in_nav = sorted(fm_codes - nav_codes)
    extra_in_nav = sorted(nav_codes - fm_codes)
    missing_in_ph = sorted(fm_codes - ph_codes)

    print(f"Unique AMFI codes in fund_master       : {len(fm_codes)}")
    print(f"Unique AMFI codes in nav_history       : {len(nav_codes)}")
    print(f"Missing in nav_history                 : {len(missing_in_nav)} {missing_in_nav}")
    print(f"Extra in nav_history (not in master)   : {len(extra_in_nav)} {extra_in_nav}")
    print(f"Missing in scheme_performance          : {len(fm_codes - sp_codes)}")
    print(f"Missing in investor_transactions       : {len(fm_codes - tx_codes)}")
    print(f"Missing in portfolio_holdings          : {len(missing_in_ph)} (expected for Debt schemes)")

    if not missing_in_nav and not extra_in_nav:
        print("\nPASS: Every AMFI code in fund_master exists in nav_history (100% match).")
    else:
        print("\nWARNING: Mismatch found between fund_master and nav_history!")

    return {
        "fm_count": len(fm_codes),
        "nav_count": len(nav_codes),
        "missing_in_nav": missing_in_nav,
        "extra_in_nav": extra_in_nav,
        "missing_in_ph": missing_in_ph,
    }


def write_quality_summary(datasets: dict[str, pd.DataFrame], validation: dict) -> Path:
    """Generate a markdown data quality summary inside reports/."""
    lines = [
        "# Day 1 Data Quality Summary",
        "",
        "## 1. Dataset Overview",
        "",
        "| Dataset | Rows | Columns | Missing Values | Duplicate Rows |",
        "|---|---:|---:|---|---:|",
    ]

    for key, df in datasets.items():
        missing = df.isnull().sum()
        missing = missing[missing > 0]
        missing_text = (
            ", ".join(f"`{col}` ({cnt})" for col, cnt in missing.items())
            if not missing.empty
            else "None"
        )
        dups = int(df.duplicated().sum())
        lines.append(f"| `{key}` | {len(df):,} | {df.shape[1]} | {missing_text} | {dups} |")

    fm = datasets["01_fund_master"]
    nav = datasets["02_nav_history"]
    sp = datasets["07_scheme_performance"]

    fund_houses = sorted(fm["fund_house"].dropna().unique())
    sub_categories = sorted(fm["sub_category"].dropna().unique())
    risk_grades = sorted(sp["risk_grade"].dropna().unique())

    lines.extend([
        "",
        "## 2. AMFI Code Validation",
        "",
        f"- Unique AMFI codes in `fund_master`: **{validation['fm_count']}**",
        f"- Unique AMFI codes in `nav_history`: **{validation['nav_count']}**",
        f"- Codes in `fund_master` missing from `nav_history`: **{len(validation['missing_in_nav'])}**",
        f"- Extra codes in `nav_history` not in `fund_master`: **{len(validation['extra_in_nav'])}**",
        f"- Validation status: **{'PASS (100% match)' if not validation['missing_in_nav'] and not validation['extra_in_nav'] else 'CHECK MISMATCHES'}**",
        "",
        "## 3. Fund Master Snapshot",
        "",
        f"- **Fund houses ({len(fund_houses)}):** {', '.join(fund_houses)}",
        f"- **Categories:** {', '.join(sorted(fm['category'].dropna().unique()))}",
        f"- **Sub-categories ({len(sub_categories)}):** {', '.join(sub_categories)}",
        f"- **Plans:** {', '.join(sorted(fm['plan'].dropna().unique()))}",
        f"- **Risk grades:** {', '.join(risk_grades)}",
        "",
        "## 4. Key Anomalies & Notes",
        "",
        "- **Date columns loaded as text (`object`):** Convert `date`, `transaction_date`, `launch_date`, `portfolio_date`, and `month` to `datetime` during cleaning (Day 2).",
        "- **Missing YoY growth (`04_monthly_sip_inflows`):** First 12 months (`2022-01` to `2022-12`) have blank `yoy_growth_pct` — expected because prior-year 2021 data is not present.",
        "- **Sub-category naming consistency (`01_fund_master`):** Both `Index` and `Index/ETF` appear — worth verifying whether they should stay separate.",
        f"- **Portfolio holdings coverage (`09_portfolio_holdings`):** {len(validation['missing_in_ph'])} schemes from `fund_master` are not present (debt/non-equity schemes typically have no stock holdings).",
        f"- **NAV sanity check (`02_nav_history`):** Non-positive NAV count = **{(nav['nav'] <= 0).sum()}**, date range = `{nav['date'].min()}` to `{nav['date'].max()}`.",
        "",
    ])

    report_path = REPORTS_DIR / "data_quality_summary.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved data quality summary to: {report_path}")
    return report_path


def main() -> None:
    datasets = load_all_datasets()
    explore_fund_master(datasets["01_fund_master"], datasets["07_scheme_performance"])
    validation = validate_amfi_codes(
        datasets["01_fund_master"],
        datasets["02_nav_history"],
        datasets["07_scheme_performance"],
        datasets["08_investor_transactions"],
        datasets["09_portfolio_holdings"],
    )
    write_quality_summary(datasets, validation)
    print("\nDay 1 data ingestion complete!")


if __name__ == "__main__":
    main()
