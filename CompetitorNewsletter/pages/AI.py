"""
pages/AI.py
=============
AI Risk Prediction page.

CRITICAL BUSINESS RULE (enforced here AND at the data layer in
modules/recall_matching.py -> split_recalled_vs_not):
    Products that ALREADY have a recall are NEVER sent to the LLM.
    Only products with NO existing recall are candidates for prediction.

Performance notes:
- Results are cached in st.session_state per (product_code, brand_name)
  key so re-visiting this page, or re-running for the same OU, does NOT
  re-call the LLM for products already scored in this session
  ("Avoid repeated API calls" requirement).
- Users explicitly trigger scoring via a button (rather than auto-running
  on page load) so the page loads instantly and API cost/latency is only
  incurred when requested.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

import config
from app import ensure_data_loaded, render_sidebar_status
from modules import analytics
from modules.llm_client import generate_risk_assessment, test_connection
from modules.prompt import build_risk_prediction_prompt
from modules.recall_matching import classify_recall_status, split_recalled_vs_not

st.set_page_config(page_title="AI Risk Prediction", page_icon="🤖", layout="wide")

st.title("🤖 AI Risk Prediction")
st.caption(
    "Predicts likelihood of a future recall for products with NO existing "
    "recall on file. Products already recalled are automatically excluded."
)

data = ensure_data_loaded()
analytics.log_event(event_type="page_view", page="AI")
render_sidebar_status(data)

ae = data["ae_master"]
recall = data["recall_master"]

if ae.empty:
    st.error("No adverse event data available.")
    st.stop()

# --- LLM connectivity status -------------------------------------------------
with st.expander("🔌 GPT Gateway Connection Status", expanded=not bool(config.BASE_URL and config.API_KEY)):
    if not config.BASE_URL or not config.API_KEY:
        st.warning(
            "BASE_URL and API_KEY are not yet set in config.py. "
            "Paste your credentials there, then reload this page."
        )
    else:
        if st.button("Test Connection"):
            ok, message = test_connection()
            (st.success if ok else st.error)(message)

ae_status = classify_recall_status(ae, recall)
already_recalled, not_recalled = split_recalled_vs_not(ae_status)

st.info(
    f"{len(already_recalled):,} complaint record(s) excluded (already recalled). "
    f"{len(not_recalled):,} complaint record(s) eligible for AI Risk Prediction."
)

if not_recalled.empty:
    st.success("Every product in the current dataset already has a recall on file - nothing to predict.")
    st.stop()

group_cols = ["product_code", "brand_name"]
groups = not_recalled.groupby(group_cols)
group_summary = (
    not_recalled.groupby(group_cols).size().reset_index(name="complaint_count")
    .sort_values("complaint_count", ascending=False)
)

st.markdown("## Select Products to Analyze")
max_selectable = min(20, len(group_summary))
n_to_run = st.slider(
    "Number of highest-volume, not-yet-recalled products to analyze",
    min_value=1, max_value=max(1, max_selectable), value=min(5, max_selectable),
)
top_groups = group_summary.head(n_to_run)
st.dataframe(top_groups, use_container_width=True)

if "ai_results" not in st.session_state:
    st.session_state["ai_results"] = {}  # key: (product_code, brand_name) -> LLMResult

run_clicked = st.button("▶ Run AI Risk Prediction", type="primary", disabled=not (config.BASE_URL and config.API_KEY))
if not (config.BASE_URL and config.API_KEY):
    st.caption("Button disabled until BASE_URL and API_KEY are set in config.py.")

if run_clicked:
    progress = st.progress(0.0, text="Starting AI Risk Prediction...")
    total = len(top_groups)
    for i, (_, row) in enumerate(top_groups.iterrows(), start=1):
        key = (row["product_code"], row["brand_name"])
        if key in st.session_state["ai_results"]:
            progress.progress(i / total, text=f"Skipping cached result for {row['brand_name']}...")
            continue

        group_df = groups.get_group(key) if key in groups.groups else pd.DataFrame()
        if group_df.empty:
            continue

        system_prompt, user_prompt = build_risk_prediction_prompt(group_df)
        result = generate_risk_assessment(system_prompt, user_prompt)
        st.session_state["ai_results"][key] = result
        progress.progress(i / total, text=f"Scored {row['brand_name']} ({row['product_code']})")

    progress.progress(1.0, text="Done.")
    analytics.log_event(event_type="ai_batch_run", detail=f"{total} products scored")

# --- Results display ---------------------------------------------------------
if st.session_state["ai_results"]:
    st.markdown("## Results")
    risk_color = {"High": "🔴", "Medium": "🟠", "Low": "🟢"}

    for key, result in st.session_state["ai_results"].items():
        product_code, brand_name = key
        icon = risk_color.get(result.risk_level, "⚪")
        with st.expander(f"{icon} {brand_name} ({product_code}) — Risk: {result.risk_level}", expanded=False):
            if not result.success:
                st.error(f"Prediction failed: {result.error_message}")
                continue
            c1, c2 = st.columns(2)
            c1.metric("Risk Level", result.risk_level)
            c1.metric("Likelihood of Recall", f"{result.likelihood_of_recall}%" if result.likelihood_of_recall is not None else "N/A")
            c2.metric("Confidence Score", f"{result.confidence_score}%" if result.confidence_score is not None else "N/A")
            st.write("**Reasoning:**", result.reasoning)
            st.write("**Potential Root Cause:**", result.potential_root_cause)
            if result.recommended_actions:
                st.write("**Recommended Actions:**")
                for action in result.recommended_actions:
                    st.write(f"- {action}")

    if st.button("Clear cached AI results"):
        st.session_state["ai_results"] = {}
        st.rerun()
