# =============================================================================
# load_to_sql.py
# Loads all raw CSVs into a SQLite database, creates views, and runs queries.
# =============================================================================

import os
import pandas as pd
import sqlalchemy as sa

# -----------------------------------------------------------------------------
# PATHS
# Locate the database file and the raw CSV folder relative to this script.
# -----------------------------------------------------------------------------
BASE_DIR    = os.path.join(os.path.dirname(__file__), "..")
DB_PATH     = os.path.join(BASE_DIR, "database", "economic_data.db")
RAW_DIR     = os.path.join(BASE_DIR, "data", "raw")

# Map: CSV filename (without .csv) -> SQL table name (lowercase)
SERIES = {
    "GDPC1":    "gdpc1",
    "UNRATE":   "unrate",
    "CPIAUCSL": "cpiaucsl",
    "FEDFUNDS": "fedfunds",
    "UMCSENT":  "umcsent",
}

# -----------------------------------------------------------------------------
# DATABASE CONNECTION
# SQLAlchemy creates the .db file automatically if it doesn't exist.
# -----------------------------------------------------------------------------
def get_engine():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    engine = sa.create_engine(f"sqlite:///{DB_PATH}")
    print(f"  Connected to database at: {DB_PATH}\n")
    return engine


# -----------------------------------------------------------------------------
# LOAD CSVs INTO INDIVIDUAL TABLES
# Each series gets its own table named after the series ID.
# Replace each table with the bundled source rows on every run.
# -----------------------------------------------------------------------------
def load_individual_tables(engine):
    print("Loading individual indicator tables...")
    for series_id, table_name in SERIES.items():
        csv_path = os.path.join(RAW_DIR, f"{series_id}.csv")
        df = pd.read_csv(csv_path)
        records = df[["date", "value", "indicator_name"]].to_dict("records")
        with engine.begin() as conn:
            # Table names come only from SERIES. Bind all observation values.
            conn.execute(sa.text(f"DROP TABLE IF EXISTS {table_name}"))
            conn.execute(sa.text(f"""CREATE TABLE {table_name} (
                date TEXT PRIMARY KEY, value REAL NOT NULL, indicator_name TEXT NOT NULL
            )"""))
            conn.execute(sa.text(
                f"INSERT INTO {table_name} VALUES (:date, :value, :indicator_name)"
            ), records)
        print(f"  [OK] {series_id} -> table '{table_name}' ({len(df)} rows)")
    print()


# -----------------------------------------------------------------------------
# BUILD MASTER TABLE: all_indicators
# Unions all 5 individual tables into one flat table sorted by date.
# -----------------------------------------------------------------------------
def create_master_table(engine):
    print("Creating master table: all_indicators...")
    union_sql = "\nUNION ALL\n".join(
        [f"SELECT date, value, indicator_name FROM {tbl}" for tbl in SERIES.values()]
    )
    with engine.begin() as conn:
        conn.execute(sa.text("DROP TABLE IF EXISTS all_indicators"))
        conn.execute(sa.text(f"""
            CREATE TABLE all_indicators AS
            SELECT * FROM ({union_sql})
            ORDER BY indicator_name, date
        """))
    print("  [OK] all_indicators created\n")


