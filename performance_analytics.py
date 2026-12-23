"""
Day 3: Fund Performance Analytics
Project: Capstone Project I - Mutual Fund Analytics (Bluestock)

Computes all Day 3 metrics on real trading days (is_ffill == 0) across all 40 schemes:
1. Daily returns & distribution checks
2. CAGR for 1yr, 3yr, and full period (~4.4 yrs available; 5yr vendor benchmark shown alongside)
3. Sharpe Ratio (Rf = 6.5% RBI repo rate proxy, annualized with sqrt(252))
4. Sortino Ratio (downside std on negative return days only)
5. Alpha & Beta via OLS regression (scipy.stats.linregress) vs NIFTY100
6. Maximum Drawdown + worst peak-to-trough date range
7. Composite Fund Scorecard (0-100) using exact task weights
8. Tracking Error + Top 5 Funds vs NIFTY 50 & NIFTY 100 (3-year normalized chart)

Outputs saved inside reports/:
- reports/fund_scorecard.csv
- reports/alpha_beta.csv
- reports/benchmark_comparison.png
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

# ---------------------------------------------------------------------
# 0. Setup paths & constants
# ---------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
PROC_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

TRADING_DAYS_PER_YEAR = 252
RISK_FREE_ANNUAL = 0.065  # 6.5% RBI repo rate proxy
RISK_FREE_DAILY = RISK_FREE_ANNUAL / TRADING_DAYS_PER_YEAR

# ---------------------------------------------------------------------
# 1. Load cleaned datasets (filter is_ffill == 0 for trading days only!)
# ---------------------------------------------------------------------
fund_master = pd.read_csv(PROC_DIR / "01_fund_master_clean.csv")
nav_clean = pd.read_csv(PROC_DIR / "02_nav_history_clean.csv", parse_dates=["date"])
scheme_perf = pd.read_csv(PROC_DIR / "07_scheme_performance_clean.csv")
benchmarks = pd.read_csv(PROC_DIR / "10_benchmark_indices_clean.csv", parse_dates=["date"])

# IMPORTANT: Exclude weekend/holiday forward-filled rows so daily returns
# reflect real trading days (no artificial 0% days shrinking volatility!).
nav_trading = (
    nav_clean[nav_clean["is_ffill"] == 0]
    .sort_values(["amfi_code", "date"])
    .reset_index(drop=True)
)

print(f"Loaded {nav_trading['amfi_code'].nunique()} schemes | "
      f"{len(nav_trading):,} trading-day rows | "
      f"{nav_trading['date'].min().strftime('%Y-%m-%d')} to {nav_trading['date'].max().strftime('%Y-%m-%d')}")

# ---------------------------------------------------------------------
# 2. Daily Returns & Distribution Validation
# ---------------------------------------------------------------------
nav_trading["daily_return"] = nav_trading.groupby("amfi_code")["nav"].pct_change()
returns_df = nav_trading.dropna(subset=["daily_return"]).copy()

ret_summary = returns_df["daily_return"].describe(percentiles=[0.01, 0.05, 0.5, 0.95, 0.99])
print("\n=== Daily Return Distribution (All 40 Schemes) ===")
print(ret_summary.to_string())

# Prepare Nifty 50 and Nifty 100 daily returns
nifty100 = (
    benchmarks[benchmarks["index_name"] == "NIFTY100"]
    .sort_values("date")
    .assign(nifty100_ret=lambda d: d["close_value"].pct_change())
)
nifty50 = (
    benchmarks[benchmarks["index_name"] == "NIFTY50"]
    .sort_values("date")
    .assign(nifty50_ret=lambda d: d["close_value"].pct_change())
)

# ---------------------------------------------------------------------
# 3. Helper functions for CAGR, Max Drawdown, Alpha/Beta, Sharpe, Sortino
# ---------------------------------------------------------------------
def compute_cagr_for_years(series_df: pd.DataFrame, years: float) -> float:
    """Compute CAGR over the trailing `years` using nearest trading date <= target."""
    end_date = series_df["date"].max()
    end_nav = series_df.loc[series_df["date"] == end_date, "nav"].iloc[-1]
    target_start = end_date - pd.DateOffset(days=int(round(years * 365.25)))
    eligible = series_df[series_df["date"] <= target_start]
    if eligible.empty:
        return np.nan
    start_row = eligible.iloc[-1]
    actual_years = (end_date - start_row["date"]).days / 365.25
    if actual_years <= 0 or start_row["nav"] <= 0:
        return np.nan
    return (end_nav / start_row["nav"]) ** (1.0 / actual_years) - 1.0


def compute_max_drawdown(series_df: pd.DataFrame) -> tuple[float, str, str, str]:
    """Return (max_dd, peak_date, trough_date, recovery_date)."""
    s = series_df.sort_values("date").copy()
    s["running_max"] = s["nav"].cummax()
    s["drawdown"] = s["nav"] / s["running_max"] - 1.0

    trough_idx = s["drawdown"].idxmin()
    max_dd = float(s.loc[trough_idx, "drawdown"])
    trough_date = s.loc[trough_idx, "date"]

    pre_trough = s.loc[:trough_idx]
    peak_idx = pre_trough["nav"].idxmax()
    peak_nav = float(s.loc[peak_idx, "nav"])
    peak_date = s.loc[peak_idx, "date"]

    post_trough = s.loc[trough_idx:]
    recovered = post_trough[post_trough["nav"] >= peak_nav]
    recovery_str = recovered.iloc[0]["date"].strftime("%Y-%m-%d") if not recovered.empty else "Not recovered"

    return max_dd, peak_date.strftime("%Y-%m-%d"), trough_date.strftime("%Y-%m-%d"), recovery_str


# ---------------------------------------------------------------------
# 4. Compute all metrics for all 40 schemes
# ---------------------------------------------------------------------
records = []
alpha_beta_rows = []

for code, grp in nav_trading.groupby("amfi_code"):
    grp = grp.sort_values("date").reset_index(drop=True)
    ret = grp["daily_return"].dropna()

    # Exact CAGRs from NAV history
    cagr_1yr = compute_cagr_for_years(grp, 1)
    cagr_3yr = compute_cagr_for_years(grp, 3)

    # Full-history annualized return (~4.4 yrs; note dataset starts 2022-01-03)
    total_years = (grp["date"].max() - grp["date"].min()).days / 365.25
    cagr_full = (grp["nav"].iloc[-1] / grp["nav"].iloc[0]) ** (1.0 / total_years) - 1.0
    cagr_5yr_exact = compute_cagr_for_years(grp, 5)  # NaN because <5 yrs of NAV history

    # Annualized volatility
    daily_std = ret.std(ddof=1)
    ann_vol = daily_std * np.sqrt(TRADING_DAYS_PER_YEAR)

    # Sharpe Ratio: (Rp - Rf) / Std(Rp) * sqrt(252)
    sharpe = ((ret.mean() - RISK_FREE_DAILY) / daily_std) * np.sqrt(TRADING_DAYS_PER_YEAR) if daily_std > 0 else np.nan

    # Sortino Ratio: denominator uses negative return days ONLY
    neg_returns = ret[ret < 0]
    downside_std = neg_returns.std(ddof=1) if len(neg_returns) > 1 else np.nan
    sortino = (
        ((ret.mean() - RISK_FREE_DAILY) / downside_std) * np.sqrt(TRADING_DAYS_PER_YEAR)
        if pd.notna(downside_std) and downside_std > 0
        else np.nan
    )

    # Alpha & Beta via OLS regression vs NIFTY 100
    merged = (
        grp[["date", "daily_return"]]
        .merge(nifty100[["date", "nifty100_ret"]], on="date", how="inner")
        .merge(nifty50[["date", "nifty50_ret"]], on="date", how="inner")
        .dropna()
    )
    reg = stats.linregress(merged["nifty100_ret"], merged["daily_return"])
    beta = reg.slope
    alpha_annual = reg.intercept * TRADING_DAYS_PER_YEAR
    r_squared = reg.rvalue ** 2

    # Tracking error vs NIFTY 100 and NIFTY 50
    te_nifty100 = (merged["daily_return"] - merged["nifty100_ret"]).std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR)
    te_nifty50 = (merged["daily_return"] - merged["nifty50_ret"]).std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR)

    # Maximum Drawdown + worst date range
    max_dd, peak_dt, trough_dt, recov_dt = compute_max_drawdown(grp)

    alpha_beta_rows.append({
        "amfi_code": int(code),
        "alpha_annual_pct": round(alpha_annual * 100, 4),
        "beta": round(beta, 4),
        "r_squared": round(r_squared, 4),
        "p_value": round(reg.pvalue, 6),
        "tracking_error_nifty100_pct": round(te_nifty100 * 100, 4),
        "tracking_error_nifty50_pct": round(te_nifty50 * 100, 4),
        "observations": len(merged),
    })

    records.append({
        "amfi_code": int(code),
        "cagr_1yr_pct": round(cagr_1yr * 100, 2) if pd.notna(cagr_1yr) else np.nan,
        "cagr_3yr_pct": round(cagr_3yr * 100, 2) if pd.notna(cagr_3yr) else np.nan,
        "cagr_5yr_from_nav_pct": round(cagr_5yr_exact * 100, 2) if pd.notna(cagr_5yr_exact) else np.nan,
        "cagr_full_4_4yr_pct": round(cagr_full * 100, 2),
        "ann_volatility_pct": round(ann_vol * 100, 2),
        "sharpe_ratio": round(sharpe, 4) if pd.notna(sharpe) else np.nan,
        "sortino_ratio": round(sortino, 4) if pd.notna(sortino) else np.nan,
        "alpha_annual_pct": round(alpha_annual * 100, 2),
        "beta": round(beta, 4),
        "max_drawdown_pct": round(max_dd * 100, 2),
        "dd_peak_date": peak_dt,
        "dd_trough_date": trough_dt,
        "dd_recovery_date": recov_dt,
        "tracking_error_nifty100_pct": round(te_nifty100 * 100, 2),
        "tracking_error_nifty50_pct": round(te_nifty50 * 100, 2),
    })

metrics_df = pd.DataFrame(records)
alpha_beta_df = (
    pd.DataFrame(alpha_beta_rows)
    .merge(fund_master[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan"]], on="amfi_code")
    .sort_values("alpha_annual_pct", ascending=False)
    .reset_index(drop=True)
)

# ---------------------------------------------------------------------
# 5. Composite Fund Scorecard (0-100)
#    30% 3yr return + 25% Sharpe + 20% Alpha + 15% Expense (inv) + 10% Max DD (inv)
# ---------------------------------------------------------------------
scorecard = (
    fund_master[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan", "expense_ratio_pct", "risk_category"]]
    .merge(metrics_df, on="amfi_code")
    .merge(scheme_perf[["amfi_code", "return_5yr_pct"]].rename(columns={"return_5yr_pct": "vendor_5yr_return_pct"}), on="amfi_code")
)

# Percentile ranks scaled 0-100 (higher = better)
scorecard["rank_3yr_return"] = scorecard["cagr_3yr_pct"].rank(pct=True) * 100
scorecard["rank_sharpe"] = scorecard["sharpe_ratio"].rank(pct=True, na_option="bottom") * 100
scorecard["rank_alpha"] = scorecard["alpha_annual_pct"].rank(pct=True) * 100
scorecard["rank_expense_inv"] = scorecard["expense_ratio_pct"].rank(pct=True, ascending=False) * 100
# Note: max_drawdown_pct is negative (e.g. -5% is BETTER than -30%), so ascending=True puts smallest drop highest!
scorecard["rank_max_dd_inv"] = scorecard["max_drawdown_pct"].rank(pct=True, ascending=True) * 100

scorecard["scorecard_0_100"] = (
    0.30 * scorecard["rank_3yr_return"]
    + 0.25 * scorecard["rank_sharpe"]
    + 0.20 * scorecard["rank_alpha"]
    + 0.15 * scorecard["rank_expense_inv"]
    + 0.10 * scorecard["rank_max_dd_inv"]
).round(2)

scorecard["sharpe_rank"] = scorecard["sharpe_ratio"].rank(ascending=False, method="min", na_option="bottom").astype(int)
scorecard["overall_rank"] = scorecard["scorecard_0_100"].rank(ascending=False, method="min").astype(int)
scorecard = scorecard.sort_values("scorecard_0_100", ascending=False).reset_index(drop=True)

# Save CSV deliverables
scorecard_path = REPORTS_DIR / "fund_scorecard.csv"
alpha_beta_path = REPORTS_DIR / "alpha_beta.csv"
scorecard.to_csv(scorecard_path, index=False)
alpha_beta_df.to_csv(alpha_beta_path, index=False)

print(f"\nSaved: {scorecard_path}")
print(f"Saved: {alpha_beta_path}")
print("\n=== TOP 10 FUNDS BY COMPOSITE SCORECARD (0-100) ===")
cols_show = ["overall_rank", "amfi_code", "scheme_name", "cagr_3yr_pct", "sharpe_ratio", "alpha_annual_pct", "expense_ratio_pct", "max_drawdown_pct", "scorecard_0_100"]
print(scorecard[cols_show].head(10).to_string(index=False))

# ---------------------------------------------------------------------
# 6. Benchmark Comparison Chart: Top 5 Funds vs NIFTY 50 & NIFTY 100 (3 Years)
# ---------------------------------------------------------------------
end_date = nav_trading["date"].max()
start_3yr = end_date - pd.DateOffset(days=int(round(3 * 365.25)))

top5 = scorecard.head(5)
top5_codes = top5["amfi_code"].tolist()

plt.style.use("seaborn-v0_8-whitegrid")
fig, ax = plt.subplots(figsize=(13, 7))

# Plot top 5 mutual funds normalized to 100
palette = ["#1f77b4", "#2ca02c", "#9467bd", "#ff7f0e", "#17becf"]
for color, (_, row) in zip(palette, top5.iterrows()):
    f_df = nav_trading[(nav_trading["amfi_code"] == row["amfi_code"]) & (nav_trading["date"] >= start_3yr)].sort_values("date")
    norm = (f_df["nav"] / f_df["nav"].iloc[0]) * 100.0
    label = f"{row['scheme_name'][:34]} (Score {row['scorecard_0_100']:.1f} | TE {row['tracking_error_nifty100_pct']:.1f}%)"
    ax.plot(f_df["date"], norm, label=label, linewidth=1.9, color=color)

# Plot NIFTY 50 and NIFTY 100 normalized to 100
n50_3y = nifty50[nifty50["date"] >= start_3yr].sort_values("date")
n100_3y = nifty100[nifty100["date"] >= start_3yr].sort_values("date")
ax.plot(n50_3y["date"], (n50_3y["close_value"] / n50_3y["close_value"].iloc[0]) * 100.0,
        label="NIFTY 50 (Benchmark)", linewidth=2.3, linestyle="--", color="#222222")
ax.plot(n100_3y["date"], (n100_3y["close_value"] / n100_3y["close_value"].iloc[0]) * 100.0,
        label="NIFTY 100 (Benchmark)", linewidth=2.3, linestyle=":", color="#d62728")

ax.set_title(
    f"Top 5 Mutual Funds vs NIFTY 50 & NIFTY 100 (3-Year Growth of Rs 100)\n"
    f"{start_3yr.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')} | TE = Tracking Error vs NIFTY 100",
    fontsize=13, fontweight="bold", pad=14
)
ax.set_xlabel("Date", fontsize=11)
ax.set_ylabel("Normalized Value (Base = 100)", fontsize=11)
ax.legend(loc="upper left", fontsize=8.5, frameon=True, facecolor="white", framealpha=0.92)
plt.tight_layout()

chart_path = REPORTS_DIR / "benchmark_comparison.png"
fig.savefig(chart_path, dpi=150)
plt.close(fig)
print(f"Saved chart: {chart_path}")
print("\nDay 3 Fund Performance Analytics complete!")
