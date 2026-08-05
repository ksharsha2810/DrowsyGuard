"""
pages/Competitor.py
=====================
Competitor Landscape dashboard: top manufacturers, complaint/monthly
trends, device categories, brand trends, failure trends, patient impact,
product code trends, and manufacturer comparison - all filterable.
"""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from app import ensure_data_loaded, render_sidebar_status
from modules import analytics

st.set_page_config(page_title="Competitor Landscape", page_icon="📈", layout="wide")

st.title("📈 Competitor Landscape")
data = ensure_data_loaded()
analytics.log_event(event_type="page_view", page="Competitor")
render_sidebar_status(data)

ae = data["ae_master"]
if ae.empty:
    st.error("No adverse event data available. Add ae_YYYYMM.xlsx files to data/ae/ and refresh.")
    st.stop()

# ---------------------------------------------------------------------------
# Filters (sidebar) - every filter required by the spec
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### Filters")

    def _multiselect(label, col):
        options = sorted(ae[col].dropna().unique().tolist()) if col in ae.columns else []
        return st.multiselect(label, options, default=[])

    f_manufacturer = _multiselect("Manufacturer (Parent Company)", "parent_company")
    f_brand = _multiselect("Brand", "brand_name")
    f_ou = _multiselect("Operating Unit", "operating_unit")
    f_pcode = _multiselect("Product Code", "product_code")
    f_month = _multiselect("Report Month", "report_month")
    f_event_type = _multiselect("Event Type", "event_type")

filtered = ae.copy()
for col, selected in [
    ("parent_company", f_manufacturer),
    ("brand_name", f_brand),
    ("operating_unit", f_ou),
    ("product_code", f_pcode),
    ("report_month", f_month),
    ("event_type", f_event_type),
]:
    if selected:
        filtered = filtered[filtered[col].isin(selected)]

st.caption(f"Showing {len(filtered):,} of {len(ae):,} total AE records after filters.")

if filtered.empty:
    st.warning("No records match the selected filters.")
    st.stop()

# ---------------------------------------------------------------------------
# Top manufacturers
# ---------------------------------------------------------------------------
st.markdown("## Top Manufacturers")
top_mfg = filtered["parent_company"].value_counts().reset_index()
top_mfg.columns = ["Parent Company", "Complaint Count"]
c1, c2 = st.columns([1, 1])
with c1:
    st.dataframe(top_mfg, use_container_width=True, height=350)
with c2:
    fig = px.bar(top_mfg.head(10), x="Complaint Count", y="Parent Company", orientation="h")
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Monthly trend
# ---------------------------------------------------------------------------
st.markdown("## Monthly Complaint Trend")
monthly = filtered.groupby("report_month_date").size().reset_index(name="Complaint Count")
monthly = monthly.sort_values("report_month_date")
fig = px.line(monthly, x="report_month_date", y="Complaint Count", markers=True)
st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Device categories & brand trends
# ---------------------------------------------------------------------------
col_a, col_b = st.columns(2)
with col_a:
    st.markdown("## Device Categories")
    if "device_name" in filtered.columns:
        device_counts = filtered["device_name"].value_counts().reset_index()
        device_counts.columns = ["Device Name", "Count"]
        fig = px.pie(device_counts.head(10), names="Device Name", values="Count")
        st.plotly_chart(fig, use_container_width=True)

with col_b:
    st.markdown("## Brand Trends")
    if "brand_name" in filtered.columns:
        brand_trend = filtered.groupby(["report_month_date", "brand_name"]).size().reset_index(name="Count")
        top_brands = filtered["brand_name"].value_counts().head(5).index.tolist()
        brand_trend = brand_trend[brand_trend["brand_name"].isin(top_brands)]
        fig = px.line(brand_trend, x="report_month_date", y="Count", color="brand_name", markers=True)
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Failure / event type trends & patient impact
# ---------------------------------------------------------------------------
col_c, col_d = st.columns(2)
with col_c:
    st.markdown("## Failure / Event Type Trends")
    if "event_type" in filtered.columns:
        et = filtered.groupby(["report_month_date", "event_type"]).size().reset_index(name="Count")
        fig = px.bar(et, x="report_month_date", y="Count", color="event_type")
        st.plotly_chart(fig, use_container_width=True)

with col_d:
    st.markdown("## Patient Impact (Severity Mix)")
    if "event_type" in filtered.columns:
        severity = filtered["event_type"].value_counts().reset_index()
        severity.columns = ["Event Type", "Count"]
        fig = px.pie(severity, names="Event Type", values="Count", hole=0.4)
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Product code trends
# ---------------------------------------------------------------------------
st.markdown("## Product Code Trends")
if "product_code" in filtered.columns:
    pcode_trend = filtered.groupby(["report_month_date", "product_code"]).size().reset_index(name="Count")
    top_codes = filtered["product_code"].value_counts().head(8).index.tolist()
    pcode_trend = pcode_trend[pcode_trend["product_code"].isin(top_codes)]
    fig = px.line(pcode_trend, x="report_month_date", y="Count", color="product_code", markers=True)
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Manufacturer comparison
# ---------------------------------------------------------------------------
st.markdown("## Manufacturer Comparison")
if "parent_company" in filtered.columns:
    compare = filtered.groupby(["report_month_date", "parent_company"]).size().reset_index(name="Count")
    top_mfgs = filtered["parent_company"].value_counts().head(6).index.tolist()
    compare = compare[compare["parent_company"].isin(top_mfgs)]
    fig = px.line(compare, x="report_month_date", y="Count", color="parent_company", markers=True)
    st.plotly_chart(fig, use_container_width=True)

with st.expander("View filtered raw data"):
    st.dataframe(filtered, use_container_width=True)
