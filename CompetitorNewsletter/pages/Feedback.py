"""
pages/Feedback.py
====================
Simple feedback form for missing/incorrect mapping data. Submissions are
appended to usage/feedback_log.csv (modules/analytics.log_feedback) so a
data steward can periodically review and update the mapping Excel files
(Firm_Mapping.xlsx, Pcode_OU_Mapping.xlsx, etc.) without needing direct
database access.
"""

from __future__ import annotations

import streamlit as st

from app import ensure_data_loaded, render_sidebar_status
from modules import analytics

st.set_page_config(page_title="Feedback", page_icon="📝", layout="wide")

st.title("📝 Feedback")
st.caption("Spot something missing or mapped incorrectly? Let us know below.")

data = ensure_data_loaded()
analytics.log_event(event_type="page_view", page="Feedback")
render_sidebar_status(data)

ae = data["ae_master"]
operating_units = sorted(ae["operating_unit"].dropna().unique().tolist()) if not ae.empty else []

with st.form("feedback_form", clear_on_submit=True):
    st.markdown("### What's missing or incorrect?")
    missing_product = st.text_input("Missing Product")
    missing_manufacturer = st.text_input("Missing Manufacturer")
    missing_parent_company = st.text_input("Missing Parent Company")
    missing_product_code = st.text_input("Missing Product Code")
    operating_unit = st.selectbox(
        "Operating Unit",
        options=["(not applicable)"] + operating_units,
    )
    comments = st.text_area("Comments", height=120)

    submitted = st.form_submit_button("Submit Feedback")

if submitted:
    if not any([missing_product, missing_manufacturer, missing_parent_company, missing_product_code, comments]):
        st.warning("Please fill in at least one field before submitting.")
    else:
        analytics.log_feedback({
            "missing_product": missing_product,
            "missing_manufacturer": missing_manufacturer,
            "missing_parent_company": missing_parent_company,
            "missing_product_code": missing_product_code,
            "operating_unit": "" if operating_unit == "(not applicable)" else operating_unit,
            "comments": comments,
        })
        st.success("Thank you! Your feedback has been recorded.")

with st.expander("View previously submitted feedback (admin)"):
    feedback_df = analytics.load_feedback_log()
    if feedback_df.empty:
        st.info("No feedback submitted yet.")
    else:
        st.dataframe(feedback_df, use_container_width=True)
