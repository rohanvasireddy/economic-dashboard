"""Reconcile the bundled data products offline, using only the standard library."""

import csv
import math
import sqlite3
import statistics
import xml.etree.ElementTree as ET
from contextlib import closing
from datetime import date
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SERIES = {"gdp": "GDPC1", "unrate": "UNRATE", "cpi": "CPIAUCSL",
          "fedfunds": "FEDFUNDS", "sentiment": "UMCSENT"}
REPORTS = ROOT / "outputs" / "reports"


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def check(condition, label):
    if not condition:
        raise ValueError(label)


def equal(value, expected, label, tolerance=1e-7):
    if expected is None:
        check(value in (None, ""), f"{label} should be missing")
    else:
        check(value not in (None, "") and
              math.isclose(float(value), expected, abs_tol=tolerance, rel_tol=0),
              f"{label} has {value}, expected {expected}")


def offset(month, delta):
    year, index = divmod(month.year * 12 + month.month - 1 + delta, 12)
    return date(year, index + 1, 1)


def check_sources(db):
    check(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "SQLite integrity")
    series, all_rows = {}, []
    for field, code in SERIES.items():
        rows = read_csv(ROOT / "data" / "raw" / f"{code}.csv")
        values = [(r["date"], float(r["value"]), r["indicator_name"]) for r in rows]
        stored = db.execute(f"SELECT date, value, indicator_name FROM {code} ORDER BY date")
        check(values == stored.fetchall(), f"SQLite table {code}")
        series[field] = {date.fromisoformat(day): v for day, v, _ in values}
        check(len(rows) == len(series[field]) > 0, f"Missing or duplicate {code} dates")
        all_rows.extend(values)
    check(sorted(all_rows) == sorted(db.execute("SELECT * FROM all_indicators")), "SQL union")
    for day, rate, level, flag in db.execute("SELECT * FROM recession_context"):
        month = date.fromisoformat(day)
        quarter = offset(month, -((month.month - 1) % 3))
        now = series["gdp"].get(quarter)
        prior = series["gdp"].get(offset(quarter, -12))
        expected = None if None in (now, prior) else int(rate > 6 and now < prior)
        check((level, flag) == (now, expected), f"SQL screen {day}")
    print(f"Reconciled {len(all_rows)} raw observations with SQLite.")
    return series


def check_months(rows, series):
    def value(field, t):
        if field == "gdp":
            t = offset(t, -((t.month - 1) % 3))
        return series[field].get(t)

    first = min(min(s) for s in series.values())
    last = max(max(s) for s in series.values())
    check(offset(first, len(rows) - 1) == last, "Monthly coverage")
    for i, row in enumerate(rows):
        month = offset(first, i)
        check(row["date"] == month.isoformat(), f"Monthly order {month}")
        for field in SERIES:
            now, prior = value(field, month), value(field, offset(month, -12))
            equal(row[field], now, f"{month} {field}")
            yoy = None if now is None or not prior else 100 * (now - prior) / prior
            equal(row[field + "_yoy"], yoy, f"{month} {field} change", 0.00005001)
            for width in (3, 12):
                window = [value(field, offset(month, -k)) for k in range(width)]
                avg = None if None in window else statistics.mean(window)
                key = f"{field}_{width}m"
                equal(row[key], avg, f"{month} {key}", 0.00005001)
    print(f"Checked five levels, two rolling windows and YoY changes for {len(rows)} months.")


def check_reports(rows):
    complete = [row for row in rows if all(row[key] for key in SERIES)]
    report = (REPORTS / "analysis_summary.txt").read_text(encoding="utf-8")
    check(f"Complete months used for correlations: {len(complete)}" in report, "R sample size")
    with ZipFile(REPORTS / "economic_summary.xlsx") as book:
        check(book.testzip() is None, "Workbook integrity")
        sheets = []
        for number in range(1, 5):
            xml = ET.fromstring(book.read(f"xl/worksheets/sheet{number}.xml"))
            cells = {}
            for cell in xml.findall(".//{*}c"):
                check(cell.get("t") != "e", f"Excel error in sheet {number}")
                cells[cell.get("r")] = cell.findtext("{*}v")
            sheets.append(cells)
    for i, row in enumerate(rows, start=2):
        serial = (date.fromisoformat(row["date"]) - date(1899, 12, 30)).days
        equal(sheets[0].get(f"A{i}"), serial, f"Workbook date row {i}")
        for j, val in enumerate(list(row.values())[1:], start=1):
            key = f"{chr(65 + j)}{i}"
            equal(sheets[0].get(key), float(val) if val else None, f"Workbook {key}", 0.00005001)
    for name in ("correlation_heatmap", "fed_vs_inflation", "gdp_vs_unemployment",
                 "time_series", "yearly_averages"):
        with (ROOT / "outputs" / "charts" / f"{name}.png").open("rb") as image:
            check(image.read(8) == b"\x89PNG\r\n\x1a\n", name)
    print(f"Verified the R sample ({len(complete)} months), workbook data and five PNG headers.")


def main():
    db_path = ROOT / "database" / "economic_data.db"
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        series = check_sources(db)
    rows = read_csv(ROOT / "data" / "processed" / "master_data.csv")
    check_months(rows, series)
    check_reports(rows)


if __name__ == "__main__":
    main()
