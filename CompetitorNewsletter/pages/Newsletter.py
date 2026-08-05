"""
pages/Newsletter.py
======================
Newsletter Preview page: renders the OU-specific monthly newsletter and
logs a "newsletter_open" analytics event so opens can be tracked per OU
(this is what the email's "View Full Newsletter" button links to, via
modules/email_sender.generate_newsletter_link).
"""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from app import ensure_data_loaded, render_sidebar_status
from modules import analytics
from modules.email_sender import build_email_summary, send_email
from modules.newsletter_generator import build_newsletter_content

st.set_page_config(page_title="Newsletter Preview", page_icon="📰", layout="wide")

st.title("📰 Newsletter Preview")

data = ensure_data_loaded()
render_sidebar_status(data)

ae = data["ae_master"]
recall = data["recall_master"]

if ae.empty:
    st.error("No adverse event data available.")
    st.stop()

operating_units = sorted([ou for ou in ae["operating_unit"].dropna().unique() if ou != "Unmapped"])
if not operating_units:
    st.warning("No Operating Units resolved from Pcode_OU_Mapping.xlsx.")
    st.stop()

# Support deep-linking from the email placeholder: /Newsletter?ou=<name>
query_ou = st.query_params.get("ou")
default_index = operating_units.index(query_ou) if query_ou in operating_units else 0

selected_ou = st.selectbox("Select Operating Unit", operating_units, index=default_index)

# Log the open event exactly once per (session, OU) view to avoid inflating
# counts every time Streamlit reruns the script on widget interaction.
open_tracking_key = f"opened_{selected_ou}"
if not st.session_state.get(open_tracking_key):
    analytics.log_event(event_type="newsletter_open", operating_unit=selected_ou, page="Newsletter")
    st.session_state[open_tracking_key] = True

content = build_newsletter_content(ae, recall, operating_unit=selected_ou)

st.markdown(f"# {content.operating_unit} — Competitor Landscape Newsletter")
st.caption(f"Reporting Month: {content.reporting_month}")

st.markdown("## Executive Summary")
c1, c2, c3 = st.columns(3)
c1.metric("Total Complaints", f"{content.total_complaints:,}")
c2.metric("Manufacturers Involved", f"{content.total_manufacturers:,}")
c3.metric("Linked Existing Recalls", f"{content.total_recalls:,}")

st.markdown("## Top Competitor Issues")
if not content.top_manufacturers.empty:
    st.dataframe(content.top_manufacturers, use_container_width=True)
    fig = px.bar(content.top_manufacturers.head(10), x="complaint_count", y="parent_company", orientation="h")
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No manufacturer data for this Operating Unit.")

st.markdown("## New Emerging Issues")
if content.emerging_issues.empty:
    st.success("No emerging issues flagged for this Operating Unit this period.")
else:
    st.dataframe(content.emerging_issues, use_container_width=True)

st.markdown("## Products at Risk (Not Yet Recalled)")
if content.at_risk_products.empty:
    st.info("No open (not-yet-recalled) products for this Operating Unit.")
else:
    display_cols = [c for c in ["brand_name", "product_code", "parent_company", "event_type", "report_month"]
                     if c in content.at_risk_products.columns]
    st.dataframe(content.at_risk_products[display_cols].head(25), use_container_width=True)
    st.caption("Run AI Risk Prediction on the AI page for future-recall likelihood on these products.")

st.markdown("## Manufacturer Trends")
if not content.monthly_trend.empty:
    fig = px.line(content.monthly_trend, x="report_month_date", y="complaint_count", markers=True)
    st.plotly_chart(fig, use_container_width=True)

st.markdown("## Complaint Statistics")
st.write(f"- **Total complaints this period:** {content.total_complaints:,}")
st.write(f"- **Already-recalled complaints:** {content.total_recalls:,}")
st.write(f"- **Open (not-yet-recalled) complaints:** {len(content.at_risk_products):,}")

st.markdown("## AI Insights")
ai_results = st.session_state.get("ai_results", {})
if not ai_results:
    st.info("No AI Risk Prediction results yet - run them from the AI Risk Prediction page.")
else:
    high_risk = [
        (k, v) for k, v in ai_results.items()
        if v.success and v.risk_level == "High"
    ]
    if high_risk:
        st.warning(f"{len(high_risk)} product(s) flagged as **High Risk** by AI Risk Prediction:")
        for (product_code, brand_name), result in high_risk:
            st.write(f"- **{brand_name}** ({product_code}): {result.reasoning}")
    else:
        st.success("No High Risk products identified in the current AI results.")

st.markdown("## Key Takeaways")
for takeaway in content.key_takeaways:
    st.write(f"- {takeaway}")

st.markdown("---")
st.markdown("## 📧 Email Summary Preview")
email = build_email_summary(content)
st.text_input("Subject", value=email["subject"], disabled=True)
st.text_area("Body", value=email["body"], disabled=True, height=120)
st.code(email["link"], language="text")
st.caption(
    "Email sending is a placeholder (modules/email_sender.py) - implement "
    "SMTP or Outlook/Graph API integration there when ready."
)

if st.button("Simulate: Send this newsletter email"):
    sent = send_email(to_address="ou-vp@example.com", **{
        k: v for k, v in email.items() if k in ("subject", "body", "link")
    })
    if not sent:
        st.warning("Email sending is not yet configured (see modules/email_sender.py placeholder).")
