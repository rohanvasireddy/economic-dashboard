# =============================================================================
# export_excel.py
# Builds a formatted 4-sheet Excel workbook from master_data.csv. Uses openpyxl for all formatting.
# =============================================================================

import os
import numpy as np
import pandas as pd
import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import ColorScaleRule, CellIsRule

# -----------------------------------------------------------------------------
# PATHS
# -----------------------------------------------------------------------------
BASE_DIR    = os.path.join(os.path.dirname(__file__), "..")
CSV_PATH    = os.path.join(BASE_DIR, "data", "processed", "master_data.csv")
OUT_PATH    = os.path.join(BASE_DIR, "outputs", "reports", "economic_summary.xlsx")
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

# The 5 main indicator columns and their display names
INDICATORS = {
    "gdp":      "GDP (Real $B)",
    "unrate":   "Unemployment %",
    "cpi":      "CPI Index",
    "fedfunds": "Fed Funds Rate %",
    "sentiment":"Consumer Sentiment",
}

# -----------------------------------------------------------------------------
# STYLE CONSTANTS
# -----------------------------------------------------------------------------
HEADER_FONT    = Font(bold=True, color="FFFFFF", size=11)
HEADER_FILL    = PatternFill("solid", fgColor="1F4E79")   # dark navy
ALT_ROW_FILL   = PatternFill("solid", fgColor="DCE6F1")   # light blue
WHITE_FILL     = PatternFill("solid", fgColor="FFFFFF")
GREEN_FILL     = PatternFill("solid", fgColor="C6EFCE")
RED_FILL       = PatternFill("solid", fgColor="FFC7CE")
GREEN_FONT     = Font(color="276221")
RED_FONT       = Font(color="9C0006")
CENTERED       = Alignment(horizontal="center", vertical="center")
LEFT_ALIGN     = Alignment(horizontal="left",   vertical="center")

def thin_border():
    s = Side(style="thin", color="CCCCCC")
    return Border(left=s, right=s, top=s, bottom=s)

# -----------------------------------------------------------------------------
# HELPERS
# -----------------------------------------------------------------------------
def style_header_row(ws, row_num, num_cols):
    """Apply navy/white bold styling to a header row."""
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row_num, column=col)
        cell.font      = HEADER_FONT
        cell.fill      = HEADER_FILL
        cell.alignment = CENTERED
        cell.border    = thin_border()

def autofit_columns(ws, min_width=10, max_width=35):
    """Set each column width to the length of its longest cell value."""
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            try:
                val_len = len(str(cell.value)) if cell.value is not None else 0
                max_len = max(max_len, val_len)
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 3, max_width))

def write_dataframe(ws, df, start_row=1, index=False):
    """Write a DataFrame into a worksheet starting at start_row."""
    cols = ([df.index.name or ""] + list(df.columns)) if index else list(df.columns)
    # Header
    for c_idx, col_name in enumerate(cols, 1):
        ws.cell(row=start_row, column=c_idx, value=col_name)
    # Data rows
    for r_idx, row in enumerate(df.itertuples(index=index), start_row + 1):
        for c_idx, val in enumerate(row, 1):
            # Convert numpy types to native Python so openpyxl is happy
            if pd.isna(val):
                val = None
            elif isinstance(val, np.integer):
                val = int(val)
            elif isinstance(val, np.floating):
                val = float(val)
            ws.cell(row=r_idx, column=c_idx, value=val)
    return len(cols), len(df)

# =============================================================================
# SHEET 1 — Raw Data
# Full master_data.csv as a formatted table with frozen header and alt rows.
# =============================================================================
def build_sheet1(wb, df):
    ws = wb.create_sheet("Raw Data")

    num_cols, num_rows = write_dataframe(ws, df)
    style_header_row(ws, 1, num_cols)

    # Alternate row colors
    for r in range(2, num_rows + 2):
        fill = ALT_ROW_FILL if r % 2 == 0 else WHITE_FILL
        for c in range(1, num_cols + 1):
            cell = ws.cell(row=r, column=c)
            cell.fill      = fill
            cell.border    = thin_border()
            cell.alignment = LEFT_ALIGN

    ws.freeze_panes = "A2"      # freeze header row
    autofit_columns(ws)
    print(f"  [OK] Sheet 1 'Raw Data'            — {num_rows} rows x {num_cols} cols")

