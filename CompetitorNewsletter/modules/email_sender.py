"""
modules/email_sender.py
=========================
PLACEHOLDER email module. Generates the OU-specific email SUMMARY + a
"View Full Newsletter" link/button; does NOT actually send email yet.

When you're ready to wire up real delivery, implement `send_email()`
using either:
  - smtplib (standard library) for a corporate SMTP relay, or
  - Microsoft Graph API / Outlook REST API for Outlook-native sending.

The rest of the app (pages/Newsletter.py) only calls
`build_email_summary()` and `generate_newsletter_link()`, so swapping in
real SMTP/Graph logic inside `send_email()` later requires NO changes
anywhere else.
"""

from __future__ import annotations

import logging
import urllib.parse

from modules.newsletter_generator import NewsletterContent

logger = logging.getLogger(__name__)

# Set this to your deployed Streamlit app's base URL once you know it
# (e.g. an internal Streamlit Community Cloud / internal server URL).
# Left blank for now - generate_newsletter_link() falls back to a
# relative link that works when the newsletter is opened from within
# the same running app.
STREAMLIT_APP_BASE_URL: str = ""


def generate_newsletter_link(operating_unit: str) -> str:
    """
    Build the "View Full Newsletter" link that would be embedded in the
    email. Includes the OU as a query parameter so pages/Newsletter.py
    can auto-select the right OU and analytics.py can attribute the open
    event to the correct OU.
    """
    query = urllib.parse.urlencode({"ou": operating_unit, "utm_source": "newsletter_email"})
    if STREAMLIT_APP_BASE_URL:
        return f"{STREAMLIT_APP_BASE_URL.rstrip('/')}/Newsletter?{query}"
    return f"/Newsletter?{query}"


def build_email_summary(content: NewsletterContent) -> dict:
    """
    Build the (subject, short_body, link) fields for the OU email.
    Kept intentionally short per the requirement: "Each email should
    contain only a summary and a button View Full Newsletter."
    """
    subject = f"{content.operating_unit} - Competitor Landscape Newsletter ({content.reporting_month})"

    body_lines = [
        f"Reporting Month: {content.reporting_month}",
        f"Total Complaints: {content.total_complaints}",
        f"Existing Recalls Linked: {content.total_recalls}",
        f"Emerging Issues Flagged: {len(content.emerging_issues)}",
        "",
        "Click below to view the full interactive newsletter.",
    ]

    return {
        "subject": subject,
        "body": "\n".join(body_lines),
        "link": generate_newsletter_link(content.operating_unit),
    }


def send_email(to_address: str, subject: str, body: str, link: str) -> bool:
    """
    PLACEHOLDER - does not send real email yet.

    Returns False and logs a warning so callers can show a clear
    "email sending not yet configured" message in the UI rather than
    silently pretending to succeed.

    --- TO IMPLEMENT LATER (SMTP EXAMPLE) ---
    import smtplib
    from email.mime.text import MIMEText

    msg = MIMEText(f"{body}\\n\\nView Full Newsletter: {link}")
    msg["Subject"] = subject
    msg["From"] = "newsletter@yourcompany.com"
    msg["To"] = to_address

    with smtplib.SMTP("smtp.yourcompany.com", 587) as server:
        server.starttls()
        server.login("username", "password")
        server.send_message(msg)
    return True
    ------------------------------------------
    """
    logger.warning(
        "send_email() is a placeholder - no email was actually sent to %s. "
        "Implement SMTP or Outlook/Graph API integration in modules/email_sender.py.",
        to_address,
    )
    return False
