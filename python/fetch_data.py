# =============================================================================
# fetch_data.py
# Connects to the FRED API and downloads 5 economic indicators as CSV files.
# =============================================================================

import os
from datetime import date

# -----------------------------------------------------------------------------
# CONFIGURATION
# Fetch a rolling ten-year window, including the current calendar month.
# Supply the API key via the environment only when refreshing the snapshot.
# -----------------------------------------------------------------------------
today = date.today()
END_DATE = today.isoformat()
year, month = divmod(today.year * 12 + today.month - 1 - 119, 12)
START_DATE = date(year, month + 1, 1).isoformat()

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

    import pandas as pd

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
    api_key = os.environ.get("FRED_API_KEY", "").strip()
    if not api_key:
        raise SystemExit(
            "Set FRED_API_KEY in your environment to refresh the data. "
            "You can use the bundled CSVs offline without a key."
        )

    from fredapi import Fred

    # Make sure the output directory exists before writing anything
    os.makedirs(RAW_DATA_DIR, exist_ok=True)

    # Connect to the FRED API with our key
    fred = Fred(api_key=api_key)

    print(f"\nFetching data from {START_DATE} to {END_DATE}\n")

    # Loop through every indicator and fetch it
    for series_id, indicator_name, _ in INDICATORS:
        try:
            fetch_and_save(fred, series_id, indicator_name)
        except Exception as exc:
            # HTTP exceptions may include the credential in a request URL.
            raise SystemExit(
                f"Could not refresh {series_id} ({type(exc).__name__}). "
                "Check the API key, network connection and output directory."
            ) from None

    print("\nAll indicators downloaded successfully.\n")


if __name__ == "__main__":
    main()
