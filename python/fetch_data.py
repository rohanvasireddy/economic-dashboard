# =============================================================================
# fetch_data.py
# Connects to the FRED API and downloads 5 economic indicators as CSV files.
# =============================================================================

import os
from datetime import datetime, timedelta
import pandas as pd
from fredapi import Fred

# -----------------------------------------------------------------------------
# CONFIGURATION
# Your FRED API key and the date range (last 10 years from today)
# -----------------------------------------------------------------------------
FRED_API_KEY = "ba5c27a60a2c5953b51eb33f7ec50354"
END_DATE = datetime.today().strftime("%Y-%m-%d")
START_DATE = (datetime.today() - timedelta(days=365 * 10)).strftime("%Y-%m-%d")

# Path to the folder where raw CSVs will be saved
RAW_DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")

# -----------------------------------------------------------------------------
# INDICATORS TO FETCH
# Each entry: (FRED series ID, human-readable name, frequency note)
# -----------------------------------------------------------------------------
INDICATORS = [
    ("GDPC1",    "GDP (Real)",             "quarterly"),
    ("UNRATE",   "Unemployment Rate",      "monthly"),
    ("CPIAUCSL", "CPI Inflation",          "monthly"),
    ("FEDFUNDS", "Federal Funds Rate",     "monthly"),
    ("UMCSENT",  "Consumer Sentiment",     "monthly"),
]

# -----------------------------------------------------------------------------
# FETCH AND SAVE
# Loops through each indicator, pulls data from FRED, and writes a CSV.
# -----------------------------------------------------------------------------
def fetch_and_save(fred, series_id, indicator_name):
    """Download one series from FRED and save it as a CSV."""

    # Pull the time series from FRED between our start and end dates
    series = fred.get_series(series_id, observation_start=START_DATE, observation_end=END_DATE)

    # Convert the pandas Series to a DataFrame with clean column names
    df = series.reset_index()
    df.columns = ["date", "value"]

    # Add a column so every row knows which indicator it belongs to
    df["indicator_name"] = indicator_name

    # Drop any rows where FRED returned no value (NaN)
    df = df.dropna(subset=["value"])

    # Format the date column as YYYY-MM-DD string for readability
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")

    # Build the output file path, e.g. data/raw/GDPC1.csv
    out_path = os.path.join(RAW_DATA_DIR, f"{series_id}.csv")

    # Write to CSV without the pandas row-index column
    df.to_csv(out_path, index=False)

    print(f"  [OK] {indicator_name} ({series_id}) — {len(df)} rows saved to {out_path}")


def main():
    # Make sure the output directory exists before writing anything
    os.makedirs(RAW_DATA_DIR, exist_ok=True)

    # Connect to the FRED API with our key
    fred = Fred(api_key=FRED_API_KEY)

    print(f"\nFetching data from {START_DATE} to {END_DATE}\n")

    # Loop through every indicator and fetch it
    for series_id, indicator_name, _ in INDICATORS:
        fetch_and_save(fred, series_id, indicator_name)

    print("\nAll indicators downloaded successfully.\n")


if __name__ == "__main__":
    main()
