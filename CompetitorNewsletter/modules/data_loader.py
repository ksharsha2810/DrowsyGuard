"""
modules/data_loader.py
========================
Loads every monthly Adverse Event (AE) file and every Recall workbook,
merges them into two clean master DataFrames, and exposes cached
Streamlit loader functions for the rest of the app.

Design notes
------------
- AE files: one sheet per file. Report Month is derived from the filename
  (ae_202601.xlsx -> Jan 2026), NOT from any column inside the sheet,
  because the requirement states the filename is the source of truth.
- Recall files: MULTIPLE sheets per workbook, sheet names are NOT
  hardcoded. Every sheet found is read and stacked into one long table,
  with a `recall_category` column recording which sheet it came from.
  Date Posted is derived from the filename (recall_202604.xlsx -> Apr 2026).
- Both loaders are defensive: a single malformed file logs a warning and
  is skipped rather than crashing the whole app.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from modules.preprocessing import (
    coerce_event_id,
    drop_duplicate_rows,
    extract_period_from_filename,
    fill_missing_text,
    normalize_columns,
    validate_required_columns,
)

logger = logging.getLogger(__name__)

# Columns we expect AE files to contain, after normalization. Adjust this
# list here (in one place) if your real files use different fields -
# nothing else in the codebase needs to change.
AE_REQUIRED_COLUMNS = [
    "event_id",
    "manufacturer",
    "brand_name",
    "product_code",
    "device_name",
    "event_type",
]

RECALL_REQUIRED_COLUMNS = [
    "event_id",
    "recalled_firm",
    "product_code",
]


class DataLoadError(RuntimeError):
    """Raised when no valid data files could be loaded at all."""


def _read_excel_safely(path: Path, **kwargs) -> pd.DataFrame | dict[str, pd.DataFrame] | None:
    """Wrap pd.read_excel with logging so one bad file doesn't crash the app."""
    try:
        return pd.read_excel(path, **kwargs)
    except Exception as exc:  # noqa: BLE001 - intentionally broad, this is I/O boundary
        logger.error("Failed to read Excel file %s: %s", path, exc)
        return None


def load_adverse_events(ae_dir: Path) -> pd.DataFrame:
    """
    Load and merge every ae_*.xlsx file in ae_dir into a single DataFrame.

    Each row is tagged with:
    - report_month        : formatted label, e.g. "Jan 2026"
    - report_month_date   : datetime, first of that month (for sorting/trends)
    - source_file         : original filename, for traceability/debugging
    """
    files = sorted(ae_dir.glob("ae_*.xlsx"))
    if not files:
        logger.warning("No AE files found in %s (expected pattern ae_YYYYMM.xlsx)", ae_dir)
        return pd.DataFrame()

    frames: list[pd.DataFrame] = []
    for file in files:
        period = extract_period_from_filename(file.name)
        if period is None:
            continue

        df = _read_excel_safely(file)
        if df is None or df.empty:
            logger.warning("Skipping empty or unreadable AE file: %s", file.name)
            continue

        df = normalize_columns(df)
        missing = validate_required_columns(df, AE_REQUIRED_COLUMNS, source_label=file.name)
        if missing:
            # We still load the file (partial data is often useful), but the
            # missing columns are logged so data-quality issues are visible.
            pass

        report_label, report_dt = period
        df["report_month"] = report_label
        df["report_month_date"] = report_dt
        df["source_file"] = file.name

        if "event_id" in df.columns:
            df["event_id"] = coerce_event_id(df["event_id"])

        frames.append(df)
        logger.info("Loaded %s rows from %s (%s)", len(df), file.name, report_label)

    if not frames:
        raise DataLoadError("No AE files could be loaded. Check data/ae/ for valid ae_YYYYMM.xlsx files.")

    master = pd.concat(frames, ignore_index=True, sort=False)
    master = drop_duplicate_rows(master)
    master = fill_missing_text(
        master,
        columns=["manufacturer", "brand_name", "product_code", "device_name", "event_type"],
    )
    logger.info("AE master dataset assembled: %s total rows from %s files", len(master), len(frames))
    return master


