"""
modules/preprocessing.py
=========================
Shared, reusable cleaning utilities used by data_loader.py and
recall_matching.py. Keeping these here (instead of duplicating cleaning
code in every loader) satisfies the "no duplicated code" requirement.

Responsibilities
-----------------
- Normalize inconsistent column names across many Excel files
  (e.g. "Event ID", "event_id", "EventID " all become "event_id").
- Extract Report Month / Date Posted from filenames like ae_202601.xlsx.
- Validate that an Event ID column looks like a proper 5-digit ID.
- General null/duplicate handling helpers.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime

import pandas as pd

logger = logging.getLogger(__name__)

# Matches filenames like ae_202601.xlsx or recall_202606.xlsx
_FILENAME_DATE_PATTERN = re.compile(r"(\d{4})(\d{2})")


def normalize_column_name(col: str) -> str:
    """
    Convert any column header into a consistent snake_case form.

    Examples
    --------
    "Event ID"      -> "event_id"
    " Brand Name  " -> "brand_name"
    "Product-Code"  -> "product_code"
    """
    col = str(col).strip().lower()
    col = re.sub(r"[^a-z0-9]+", "_", col)
    col = re.sub(r"_+", "_", col).strip("_")
    return col


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Apply normalize_column_name() to every column in a DataFrame."""
    df = df.copy()
    df.columns = [normalize_column_name(c) for c in df.columns]
    return df


def extract_period_from_filename(filename: str) -> tuple[str, datetime] | None:
    """
    Extract a YYYYMM period from a filename such as 'ae_202601.xlsx'.

    Returns
    -------
    tuple(str, datetime) | None
        A tuple of (formatted label e.g. "Jan 2026", first-of-month datetime)
        or None if no date pattern was found.
    """
    match = _FILENAME_DATE_PATTERN.search(filename)
    if not match:
        logger.warning("Could not extract YYYYMM period from filename: %s", filename)
        return None
    year, month = int(match.group(1)), int(match.group(2))
    try:
        dt = datetime(year=year, month=month, day=1)
    except ValueError:
        logger.warning("Invalid year/month parsed from filename %s -> %s-%s",
                        filename, year, month)
        return None
    return dt.strftime("%b %Y"), dt


def coerce_event_id(series: pd.Series) -> pd.Series:
    """
    Standardize an Event ID column to zero-padded 5-digit strings.

    Non-numeric or malformed values become <NA> so they can be filtered
    or flagged rather than silently joined incorrectly.
    """
    def _clean(val):
        if pd.isna(val):
            return pd.NA
        digits = re.sub(r"\D", "", str(val))
        if not digits:
            return pd.NA
        digits = digits[-5:].zfill(5)
        return digits

    return series.apply(_clean)


def drop_duplicate_rows(df: pd.DataFrame, subset: list[str] | None = None) -> pd.DataFrame:
    """Drop exact duplicate rows (or duplicates on a subset of columns)."""
    before = len(df)
    df = df.drop_duplicates(subset=subset, keep="first")
    removed = before - len(df)
    if removed:
        logger.info("Removed %s duplicate rows (subset=%s)", removed, subset)
    return df


def fill_missing_text(df: pd.DataFrame, columns: list[str], placeholder: str = "Unknown") -> pd.DataFrame:
    """Fill missing values in the given text columns with a placeholder."""
    df = df.copy()
    for col in columns:
        if col in df.columns:
            df[col] = df[col].fillna(placeholder)
            df[col] = df[col].replace(r"^\s*$", placeholder, regex=True)
    return df


def validate_required_columns(df: pd.DataFrame, required: list[str], source_label: str) -> list[str]:
    """
    Check that required columns exist after normalization.

    Returns a list of missing column names (empty list = all present).
    Logs a warning for any that are missing so silent data-quality issues
    surface immediately instead of causing downstream KeyErrors.
    """
    missing = [c for c in required if c not in df.columns]
    if missing:
        logger.warning("%s is missing expected columns: %s", source_label, missing)
    return missing
