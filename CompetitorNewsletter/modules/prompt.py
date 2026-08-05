"""
modules/prompt.py
===================
Builds the reusable prompt sent to the company's internal GPT model for
AI Risk Prediction. Kept in its own file (separate from llm_client.py) so
the prompt WORDING can be tuned by a non-engineer later without touching
any networking code.

The prompt asks the model to return STRICT JSON so llm_client.py can
parse it reliably (see structured-output guidance).
"""

from __future__ import annotations

import json

import pandas as pd

SYSTEM_PROMPT = (
    "You are a medical device regulatory and quality risk analyst. "
    "You review adverse event complaint summaries for products that have "
    "NOT yet been recalled and assess the likelihood of a future recall. "
    "You must respond with ONLY a single valid JSON object and nothing else "
    "- no markdown code fences, no preamble, no explanation outside the JSON."
)

# The exact JSON schema the model must return. Keeping this as a constant
# means both the prompt text and the parser in llm_client.py can reference
# the same field names, preventing drift between what we ask for and what
# we parse.
RESPONSE_SCHEMA_EXAMPLE = {
    "risk_level": "High | Medium | Low",
    "likelihood_of_recall": "0-100 (integer percentage)",
    "reasoning": "2-4 sentence explanation grounded in the data provided",
    "potential_root_cause": "short phrase, e.g. 'battery thermal failure'",
    "confidence_score": "0-100 (integer, model's confidence in this assessment)",
    "recommended_actions": ["short actionable bullet", "short actionable bullet"],
}


def _summarize_group(group: pd.DataFrame) -> dict:
    """
    Reduce a DataFrame of complaint rows for one product/brand grouping
    into the compact summary fields the prompt needs. Keeping this
    separate from build_risk_prediction_prompt() makes it easy to unit
    test the summarization logic on its own.
    """
    monthly_counts = (
        group.groupby("report_month")["event_id"].count().to_dict()
        if "report_month" in group.columns else {}
    )
    severity_breakdown = (
        group["event_type"].value_counts().to_dict()
        if "event_type" in group.columns else {}
    )
    return {
        "manufacturer": group["parent_company"].iloc[0] if "parent_company" in group.columns
                        else group.get("manufacturer", pd.Series(["Unknown"])).iloc[0],
        "brand_name": group["brand_name"].iloc[0] if "brand_name" in group.columns else "Unknown",
        "product_code": group["product_code"].iloc[0] if "product_code" in group.columns else "Unknown",
        "operating_unit": group["operating_unit"].iloc[0] if "operating_unit" in group.columns else "Unknown",
        "total_complaints": int(len(group)),
        "monthly_complaint_counts": monthly_counts,
        "severity_breakdown": severity_breakdown,
        "known_existing_recalls": "None (this product has no matching recall record)",
    }


def build_risk_prediction_prompt(group: pd.DataFrame) -> tuple[str, str]:
    """
    Build the (system_prompt, user_prompt) pair for one product/brand
    grouping's AI Risk Prediction call.

    IMPORTANT: Caller is responsible for ensuring `group` only contains
    rows for products with NO existing recall (see modules/recall_matching.py
    -> split_recalled_vs_not). This function does not re-check that rule;
    it trusts the caller because the rule is enforced once, centrally, in
    recall_matching.py.
    """
    summary = _summarize_group(group)

    user_prompt = f"""Analyze the following medical device complaint summary and
assess the likelihood that this product will be subject to a future FDA recall.

COMPLAINT SUMMARY (JSON):
{json.dumps(summary, indent=2, default=str)}

Respond with ONLY a JSON object matching exactly this shape (no extra keys,
no markdown fences):
{json.dumps(RESPONSE_SCHEMA_EXAMPLE, indent=2)}
"""
    return SYSTEM_PROMPT, user_prompt
