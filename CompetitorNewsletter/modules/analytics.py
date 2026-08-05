"""
modules/analytics.py
======================
Tracks application usage: page visits, time spent, and - most importantly
for this project - whether a given Operating Unit VP actually OPENED
their monthly newsletter. Backed by a simple append-only CSV
(usage/usage_logs.csv), which is easy to open in Excel and is sufficient
for a monthly-cadence internal tool (no need for a database server).

Every function here is defensive: if the CSV is locked, missing, or
malformed, we log and continue rather than crashing the Streamlit app.
"""

from __future__ import annotations

import csv
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd

import config

logger = logging.getLogger(__name__)

USAGE_COLUMNS = ["timestamp", "event_type", "operating_unit", "page", "seconds_spent", "detail"]


def _ensure_log_file(path: Path) -> None:
    if not path.exists():
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(USAGE_COLUMNS)
        logger.info("Created new usage log file at %s", path)


def log_event(
    event_type: str,
    operating_unit: str = "",
    page: str = "",
    seconds_spent: float | None = None,
    detail: str = "",
) -> None:
    """
    Append one usage event to usage_logs.csv.

    event_type examples: "page_view", "newsletter_open", "session_end".
    Called from app.py (page navigation) and pages/Newsletter.py
    (newsletter open tracking, e.g. when a VP clicks "View Full
    Newsletter" from the email placeholder).
    """
    _ensure_log_file(config.USAGE_LOG_FILE)
    try:
        with open(config.USAGE_LOG_FILE, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now().isoformat(timespec="seconds"),
                event_type,
                operating_unit,
                page,
                f"{seconds_spent:.1f}" if seconds_spent is not None else "",
                detail,
            ])
    except OSError as exc:
        logger.error("Failed to write usage log entry: %s", exc)


def load_usage_log() -> pd.DataFrame:
    """Load the full usage log as a DataFrame (for the Home page dashboard)."""
    _ensure_log_file(config.USAGE_LOG_FILE)
    try:
        df = pd.read_csv(config.USAGE_LOG_FILE)
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        return df
    except (pd.errors.EmptyDataError, OSError) as exc:
        logger.warning("Could not read usage log: %s", exc)
        return pd.DataFrame(columns=USAGE_COLUMNS)


def get_newsletter_open_summary() -> pd.DataFrame:
    """
    Summarize newsletter opens per Operating Unit: total opens and most
    recent open timestamp. Used on the Home page and could be exported
    for compliance/engagement reporting.
    """
    df = load_usage_log()
    opens = df[df["event_type"] == "newsletter_open"]
    if opens.empty:
        return pd.DataFrame(columns=["operating_unit", "total_opens", "last_opened"])

    summary = (
        opens.groupby("operating_unit")
        .agg(total_opens=("event_type", "count"), last_opened=("timestamp", "max"))
        .reset_index()
        .sort_values("last_opened", ascending=False)
    )
    return summary


def log_feedback(entry: dict) -> None:
    """
    Append one feedback submission (Missing Product/Manufacturer/etc.) to
    usage/feedback_log.csv. Called from pages/Feedback.py.
    """
    path = config.FEEDBACK_LOG_FILE
    is_new = not path.exists()
    fieldnames = [
        "timestamp", "missing_product", "missing_manufacturer",
        "missing_parent_company", "missing_product_code",
        "operating_unit", "comments",
    ]
    try:
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if is_new:
                writer.writeheader()
            entry = {**{k: "" for k in fieldnames}, **entry}
            entry["timestamp"] = datetime.now().isoformat(timespec="seconds")
            writer.writerow(entry)
        logger.info("Feedback submission logged to %s", path)
    except OSError as exc:
        logger.error("Failed to write feedback submission: %s", exc)


def load_feedback_log() -> pd.DataFrame:
    """Load all feedback submissions (could be surfaced on an admin view later)."""
    if not config.FEEDBACK_LOG_FILE.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(config.FEEDBACK_LOG_FILE)
    except (pd.errors.EmptyDataError, OSError):
        return pd.DataFrame()
