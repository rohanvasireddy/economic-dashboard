# U.S. Economic Indicators

**[Open the dashboard](https://rohanvasireddy.github.io/economic-dashboard/)** · [Download Excel](https://rohanvasireddy.github.io/economic-dashboard/outputs/reports/economic_summary.xlsx) · [View the data](data/processed/master_data.csv) · [Read the R analysis](outputs/reports/analysis_summary.txt)

How did inflation, interest rates and the labor market move through the same economic cycle?

I joined **516 observations from five FRED series** into a monthly dataset spanning April 2016 through March 2026. The dashboard lets you switch indicators, compare rates, inspect individual dates and export the selected window. This is a fixed historical snapshot.

[![U.S. Economic Indicators. Year-over-year CPI inflation and the effective federal funds rate on a shared percentage scale.](web/preview.png)](https://rohanvasireddy.github.io/economic-dashboard/)

## Three views of the cycle

| Explore | What stands out in the snapshot |
| --- | --- |
| [Inflation and interest rates](https://rohanvasireddy.github.io/economic-dashboard/) | Annual CPI growth peaked at 8.98% in June 2022. The effective federal funds rate first reached its sample high of 5.33% in August 2023, 14 months later. |
| [Employment](https://rohanvasireddy.github.io/economic-dashboard/?series=unrate&compare=0) | The unemployment rate fell from 14.8% in April 2020 to 3.4% in April 2023, a change of 11.4 percentage points. |
| [Real output](https://rohanvasireddy.github.io/economic-dashboard/?series=gdp_yoy) | Real GDP fell 7.40% year over year in Q2 2020 and grew 12.39% in Q2 2021. The rebound uses the depressed 2020 quarter as its baseline. |

The comparisons describe timing. They cannot isolate the effect of policy or establish what caused a change.

## From raw data to the dashboard

| Stage | Files | Method |
| --- | --- | --- |
| Collect | [Raw observations](data/raw/) · [FRED client](python/fetch_data.py) | Keep one dated CSV per series. |
| Store | [SQL loader](python/load_to_sql.py) · [SQLite database](database/economic_data.db) | Reconcile source records with individual series tables and SQL views. |
| Align | [Calendar logic](python/clean_data.py) · [Master table](data/processed/master_data.csv) | Match the same calendar month a year earlier and use complete rolling windows. |
| Analyze | [R analysis](r/analyze.R) · [Five figures](outputs/charts/) | Compare distributions, correlations and an exploratory unemployment regression. |
| Present | [Chart code](web/dashboard.js) · [Excel export](python/export_excel.py) | Read the same published data in a browser or a four-sheet workbook. |

## Data notes

The monthly sources are [CPI](https://fred.stlouisfed.org/series/CPIAUCSL), [unemployment](https://fred.stlouisfed.org/series/UNRATE), [effective federal funds rate](https://fred.stlouisfed.org/series/FEDFUNDS) and [consumer sentiment](https://fred.stlouisfed.org/series/UMCSENT). [Real GDP](https://fred.stlouisfed.org/series/GDPC1) is quarterly. All five series are distributed by FRED, Federal Reserve Bank of St. Louis.

- **Frequency.** The master table repeats GDP only within the observed quarter. The dashboard plots each quarter once and compares it with the same quarter one year earlier.
- **Coverage.** October 2025 has no CPI or unemployment reading in the archive. Sentiment ends in February 2026 and GDP ends in Q4 2025. A blank cell represents unavailable data.
- **Interpretation.** The CPI level is a price index. Inflation on the chart is its annual percentage change. Common trends and repeated quarterly values limit the interpretation of the regression and correlations.

## Reproduce the analysis

To explore the bundled snapshot locally, run this command in the repository root and visit [the dashboard](http://127.0.0.1:8060/).

```sh
python3 -m http.server 8060 --bind 127.0.0.1
```

Verify the archived outputs with Python 3 and a current Node.js runtime. These checks run without network access.

```sh
python3 tests/verify_snapshot.py
node tests/dashboard.cjs
```

<details>
<summary><strong>Rebuild SQLite, the master data, R reports and workbook</strong></summary>

Use Python 3.10+ and R with <code>readr</code>, <code>dplyr</code>, <code>tidyr</code>, <code>ggplot2</code> and <code>scales</code>. Rebuilding replaces the derived files in your checkout. The five original CSVs are sufficient.

```sh
python3 -m pip install -r requirements.txt
python3 python/load_to_sql.py
python3 python/clean_data.py
Rscript r/analyze.R
Rscript r/visualize.R
python3 python/export_excel.py
python3 tests/verify_snapshot.py
node tests/dashboard.cjs
```

For a different vintage, use a separate checkout. Set <code>FRED_API_KEY</code> in your local environment and run <code>python3 python/fetch_data.py</code> before rebuilding. Keep credentials outside the repository. Source revisions or a changed window will require new snapshot expectations in the tests.

</details>

**Rohan Vasireddy** · Independent project · Python, SQL, R, JavaScript and Excel
