"""
pages/Emerging.py
====================
Emerging Issues page: products with increasing complaint frequency, high
severity, multiple manufacturers, rapid growth, and other potential
recall indicators - among products that are NOT already recalled.
"""

from __future__ import annotations

import plotly.express as px
import streamlit as st

import config
from app import ensure_data_loaded, render_sidebar_status
from modules import analytics
from modules.recall_matching import classify_recall_status, compute_emerging_issues, split_recalled_vs_not

st.set_page_config(page_title="Emerging Issues", page_icon="🚨", layout="wide")

st.title("🚨 Emerging Issues")
st.caption(
    f"Flags products with no existing recall showing rapid complaint growth "
    f"(≥{config.EMERGING_ISSUE_GROWTH_RATE_THRESHOLD:.0%} over "
    f"{config.EMERGING_ISSUE_LOOKBACK_MONTHS} months), multiple reporting "
    f"manufacturers, or high-severity events (Death/Injury)."
)

data = ensure_data_loaded()
analytics.log_event(event_type="page_view", page="Emerging")
render_sidebar_status(data)

ae = data["ae_master"]
recall = data["recall_master"]

if ae.empty:
    st.error("No adverse event data available.")
    st.stop()

ae_status = classify_recall_status(ae, recall)
already_recalled, not_recalled = split_recalled_vs_not(ae_status)

emerging = compute_emerging_issues(not_recalled)

if emerging.empty:
    st.success("No emerging issues currently flagged with the configured thresholds.")
    st.info(
        "Thresholds are configurable in config.py: "
        "EMERGING_ISSUE_MIN_COMPLAINTS, EMERGING_ISSUE_GROWTH_RATE_THRESHOLD, "
        "EMERGING_ISSUE_LOOKBACK_MONTHS."
    )
    st.stop()

st.markdown(f"## {len(emerging)} Emerging Issue(s) Flagged")
st.dataframe(emerging, use_container_width=True)

st.markdown("## Why These Were Flagged")
for _, row in emerging.iterrows():
    reasons = []
    if row["growth_rate"] >= config.EMERGING_ISSUE_GROWTH_RATE_THRESHOLD:
        reasons.append(f"complaint growth of {row['growth_rate']:.0%} over the lookback window")
    if row["manufacturer_count"] > 1:
        reasons.append(f"reported across {int(row['manufacturer_count'])} different manufacturers")
    if row["has_high_severity_event"]:
        reasons.append("includes at least one Death/Injury event")

    label = row.get("brand_name", "Unknown Brand")
    pcode = row.get("product_code", "Unknown")
    with st.expander(f"{label} (Product Code: {pcode}) — {int(row['total_complaints'])} complaints"):
        st.write("**Flag reasons:** " + "; ".join(reasons))
        st.write(f"**Total complaints (lookback window):** {int(row['total_complaints'])}")
        st.write(f"**Growth rate:** {row['growth_rate']:.0%}")
        st.write(f"**Distinct manufacturers involved:** {int(row['manufacturer_count'])}")

st.markdown("## Complaint Volume Trend for Flagged Products")
flagged_products = list(zip(emerging.get("product_code", []), emerging.get("brand_name", [])))
trend_rows = not_recalled[
    not_recalled.apply(lambda r: (r.get("product_code"), r.get("brand_name")) in flagged_products, axis=1)
]
if not trend_rows.empty:
    trend = trend_rows.groupby(["report_month_date", "brand_name"]).size().reset_index(name="Count")
    fig = px.line(trend, x="report_month_date", y="Count", color="brand_name", markers=True)
    st.plotly_chart(fig, use_container_width=True)
