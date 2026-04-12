# =============================================================================
# clean_data.py
# Loads raw CSVs, cleans and enriches each indicator, then pivots everything
# into one wide master dataframe saved to data/processed/master_data.csv
# =============================================================================

import os
import pandas as pd

# -----------------------------------------------------------------------------
# PATHS
# -----------------------------------------------------------------------------
BASE_DIR      = os.path.join(os.path.dirname(__file__), "..")
RAW_DIR       = os.path.join(BASE_DIR, "data", "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")

# Map: CSV filename -> short column name used in the wide master dataframe
SERIES = {
    "GDPC1":    "gdp",
    "UNRATE":   "unrate",
    "CPIAUCSL": "cpi",
    "FEDFUNDS": "fedfunds",
    "UMCSENT":  "sentiment",
}

# -----------------------------------------------------------------------------
# NBER RECESSION DATE RANGES
# Each tuple is (start, end) inclusive. We'll flag any date that falls inside.
# -----------------------------------------------------------------------------
RECESSION_PERIODS = [
    ("2007-12-01", "2009-06-01"),   # Great Recession
    ("2020-02-01", "2020-04-01"),   # COVID recession
]


# -----------------------------------------------------------------------------
# STEP 1 — LOAD AND STANDARDIZE EACH CSV
# Read every raw CSV, normalize its date column to YYYY-MM-01, forward-fill
# any gaps, then return a clean two-column dataframe: (date, value).
# -----------------------------------------------------------------------------
def load_and_clean(series_id):
    path = os.path.join(RAW_DIR, f"{series_id}.csv")
    df = pd.read_csv(path)

    # Parse dates and snap every date to the 1st of its month (YYYY-MM-01).
    # This makes all 5 series align on the same monthly spine.
    df["date"] = pd.to_datetime(df["date"]).dt.to_period("M").dt.to_timestamp()

    # Sort chronologically so rolling calculations work correctly
    df = df.sort_values("date").reset_index(drop=True)

    # Forward-fill missing values — carries the last known reading forward.
    # Common in economic data where some months have no new observation.
    df["value"] = df["value"].ffill()

    # Keep only the two columns we need for merging later
    return df[["date", "value"]].copy()


# -----------------------------------------------------------------------------
# STEP 2 — CALCULATE ROLLING AVERAGES AND YoY CHANGE
# Adds three new columns to a series dataframe:
#   _3m  : 3-month rolling average (smooths short-term noise)
#   _12m : 12-month rolling average (reveals longer trend)
#   _yoy : year-over-year percent change vs. same month last year
# min_periods=1 prevents NaN for the first few rows at the start of the window.
# -----------------------------------------------------------------------------
def add_features(df, col_name):
    df[f"{col_name}_3m"]  = df["value"].rolling(window=3,  min_periods=1).mean().round(4)
    df[f"{col_name}_12m"] = df["value"].rolling(window=12, min_periods=1).mean().round(4)

    # YoY: compare this month's value to the value exactly 12 rows (months) ago.
    # shift(12) moves the column down by 12 positions — no date arithmetic needed
    # because the series is already on a clean monthly spine.
    prior = df["value"].shift(12)
    df[f"{col_name}_yoy"] = ((df["value"] - prior) / prior * 100).round(4)

    # Rename the raw value column to the short indicator name
    df = df.rename(columns={"value": col_name})
    return df


# -----------------------------------------------------------------------------
# STEP 3 — BUILD RECESSION FLAG
# Returns a function that maps a date to 1 if it falls inside any NBER
# recession period, 0 otherwise.
# -----------------------------------------------------------------------------
def make_recession_flag(date_series):
    flag = pd.Series(0, index=date_series.index)
    for start, end in RECESSION_PERIODS:
        s = pd.Timestamp(start)
        e = pd.Timestamp(end)
        flag |= ((date_series >= s) & (date_series <= e)).astype(int)
    return flag


# -----------------------------------------------------------------------------
# STEP 4 — PIVOT TO WIDE MASTER DATAFRAME
# Merge all 5 enriched dataframes on date, then add recession_flag.
# GDP is quarterly (39 rows) and monthly series have 119-120 rows.
# After an outer merge the quarterly GDP cells will be NaN on non-quarter months
# — we forward-fill those so every monthly row has a GDP reading.
# -----------------------------------------------------------------------------
def build_master(series_dict):
    master = None
    for col_name, df in series_dict.items():
        df = df.set_index("date")
        if master is None:
            master = df
        else:
            # Outer join keeps all dates from both sides
            master = master.join(df, how="outer")

    master = master.sort_index().reset_index().rename(columns={"index": "date"})

    # Forward-fill GDP columns across the monthly gaps left by quarterly cadence
    gdp_cols = [c for c in master.columns if c.startswith("gdp")]
    master[gdp_cols] = master[gdp_cols].ffill()

    # Add recession flag based on date
    master["recession_flag"] = make_recession_flag(master["date"])

    # Enforce the requested column order
    ordered_cols = [
        "date",
        "gdp",    "unrate",    "cpi",    "fedfunds",    "sentiment",
        "gdp_3m", "unrate_3m", "cpi_3m", "fedfunds_3m", "sentiment_3m",
        "gdp_12m","unrate_12m","cpi_12m","fedfunds_12m","sentiment_12m",
        "gdp_yoy","unrate_yoy","cpi_yoy","fedfunds_yoy","sentiment_yoy",
        "recession_flag",
    ]
    # Only keep columns that actually exist (safety guard)
    ordered_cols = [c for c in ordered_cols if c in master.columns]
    return master[ordered_cols]


# -----------------------------------------------------------------------------
# MAIN
# Orchestrates all steps and saves the final CSV.
# -----------------------------------------------------------------------------
def main():
    os.makedirs(PROCESSED_DIR, exist_ok=True)

    print("Loading and cleaning raw CSVs...\n")
    series_dict = {}
    for series_id, col_name in SERIES.items():
        df = load_and_clean(series_id)
        df = add_features(df, col_name)
        series_dict[col_name] = df
        print(f"  [OK] {series_id} ({col_name}) — {len(df)} rows, columns: {list(df.columns)}")

    print("\nBuilding wide master dataframe...")
    master = build_master(series_dict)

    # Save to processed folder
    out_path = os.path.join(PROCESSED_DIR, "master_data.csv")
    master.to_csv(out_path, index=False)
    print(f"  [OK] Saved to {out_path}\n")

    # ---------------------------------------------------------------------
    # SUMMARY STATS
    # ---------------------------------------------------------------------
    print("=" * 60)
    print(f"Final dataframe shape : {master.shape[0]} rows x {master.shape[1]} columns")
    print(f"Date range            : {master['date'].min().date()} → {master['date'].max().date()}")
    print(f"Recession-flagged rows: {master['recession_flag'].sum()}")
    print("=" * 60)

    print("\nFirst 5 rows:\n")
    # Print wide df in two halves so it fits the terminal without wrapping
    half = master.shape[1] // 2
    print(master.head().iloc[:, :half].to_string(index=False))
    print()
    print(master.head().iloc[:, half:].to_string(index=False))
    print()


if __name__ == "__main__":
    main()
