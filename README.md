# US Economic Indicator Dashboard

A fully automated data pipeline that pulls 5 key U.S. economic indicators from the FRED API, cleans and enriches them, loads them into a SQLite database, runs statistical analysis in R, generates publication-quality charts, and exports a formatted Excel workbook — all from a single reproducible workflow. The dashboard covers the last 10 years of macroeconomic data so trends, shocks, and policy responses are visible in one place.

---

## Why This Project

The last decade of U.S. economic history is one of the most dramatic on record. The COVID-19 shock in early 2020 sent unemployment surging to 14.8% in a single month — a level not seen since the Great Depression — before an equally rapid recovery compressed joblessness back below 4% within two years. That recovery, combined with supply-chain disruptions and massive fiscal stimulus, ignited the worst inflation episode in 40 years: CPI growth hit 8% in 2022. The Federal Reserve responded with the most aggressive rate-hiking cycle since the 1980s, raising the federal funds rate by as much as 0.70 percentage points in a single month. This project lets you see all of those forces — unemployment, inflation, GDP, interest rates, and consumer sentiment — in one unified dataset and explore how they interact.

---

## Tech Stack

| Layer | Tools |
|---|---|
| Data collection | Python, FRED API, `fredapi` |
| Data storage | SQLite, SQLAlchemy |
| Data processing | Python, pandas |
| Statistical analysis | R, `readr`, `dplyr`, `corrplot` |
| Visualization | R, `ggplot2` |
| Reporting | Python, `openpyxl`, Excel |
| Query layer | SQL (views inside SQLite) |

**Full stack:** `Python` | `R` | `SQL` | `Excel` | `FRED API` | `SQLite` | `ggplot2`

---

## Project Structure

```
economic-dashboard/
├── data/
│   ├── raw/                  # One CSV per FRED series (GDPC1, UNRATE, etc.)
│   └── processed/            # master_data.csv — cleaned wide dataframe
├── database/
│   └── economic_data.db      # SQLite database with tables + views
├── python/
│   ├── fetch_data.py         # Pull data from FRED API → data/raw/
│   ├── clean_data.py         # Clean, enrich, and pivot → master_data.csv
│   ├── load_to_sql.py        # Load CSVs into SQLite, create views, run queries
│   └── export_excel.py       # Export formatted 4-sheet Excel workbook
├── r/
│   ├── analyze.R             # Summary stats, correlation matrix, regression
│   └── visualize.R           # 5 ggplot2 charts saved to outputs/charts/
├── outputs/
│   ├── charts/               # 5 PNG charts (1200x800)
│   └── reports/              # analysis_summary.txt + economic_summary.xlsx
├── requirements.txt
├── .gitignore
└── README.md
```

---

## How to Run

> Run these commands in order from the project root directory.

**1. Install Python dependencies**
```bash
pip install -r requirements.txt
```

**2. Fetch data from the FRED API**
```bash
python python/fetch_data.py
```

**3. Load data into SQLite and run analytical queries**
```bash
python python/load_to_sql.py
```

**4. Clean, enrich, and build the master dataset**
```bash
python python/clean_data.py
```

**5. Run statistical analysis in R**
```bash
Rscript r/analyze.R
```

**6. Generate all charts**
```bash
Rscript r/visualize.R
```

**7. Export formatted Excel workbook**
```bash
python python/export_excel.py
```

---

## Key Findings

**1. COVID Unemployment Shock — April 2020: 14.8%**
The U.S. unemployment rate hit 14.8% in April 2020, the highest level in the 10-year dataset by a wide margin. The next four highest months (May–August 2020) represent the rapid but uneven recovery as the economy reopened.

**2. 2022 Inflation Surge — 8.0% Annual Average**
The CPI year-over-year change averaged 8.00% across 2022, the highest in 40 years. The dataset shows a clear ramp from near-target 2% inflation in 2019–2020 through the post-stimulus surge peaking in 2022, then a gradual cooling toward 2–3% by 2024–2025.

**3. Fastest Fed Rate Hike — November 2022: +0.70pp**
The Federal Reserve raised the federal funds rate by 0.70 percentage points in November 2022, the single largest monthly increase in the dataset. The entire top-10 fastest hikes occurred in 2022, confirming this as the most aggressive tightening cycle since the Volcker era.

---

## Charts

See `outputs/charts/` for all visualizations:

| File | Description |
|---|---|
| `time_series.png` | All 5 indicators over time, faceted, recession-shaded |
| `correlation_heatmap.png` | Pairwise correlation matrix with color scale |
| `gdp_vs_unemployment.png` | Scatter plot of GDP vs unemployment, colored by recession |
| `yearly_averages.png` | Side-by-side bar chart of unemployment and inflation by year |
| `fed_vs_inflation.png` | Fed funds rate vs CPI inflation, dual line, recession-shaded |

---

## Data Sources

All economic data is sourced from the **Federal Reserve Bank of St. Louis (FRED)**:

| Series ID | Indicator | Frequency |
|---|---|---|
| GDPC1 | Real GDP (Chained 2017 Dollars) | Quarterly |
| UNRATE | Unemployment Rate | Monthly |
| CPIAUCSL | Consumer Price Index (All Urban Consumers) | Monthly |
| FEDFUNDS | Federal Funds Effective Rate | Monthly |
| UMCSENT | University of Michigan: Consumer Sentiment | Monthly |

Source: [FRED Economic Data](https://fred.stlouisfed.org/) — Federal Reserve Bank of St. Louis.

Recession dates sourced from the **National Bureau of Economic Research (NBER)**.

---

## License

MIT License — free to use, modify, and distribute with attribution.
