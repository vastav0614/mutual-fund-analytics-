"""
Day 1: Live NAV Fetcher from mfapi.in
Project: Capstone Project I - Mutual Fund Analytics (Bluestock)

What this script does:
1. Calls the public mfapi.in API for 6 mutual fund schemes:
   - HDFC Top 100 Direct  (125497)
   - SBI Bluechip         (119551)
   - ICICI Bluechip       (120503)
   - Nippon Large Cap     (118632)
   - Axis Bluechip        (119092)
   - Kotak Bluechip       (120841)
2. Parses the JSON response (metadata + historical NAV list).
3. Saves each scheme as a raw CSV inside data/raw/ and also saves one combined CSV.
"""

from pathlib import Path
import requests
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

API_BASE_URL = "https://api.mfapi.in/mf"

# Target AMFI scheme codes from the Day 1 task
SCHEMES = {
    "125497": "hdfc_top_100_direct",
    "119551": "sbi_bluechip",
    "120503": "icici_bluechip",
    "118632": "nippon_large_cap",
    "119092": "axis_bluechip",
    "120841": "kotak_bluechip",
}


def fetch_scheme_nav(amfi_code: str, short_name: str) -> pd.DataFrame | None:
    """Fetch JSON NAV history for one AMFI scheme code and save it as a raw CSV."""
    url = f"{API_BASE_URL}/{amfi_code}"
    print(f"Fetching {short_name} ({amfi_code}) -> {url}")

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        print(f"  ERROR fetching {amfi_code}: {exc}")
        return None

    meta = payload.get("meta", {})
    nav_rows = payload.get("data", [])

    if not nav_rows:
        print(f"  WARNING: No NAV records returned for {amfi_code}.")
        return None

    df = pd.DataFrame(nav_rows)
    df["amfi_code"] = int(amfi_code)
    df["scheme_name"] = meta.get("scheme_name", short_name)
    df["fund_house"] = meta.get("fund_house", "")
    df["scheme_category"] = meta.get("scheme_category", "")

    # Convert date (dd-mm-yyyy from mfapi.in) and nav (string -> float)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df = df.sort_values("date").reset_index(drop=True)

    # Save raw CSV for this scheme
    out_file = RAW_DIR / f"live_nav_{amfi_code}_{short_name}.csv"
    df.to_csv(out_file, index=False)

    latest = df.dropna(subset=["date"]).iloc[-1]
    print(
        f"  Saved {len(df):,} rows -> {out_file.name} "
        f"(latest: {latest['date'].strftime('%Y-%m-%d')} | NAV = {latest['nav']:.4f})"
    )
    return df


def main() -> None:
    print("=" * 70)
    print("FETCHING LIVE NAV DATA FROM mfapi.in")
    print("=" * 70)

    all_frames: list[pd.DataFrame] = []
    for code, short_name in SCHEMES.items():
        df = fetch_scheme_nav(code, short_name)
        if df is not None:
            all_frames.append(df)

    if all_frames:
        combined = pd.concat(all_frames, ignore_index=True)
        combined_path = RAW_DIR / "live_nav_combined_6_schemes.csv"
        combined.to_csv(combined_path, index=False)
        print(f"\nCombined CSV saved: {combined_path.name} ({len(combined):,} total rows)")
        print(f"Successfully fetched {len(all_frames)} / {len(SCHEMES)} schemes.")
    else:
        print("\nNo schemes were fetched. Check your internet connection and try again.")


if __name__ == "__main__":
    main()
