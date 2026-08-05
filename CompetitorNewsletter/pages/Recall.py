"""
pages/Recall.py
==================
Recall Analysis page: compares complaints vs existing recalls and
categorizes products into Already Recalled / Not Recalled / Potential
Emerging Recall Candidates.
"""

from __future__ import annotations

import streamlit as st

from app import ensure_data_loaded, render_sidebar_status
from modules import analytics
from modules.recall_matching import classify_recall_status, compute_emerging_issues, split_recalled_vs_not

st.set_page_config(page_title="Recall Analysis", page_icon="🛑", layout="wide")

st.title("🛑 Recall Analysis")
data = ensure_data_loaded()
analytics.log_event(event_type="page_view", page="Recall")
render_sidebar_status(data)

ae = data["ae_master"]
recall = data["recall_master"]

if ae.empty:
    st.error("No adverse event data available.")
    st.stop()
if recall.empty:
    st.warning("No recall data loaded - all products will show as 'Not Recalled'.")

ae_status = classify_recall_status(ae, recall)
already_recalled, not_recalled = split_recalled_vs_not(ae_status)
emerging_candidates = compute_emerging_issues(not_recalled)

col1, col2, col3 = st.columns(3)
col1.metric("Already Recalled (complaint rows)", f"{len(already_recalled):,}")
col2.metric("Not Recalled (complaint rows)", f"{len(not_recalled):,}")
col3.metric("Potential Emerging Recall Candidates", f"{len(emerging_candidates):,}")

tab1, tab2, tab3 = st.tabs(["✅ Already Recalled", "⬜ Not Recalled", "⚠️ Emerging Recall Candidates"])

with tab1:
    st.write(
        "Complaint records whose Event ID matches an existing recall record "
        "(joined on the 5-digit Event ID across all auto-detected recall sheets)."
    )
    display_cols = [c for c in [
        "event_id", "parent_company", "brand_name", "product_code",
        "device_name", "event_type", "report_month", "recall_category",
    ] if c in already_recalled.columns]
    st.dataframe(already_recalled[display_cols], use_container_width=True)

with tab2:
    st.write("Complaint records with NO matching recall record. These are eligible for AI Risk Prediction.")
    display_cols = [c for c in [
        "event_id", "parent_company", "brand_name", "product_code",
        "device_name", "event_type", "report_month",
    ] if c in not_recalled.columns]
    st.dataframe(not_recalled[display_cols], use_container_width=True)
    st.info("Go to the **AI Risk Prediction** page to run future-recall likelihood analysis on these products.")

with tab3:
    st.write(
        "Not-yet-recalled product/brand groupings showing early warning signals "
        "(rapid growth, multiple manufacturers, or high-severity events)."
    )
    if emerging_candidates.empty:
        st.success("No emerging recall candidates currently flagged.")
    else:
        st.dataframe(emerging_candidates, use_container_width=True)
