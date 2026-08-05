"""
modules/newsletter_generator.py
=================================
Assembles the data (NOT the HTML/UI - that's pages/Newsletter.py's job)
needed to render one Operating Unit's monthly newsletter: executive
summary numbers, top issues, emerging issues, at-risk products,
manufacturer trends, and complaint statistics.

Keeping "what data goes in the newsletter" separate from "how it's drawn
on screen" means the same content model can later feed the email
placeholder (modules/email_sender.py) or a PDF export without duplicating
logic.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import pandas as pd

from modules.recall_matching import classify_recall_status, compute_emerging_issues, split_recalled_vs_not

logger = logging.getLogger(__name__)


@dataclass
class NewsletterContent:
    """Everything pages/Newsletter.py needs to render one OU's newsletter."""
    operating_unit: str
    reporting_month: str
    total_complaints: int
    total_manufacturers: int
    total_recalls: int
    top_manufacturers: pd.DataFrame
    monthly_trend: pd.DataFrame
    emerging_issues: pd.DataFrame
    at_risk_products: pd.DataFrame  # not-yet-recalled, will be joined with AI results by pages/AI.py
    already_recalled: pd.DataFrame
    key_takeaways: list[str] = field(default_factory=list)


def build_newsletter_content(
    ae_df: pd.DataFrame,
    recall_df: pd.DataFrame,
    operating_unit: str,
) -> NewsletterContent:
    """
    Build a NewsletterContent object scoped to a single Operating Unit.

    Assumes ae_df already has 'operating_unit' and 'parent_company' columns
    applied (via manufacturer_mapping + product-code-to-OU mapping, done in
    app.py's shared data-prep step before any page uses the data).
    """
    ou_df = ae_df[ae_df.get("operating_unit", pd.Series(dtype=str)) == operating_unit].copy()

    if ou_df.empty:
        logger.warning("No AE data found for Operating Unit '%s'", operating_unit)

    ou_df = classify_recall_status(ou_df, recall_df)
    already_recalled, not_recalled = split_recalled_vs_not(ou_df)

    top_manufacturers = (
        ou_df.groupby("parent_company").size().reset_index(name="complaint_count")
        .sort_values("complaint_count", ascending=False)
        if "parent_company" in ou_df.columns else pd.DataFrame()
    )

    monthly_trend = (
        ou_df.groupby("report_month_date").size().reset_index(name="complaint_count")
        .sort_values("report_month_date")
        if "report_month_date" in ou_df.columns else pd.DataFrame()
    )

    emerging = compute_emerging_issues(not_recalled)

    latest_month = ou_df["report_month"].iloc[-1] if "report_month" in ou_df.columns and not ou_df.empty else "N/A"

    takeaways = _build_key_takeaways(ou_df, top_manufacturers, emerging, already_recalled)

    return NewsletterContent(
        operating_unit=operating_unit,
        reporting_month=latest_month,
        total_complaints=len(ou_df),
        total_manufacturers=ou_df["parent_company"].nunique() if "parent_company" in ou_df.columns else 0,
        total_recalls=len(already_recalled),
        top_manufacturers=top_manufacturers,
        monthly_trend=monthly_trend,
        emerging_issues=emerging,
        at_risk_products=not_recalled,
        already_recalled=already_recalled,
        key_takeaways=takeaways,
    )


def _build_key_takeaways(
    ou_df: pd.DataFrame,
    top_manufacturers: pd.DataFrame,
    emerging: pd.DataFrame,
    already_recalled: pd.DataFrame,
) -> list[str]:
    """Generate plain-English bullet takeaways from the computed aggregates."""
    takeaways: list[str] = []

    if not top_manufacturers.empty:
        leader = top_manufacturers.iloc[0]
        takeaways.append(
            f"{leader['parent_company']} had the highest complaint volume this period "
            f"({int(leader['complaint_count'])} complaints)."
        )

    if not emerging.empty:
        takeaways.append(
            f"{len(emerging)} product/brand grouping(s) flagged as emerging issues - "
            "review the Emerging Issues page for details."
        )
    else:
        takeaways.append("No new emerging issues were flagged this period.")

    if not already_recalled.empty:
        takeaways.append(
            f"{len(already_recalled)} complaint(s) in this OU correspond to products with "
            "an existing FDA recall on file."
        )

    if ou_df.empty:
        takeaways.append("No adverse event data was found for this Operating Unit in the current dataset.")

    return takeaways