def load_recalls(recall_dir: Path) -> pd.DataFrame:
    """
    Load and merge every recall_*.xlsx workbook in recall_dir.

    Unlike AE files, each recall workbook can contain multiple sheets with
    varying, non-standard names. Every sheet is auto-detected (sheet_name=None
    tells pandas to return a dict of {sheet_name: DataFrame}) and stacked.

    Each row is tagged with:
    - date_posted        : formatted label, e.g. "Apr 2026" (from filename)
    - date_posted_date   : datetime, first of that month
    - recall_category    : the original sheet name (never hardcoded)
    - source_file        : original filename, for traceability/debugging
    """
    files = sorted(recall_dir.glob("recall_*.xlsx"))
    if not files:
        logger.warning("No recall files found in %s (expected pattern recall_YYYYMM.xlsx)", recall_dir)
        return pd.DataFrame()

    frames: list[pd.DataFrame] = []
    for file in files:
        period = extract_period_from_filename(file.name)
        if period is None:
            continue

        sheets = _read_excel_safely(file, sheet_name=None)  # dict of all sheets
        if not sheets:
            logger.warning("Skipping empty or unreadable recall workbook: %s", file.name)
            continue

        date_label, date_dt = period

        for sheet_name, sheet_df in sheets.items():
            if sheet_df is None or sheet_df.empty:
                logger.info("Sheet '%s' in %s is empty, skipping.", sheet_name, file.name)
                continue

            sheet_df = normalize_columns(sheet_df)
            missing = validate_required_columns(
                sheet_df, RECALL_REQUIRED_COLUMNS, source_label=f"{file.name}::{sheet_name}"
            )
            if missing:
                pass  # logged inside validate_required_columns

            sheet_df["date_posted"] = date_label
            sheet_df["date_posted_date"] = date_dt
            sheet_df["recall_category"] = sheet_name
            sheet_df["source_file"] = file.name

            if "event_id" in sheet_df.columns:
                sheet_df["event_id"] = coerce_event_id(sheet_df["event_id"])

            frames.append(sheet_df)
            logger.info(
                "Loaded %s rows from %s sheet '%s' (%s)",
                len(sheet_df), file.name, sheet_name, date_label,
            )

    if not frames:
        raise DataLoadError(
            "No recall data could be loaded. Check data/recall/ for valid recall_YYYYMM.xlsx files."
        )

    master = pd.concat(frames, ignore_index=True, sort=False)
    master = drop_duplicate_rows(master)
    if "recalled_firm" in master.columns:
        master = fill_missing_text(master, columns=["recalled_firm", "product_code"])
    logger.info(
        "Recall master dataset assembled: %s total rows from %s file/sheet combinations",
        len(master), len(frames),
    )
    return master


def load_mapping_file(path: Path, label: str) -> pd.DataFrame:
    """
    Generic loader for the small reference/mapping workbooks
    (FDA.xlsx, Firm_Mapping.xlsx, Pcode_OU_Mapping.xlsx).

    These are single-purpose lookup tables, so we just read, normalize
    columns, and return - no merging logic needed.
    """
    if not path.exists():
        logger.error("%s mapping file not found at %s", label, path)
        return pd.DataFrame()

    df = _read_excel_safely(path)
    if df is None:
        return pd.DataFrame()

    df = normalize_columns(df)
    logger.info("Loaded %s mapping file: %s rows, columns=%s", label, len(df), list(df.columns))
    return df


def get_latest_reporting_month(ae_df: pd.DataFrame) -> str | None:
    """Return the most recent report_month label present in the AE dataset."""
    if ae_df.empty or "report_month_date" not in ae_df.columns:
        return None
    latest_date = ae_df["report_month_date"].max()
    row = ae_df.loc[ae_df["report_month_date"] == latest_date].iloc[0]
    return row["report_month"]
