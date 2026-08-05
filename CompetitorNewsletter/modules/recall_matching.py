"""
modules/recall_matching.py
============================
Determines, for every product/event in the AE dataset, whether it has
ALREADY been recalled (by joining on the 5-digit Event ID against the
merged recall dataset), and computes emerging-issue signals.

This module is the single source of truth for the rule that later
gates AI Risk Prediction:

    "If a product already has a recall, DO NOT send it to the LLM."

Both pages/Recall.py and pages/AI.py must import `classify_recall_status`
from here rather than re-implementing the join, so the rule can never
drift between pages.
"""

from __future__ import annotations

import logging

import pandas as pd

from config import (
    EMERGING_ISSUE_GROWTH_RATE_THRESHOLD,
    EMERGING_ISSUE_LOOKBACK_MONTHS,
    EMERGING_ISSUE_MIN_COMPLAINTS,
)

logger = logging.getLogger(__name__)


def classify_recall_status(ae_df: pd.DataFrame, recall_df: pd.DataFrame) -> pd.DataFrame:
    """
    Add an `is_recalled` boolean and `recall_category` column to a copy of
    ae_df, based on whether each row's event_id appears in recall_df.

    Returns
    -------
    pd.DataFrame
        Copy of ae_df with two new columns: is_recalled (bool),
        recall_category (str or NA if not recalled).
    """
    df = ae_df.copy()

    if "event_id" not in df.columns:
        logger.warning("AE data has no 'event_id' column; cannot determine recall status.")
        df["is_recalled"] = False
        df["recall_category"] = pd.NA
        return df

    if recall_df.empty or "event_id" not in recall_df.columns:
        logger.warning("Recall data is empty or has no 'event_id' column; "
                        "treating all products as NOT recalled.")
        df["is_recalled"] = False
        df["recall_category"] = pd.NA
        return df

    recalled_ids = set(recall_df["event_id"].dropna().unique())
    # Map event_id -> a comma-joined list of recall categories (a product
    # could theoretically appear in more than one recall sheet/category).
    category_map = (
        recall_df.dropna(subset=["event_id"])
        .groupby("event_id")["recall_category"]
        .apply(lambda s: ", ".join(sorted(set(s.dropna().astype(str)))))
        .to_dict()
    ) if "recall_category" in recall_df.columns else {}

    df["is_recalled"] = df["event_id"].isin(recalled_ids)
    df["recall_category"] = df["event_id"].map(category_map)

    n_recalled = int(df["is_recalled"].sum())
    logger.info("Recall matching complete: %s of %s AE rows matched to an existing recall",
                n_recalled, len(df))
    return df


def split_recalled_vs_not(ae_with_status: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Split an AE dataframe (already run through classify_recall_status) into
    (already_recalled_df, not_recalled_df). Used by pages/Recall.py for the
    "Already Recalled / Not Recalled / Emerging Candidates" comparison, and
    by pages/AI.py to enforce the "never predict already-recalled products"
    rule.
    """
    if "is_recalled" not in ae_with_status.columns:
        raise ValueError("DataFrame must be run through classify_recall_status() first.")
    already_recalled = ae_with_status[ae_with_status["is_recalled"]].copy()
    not_recalled = ae_with_status[~ae_with_status["is_recalled"]].copy()
    return already_recalled, not_recalled


def compute_emerging_issues(
    not_recalled_df: pd.DataFrame,
    group_columns: list[str] | None = None,
) -> pd.DataFrame:
    """
    Identify emerging issues among products that have NO existing recall.

    A product/brand grouping is flagged as an "emerging issue" candidate
    when, over the trailing EMERGING_ISSUE_LOOKBACK_MONTHS months, it shows:
      - at least EMERGING_ISSUE_MIN_COMPLAINTS total complaints, AND
      - month-over-month growth rate >= EMERGING_ISSUE_GROWTH_RATE_THRESHOLD,
        AND/OR complaints reported by more than one manufacturer (a signal
        that a shared component/design issue may be spreading), AND/OR
        any high-severity event type (Death/Injury) present.

    Returns a DataFrame with one row per group and diagnostic columns
    explaining WHY it was flagged, so the Emerging Issues page can show
    transparent reasoning rather than a black-box flag.
    """
    if group_columns is None:
        group_columns = ["product_code", "brand_name"]

    missing = [c for c in group_columns + ["report_month_date", "manufacturer", "event_type"] if c not in not_recalled_df.columns]
    if missing:
        logger.warning("compute_emerging_issues: missing columns %s, returning empty result.", missing)
        return pd.DataFrame()

    if not_recalled_df.empty:
        return pd.DataFrame()

    cutoff = not_recalled_df["report_month_date"].max() - pd.DateOffset(months=EMERGING_ISSUE_LOOKBACK_MONTHS - 1)
    recent = not_recalled_df[not_recalled_df["report_month_date"] >= cutoff]

    if recent.empty:
        return pd.DataFrame()

    results = []
    for keys, group in recent.groupby(group_columns):
        total_complaints = len(group)
        if total_complaints < EMERGING_ISSUE_MIN_COMPLAINTS:
            continue

        monthly_counts = group.groupby("report_month_date").size().sort_index()
        growth_rate = 0.0
        if len(monthly_counts) >= 2 and monthly_counts.iloc[0] > 0:
            growth_rate = (monthly_counts.iloc[-1] - monthly_counts.iloc[0]) / monthly_counts.iloc[0]

        n_manufacturers = group["manufacturer"].nunique()
        high_severity_types = {"death", "injury"}
        has_high_severity = group["event_type"].astype(str).str.lower().isin(high_severity_types).any()

        is_emerging = (
            growth_rate >= EMERGING_ISSUE_GROWTH_RATE_THRESHOLD
            or n_manufacturers > 1
            or has_high_severity
        )
        if not is_emerging:
            continue

        row = dict(zip(group_columns, keys if isinstance(keys, tuple) else (keys,)))
        row.update({
            "total_complaints": total_complaints,
            "growth_rate": round(growth_rate, 3),
            "manufacturer_count": n_manufacturers,
            "has_high_severity_event": bool(has_high_severity),
            "lookback_months": EMERGING_ISSUE_LOOKBACK_MONTHS,
        })
        results.append(row)

    result_df = pd.DataFrame(results)
    if not result_df.empty:
        result_df = result_df.sort_values(
            by=["has_high_severity_event", "growth_rate", "total_complaints"],
            ascending=[False, False, False],
        ).reset_index(drop=True)

    logger.info("Emerging issue scan: %s candidate group(s) flagged out of %s groups examined",
                len(result_df), recent.groupby(group_columns).ngroups)
    return result_df
