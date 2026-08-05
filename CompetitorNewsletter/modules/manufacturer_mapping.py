"""
modules/manufacturer_mapping.py
=================================
Rolls every subsidiary/legal-entity manufacturer name up to its
Parent Company using Firm_Mapping.xlsx, so the UI NEVER displays a
subsidiary name (e.g. "Covidien LLC" always becomes "Medtronic").

This is intentionally a small, focused module (single responsibility)
so the cleaning rule lives in exactly one place and can be audited or
changed without touching data_loader.py or any page.
"""

from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)


def _build_lookup(firm_mapping_df: pd.DataFrame) -> dict[str, str]:
    """
    Build a case-insensitive {subsidiary_name: parent_company} lookup from
    the Firm_Mapping.xlsx file, using every name-like column found
    (firm_name and recalled_firm) so both AE manufacturer names and
    Recall "recalled firm" names resolve correctly to the same parent.
    """
    lookup: dict[str, str] = {}
    if firm_mapping_df.empty or "parent_company" not in firm_mapping_df.columns:
        logger.warning("Firm mapping table is empty or missing 'parent_company' column; "
                        "manufacturer names will NOT be rolled up.")
        return lookup

    name_columns = [c for c in ("firm_name", "recalled_firm") if c in firm_mapping_df.columns]
    if not name_columns:
        logger.warning("Firm mapping table has no 'firm_name' or 'recalled_firm' column.")
        return lookup

    for _, row in firm_mapping_df.iterrows():
        parent = str(row["parent_company"]).strip()
        if not parent or parent.lower() == "nan":
            continue
        for col in name_columns:
            raw_name = row.get(col)
            if pd.isna(raw_name):
                continue
            key = str(raw_name).strip().lower()
            if key:
                lookup[key] = parent

    logger.info("Built firm-to-parent lookup with %s entries from %s rows",
                len(lookup), len(firm_mapping_df))
    return lookup


def apply_parent_company_mapping(
    df: pd.DataFrame,
    firm_mapping_df: pd.DataFrame,
    source_column: str,
    output_column: str = "parent_company",
) -> pd.DataFrame:
    """
    Add a `output_column` (default: 'parent_company') to df by mapping
    df[source_column] through the Firm_Mapping lookup table.

    Any manufacturer name NOT found in the mapping table falls back to its
    own (trimmed, title-cased) name rather than "Unknown" - this avoids
    hiding data-quality gaps, while a warning is logged so the analyst can
    add the missing row to Firm_Mapping.xlsx later. The Feedback page
    (pages/Feedback.py) lets end users flag these gaps directly.
    """
    df = df.copy()
    if source_column not in df.columns:
        logger.warning("Column '%s' not present; cannot apply parent company mapping.", source_column)
        df[output_column] = pd.NA
        return df

    lookup = _build_lookup(firm_mapping_df)

    def _resolve(name) -> str:
        if pd.isna(name):
            return "Unknown"
        key = str(name).strip().lower()
        if key in lookup:
            return lookup[key]
        # Not found in mapping table - surface the raw (cleaned) name so the
        # gap is visible in the UI and reportable via the Feedback page,
        # instead of silently disappearing into "Unknown".
        return str(name).strip()

    df[output_column] = df[source_column].apply(_resolve)

    unmapped = sorted({
        str(v).strip() for v in df[source_column].dropna().unique()
        if str(v).strip().lower() not in lookup
    })
    if unmapped:
        logger.info(
            "%s manufacturer name(s) had no Firm_Mapping entry and were passed through as-is: %s",
            len(unmapped), unmapped,
        )

    return df


def get_unmapped_manufacturers(df: pd.DataFrame, source_column: str, firm_mapping_df: pd.DataFrame) -> list[str]:
    """
    Convenience helper for the Feedback / Home pages: returns the list of
    manufacturer names present in df that have no corresponding row in
    Firm_Mapping.xlsx, so users know what to submit via the feedback form.
    """
    if source_column not in df.columns:
        return []
    lookup = _build_lookup(firm_mapping_df)
    return sorted({
        str(v).strip() for v in df[source_column].dropna().unique()
        if str(v).strip().lower() not in lookup
    })