# =============================================================================
# SHEET 2 — Year over Year Changes
# Shows date + all _yoy columns with conditional green/red formatting.
# =============================================================================
def build_sheet2(wb, df):
    ws = wb.create_sheet("Year over Year Changes")

    yoy_cols = ["date"] + [c for c in df.columns if c.endswith("_yoy")]
    yoy_df   = df[yoy_cols].dropna(how="all", subset=[c for c in yoy_cols if c != "date"])

    num_cols, num_rows = write_dataframe(ws, yoy_df)
    style_header_row(ws, 1, num_cols)

    # Apply conditional formatting: green fill for positive, red for negative.
    # openpyxl CellIsRule applies per-column range (skip the date column = col 1).
    data_row_start = 2
    data_row_end   = num_rows + 1

    for col_idx in range(2, num_cols + 1):
        col_letter = get_column_letter(col_idx)
        cell_range = f"{col_letter}{data_row_start}:{col_letter}{data_row_end}"

        ws.conditional_formatting.add(cell_range, CellIsRule(
            operator="greaterThan", formula=["0"],
            fill=GREEN_FILL, font=GREEN_FONT
        ))
        ws.conditional_formatting.add(cell_range, CellIsRule(
            operator="lessThan", formula=["0"],
            fill=RED_FILL, font=RED_FONT
        ))

    # Style data cells (border + alignment)
    for r in range(2, num_rows + 2):
        for c in range(1, num_cols + 1):
            cell = ws.cell(row=r, column=c)
            cell.border    = thin_border()
            cell.alignment = CENTERED

    ws.freeze_panes = "B2"
    autofit_columns(ws)
    print(f"  [OK] Sheet 2 'Year over Year Changes' — {num_rows} rows x {num_cols} cols")

# =============================================================================
# SHEET 3 — Correlation Matrix
# Correlation between all 5 indicators with a red-green color scale.
# =============================================================================
def build_sheet3(wb, df):
    ws = wb.create_sheet("Correlation Matrix")

    # Compute correlation on the 5 main indicator columns
    cor_df = df[list(INDICATORS.keys())].dropna().corr().round(2)
    # Rename rows/cols to display names
    cor_df.columns = list(INDICATORS.values())
    cor_df.index   = list(INDICATORS.values())

    # Write a blank top-left corner cell, then column headers
    ws.cell(row=1, column=1, value="Indicator")
    for c_idx, col_name in enumerate(cor_df.columns, 2):
        ws.cell(row=1, column=c_idx, value=col_name)
    style_header_row(ws, 1, len(cor_df.columns) + 1)

    # Write row label + correlation values
    for r_idx, (row_label, row_data) in enumerate(cor_df.iterrows(), 2):
        # Row header (indicator name)
        lbl_cell = ws.cell(row=r_idx, column=1, value=row_label)
        lbl_cell.font      = Font(bold=True, color="FFFFFF")
        lbl_cell.fill      = HEADER_FILL
        lbl_cell.alignment = CENTERED
        lbl_cell.border    = thin_border()

        for c_idx, val in enumerate(row_data, 2):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.alignment = CENTERED
            cell.border    = thin_border()
            cell.number_format = "0.00"

    # Color scale: red (-1) → white (0) → green (+1)
    data_start = f"B2"
    data_end   = get_column_letter(len(cor_df.columns) + 1) + str(len(cor_df) + 1)
    ws.conditional_formatting.add(f"{data_start}:{data_end}", ColorScaleRule(
        start_type="num",  start_value=-1, start_color="F8696B",   # red
        mid_type="num",    mid_value=0,    mid_color="FFFFFF",      # white
        end_type="num",    end_value=1,    end_color="63BE7B"        # green
    ))

    autofit_columns(ws)
    print(f"  [OK] Sheet 3 'Correlation Matrix'   — {len(cor_df)}x{len(cor_df.columns)} matrix")