# -----------------------------------------------------------------------------
# CREATE SQL VIEWS
# Views are saved queries — they always reflect the latest data in the tables.
# -----------------------------------------------------------------------------
def create_views(engine):
    print("Creating SQL views...")

    views = {

        # Average value grouped by year and indicator
        "yearly_averages": """
            SELECT
                indicator_name,
                CAST(strftime('%Y', date) AS INTEGER) AS year,
                ROUND(AVG(value), 4) AS avg_value
            FROM all_indicators
            GROUP BY indicator_name, year
            ORDER BY indicator_name, year
        """,

        # Year-over-year percent change per indicator
        # Uses a self-join: match each row to the same indicator exactly 1 year prior.
        "yoy_change": """
            SELECT
                a.indicator_name,
                a.date,
                a.value AS current_value,
                b.value AS prior_year_value,
                ROUND(((a.value - b.value) / NULLIF(b.value, 0)) * 100, 4) AS yoy_pct_change
            FROM all_indicators a
            JOIN all_indicators b
              ON  a.indicator_name = b.indicator_name
              AND strftime('%m', a.date) = strftime('%m', b.date)
              AND CAST(strftime('%Y', a.date) AS INTEGER) =
                  CAST(strftime('%Y', b.date) AS INTEGER) + 1
            ORDER BY a.indicator_name, a.date
        """,

        # A screening rule distinct from the NBER dates in the processed CSV.
        # Match the prior quarter one calendar year earlier before applying
        # each quarterly observation to the corresponding labor months.
        "recession_context": """
            SELECT
                u.date,
                u.value AS unemployment_rate,
                g.value AS gdp_value,
                CASE
                    WHEN g.value IS NULL OR prior.value IS NULL THEN NULL
                    WHEN u.value > 6 AND g.value < prior.value THEN 1
                    ELSE 0
                END AS recession_flag
            FROM unrate u
            LEFT JOIN gdpc1 g
              ON u.date >= g.date AND u.date < date(g.date, '+3 months')
            LEFT JOIN gdpc1 prior ON prior.date = date(g.date, '-1 year')
            ORDER BY u.date
        """,
    }

    with engine.begin() as conn:
        for view_name, view_sql in views.items():
            conn.execute(sa.text(f"DROP VIEW IF EXISTS {view_name}"))
            conn.execute(sa.text(f"CREATE VIEW {view_name} AS {view_sql}"))
            print(f"  [OK] view '{view_name}' created")
    print()


# -----------------------------------------------------------------------------
# ANALYTICAL QUERIES
# Run three questions against the views/tables and print formatted results.
# -----------------------------------------------------------------------------
def run_queries(engine):
    print("=" * 60)
    print("ANALYTICAL QUERY RESULTS")
    print("=" * 60)

    with engine.connect() as conn:

        # ------------------------------------------------------------------
        # Q1: Which month had the highest unemployment in the last 10 years?
        # ------------------------------------------------------------------
        print("\n1. HIGHEST UNEMPLOYMENT MONTH (last 10 years)")
        print("-" * 45)
        q1 = sa.text("""
            SELECT date, value AS unemployment_rate
            FROM unrate
            ORDER BY value DESC
            LIMIT 5
        """)
        for row in conn.execute(q1):
            print(f"   {row.date}   {row.unemployment_rate:.1f}%")

        # ------------------------------------------------------------------
        # Q2: Average inflation (CPI YoY % change) per year
        # ------------------------------------------------------------------
        print("\n2. AVERAGE INFLATION (YoY % change) PER YEAR")
        print("-" * 45)
        q2 = sa.text("""
            SELECT
                CAST(strftime('%Y', date) AS INTEGER) AS year,
                ROUND(AVG(yoy_pct_change), 2) AS avg_inflation_pct
            FROM yoy_change
            WHERE indicator_name = 'CPI Inflation'
            GROUP BY year
            ORDER BY year
        """)
        for row in conn.execute(q2):
            print(f"   {row.year}   {row.avg_inflation_pct:+.2f}%")

        # ------------------------------------------------------------------
        # Q3: When did the Fed raise rates fastest?
        # Largest single-month increase in the federal funds rate.
        # ------------------------------------------------------------------
        print("\n3. FASTEST FED RATE HIKES (top 10 single-month increases)")
        print("-" * 55)
        q3 = sa.text("""
            SELECT
                a.date,
                ROUND(a.value - b.value, 4) AS rate_increase
            FROM fedfunds a
            JOIN fedfunds b
              ON strftime('%Y-%m', b.date) = strftime('%Y-%m',
                    date(a.date, '-1 month'))
            WHERE rate_increase > 0
            ORDER BY rate_increase DESC
            LIMIT 10
        """)
        for row in conn.execute(q3):
            print(f"   {row.date}   +{row.rate_increase:.2f}pp")

    print("\n" + "=" * 60)
    print("All queries complete.")
    print("=" * 60 + "\n")


# -----------------------------------------------------------------------------
# MAIN
# Run all steps in order.
# -----------------------------------------------------------------------------
def main():
    engine = get_engine()
    load_individual_tables(engine)
    create_master_table(engine)
    create_views(engine)
    run_queries(engine)


if __name__ == "__main__":
    main()
