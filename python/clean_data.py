"""Align FRED observations by calendar month and calculate changes offline."""

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
SERIES = {
    "GDPC1": "gdp",
    "UNRATE": "unrate",
    "CPIAUCSL": "cpi",
    "FEDFUNDS": "fedfunds",
    "UMCSENT": "sentiment",
}

# Include both boundary months of the NBER peak-to-trough intervals.
RECESSION_PERIODS = (("2007-12", "2009-06"), ("2020-02", "2020-04"))


def load_series(series_id):
    frame = pd.read_csv(RAW_DIR / f"{series_id}.csv", parse_dates=["date"])
    months = frame["date"].dt.to_period("M")
    if frame.empty or months.isna().any() or months.duplicated().any():
        raise ValueError(f"{series_id}: expected one observation per reported period")
    values = pd.to_numeric(frame["value"], errors="raise")
    series = pd.Series(values.to_numpy(), index=pd.PeriodIndex(months)).sort_index()
    if series_id == "GDPC1" and not series.index.month.isin([1, 4, 7, 10]).all():
        raise ValueError("GDPC1 must use quarter-start dates")
    return series


def build_master():
    series = {name: load_series(key) for key, name in SERIES.items()}
    first = min(col.index.min() for col in series.values())
    last = max(col.index.max() for col in series.values())
    months = pd.period_range(first, last, freq="M", name="date")
    levels = pd.DataFrame(series, index=months)

    # Each GDP release describes one quarter. Repeat its value within that
    # quarter only. This is retrospective alignment, not release-time data.
    quarter_start = months.asfreq("Q").asfreq("M", how="start")
    levels["gdp"] = series["gdp"].reindex(quarter_start).to_numpy()

    # A gap leaves the rolling window incomplete. Never substitute a nearby
    # observation for the same calendar month of the prior year.
    master = levels.copy()
    for window in (3, 12):
        means = levels.rolling(window, min_periods=window).mean().round(4)
        master = master.join(means.add_suffix(f"_{window}m"))
    prior = levels.shift(12)
    changes = ((levels - prior) / prior.where(prior.ne(0)) * 100).round(4)
    master = master.join(changes.add_suffix("_yoy"))
    master["recession_flag"] = 0
    for start, end in RECESSION_PERIODS:
        master.loc[(months >= start) & (months <= end), "recession_flag"] = 1
    master.index = master.index.to_timestamp()
    return master.reset_index()


def main():
    master = build_master()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    master.to_csv(PROCESSED_DIR / "master_data.csv", index=False)
    print(f"Built {len(master)} monthly rows from {master.date.min():%Y-%m} to {master.date.max():%Y-%m}.")


if __name__ == "__main__":
    main()