# =============================================================================
# SHEET 4 — Key Statistics
# Min, max, mean, median, std dev + all-time high/low date for each indicator.
# =============================================================================
def build_sheet4(wb, df):
    ws = wb.create_sheet("Key Statistics")

    # Column headers
    headers = [
        "Indicator", "Min", "Max", "Mean", "Median", "Std Dev",
        "Sample high", "High date", "Sample low", "Low date"
    ]
    for c_idx, h in enumerate(headers, 1):
        ws.cell(row=1, column=c_idx, value=h)
    style_header_row(ws, 1, len(headers))

    for r_idx, (col, display_name) in enumerate(INDICATORS.items(), 2):
        series = df[col].dropna()
        dates  = df.loc[series.index, "date"]

        ath_idx = series.idxmax()
        atl_idx = series.idxmin()

        row_vals = [
            display_name,
            round(series.min(),    3),
            round(series.max(),    3),
            round(series.mean(),   3),
            round(series.median(), 3),
            round(series.std(),    3),
            round(series[ath_idx], 3),
            str(df.loc[ath_idx, "date"])[:10],
            round(series[atl_idx], 3),
            str(df.loc[atl_idx, "date"])[:10],
        ]

        fill = ALT_ROW_FILL if r_idx % 2 == 0 else WHITE_FILL
        for c_idx, val in enumerate(row_vals, 1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.fill      = fill
            cell.border    = thin_border()
            cell.alignment = CENTERED
            if c_idx == 1:
                cell.font = Font(bold=True)

    autofit_columns(ws)
    print(f"  [OK] Sheet 4 'Key Statistics'       — {len(INDICATORS)} indicators")

# =============================================================================
# MAIN
# =============================================================================
def main():
    print("Loading master_data.csv...")
    df = pd.read_csv(CSV_PATH, parse_dates=["date"])
    # Round all float columns to 4 decimal places for cleaner cell display
    float_cols = df.select_dtypes(include="float").columns
    df[float_cols] = df[float_cols].round(4)
    print(f"  {len(df)} rows loaded\n")

    print("Building workbook sheets...")
    wb = openpyxl.Workbook()
    wb.remove(wb.active)     # remove the default blank sheet

    build_sheet1(wb, df)
    build_sheet2(wb, df)
    build_sheet3(wb, df)
    build_sheet4(wb, df)

    # Show units explicitly. YoY values are already in percentage units.
    for ws in wb:
        ws.sheet_view.showGridLines = False
        ws.row_dimensions[1].height = 23
        if ws.title in ("Raw Data", "Year over Year Changes"):
            ws.auto_filter.ref = ws.dimensions
            ws.freeze_panes = "B2"
            for row in ws.iter_rows(min_row=2):
                row[0].number_format = "mmm yyyy"
                for cell in row[1:]:
                    if ws.cell(1, cell.column).value.endswith("_yoy"):
                        cell.number_format = '0.0000"%"'
        if ws.title == "Key Statistics":
            ws.freeze_panes = "B2"
            for row in ws.iter_rows(min_row=2):
                for col in (8, 10):
                    row[col - 1].number_format = "@"
    wb.active = wb["Key Statistics"]
    wb.save(OUT_PATH)
    print(f"\nWorkbook saved to: {OUT_PATH}")
    print(f"Sheets: {wb.sheetnames}")

    # Verify file size as a sanity check
    size_kb = os.path.getsize(OUT_PATH) // 1024
    print(f"File size: {size_kb} KB")


if __name__ == "__main__":
    main()
