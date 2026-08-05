"""
app.py
=======
Main Streamlit entry point.

Responsibilities (and ONLY these - business logic lives in modules/):
1. Configure the page and logging.
2. Load and cache the master datasets ONCE using st.cache_data, so every
   page (in pages/) shares the same in-memory data instead of each page
   re-reading Excel files from disk.
3. Apply manufacturer -> parent company rollup and product-code -> OU
   mapping ONCE, centrally, so every page sees fully-cleaned data and the
   "never show subsidiary names" rule can never be forgotten on a page.
4. Store the prepared data in st.session_state so pages/*.py can access it
   without re-running expensive computation (lazy loading + no
   recomputation, per the performance requirements).
5. Render the Home page content directly (Streamlit's multipage app
   convention: app.py IS the "Home" entry; pages/Home.py additionally
   exists per the requested folder structure and can be used as a
   secondary/alternate landing page if you prefer that navigation style).

Run with:
    streamlit run app.py
"""

from __future__ import annotations

import logging
from datetime import datetime

import pandas as pd
import streamlit as st

import config
from modules import analytics
from modules.data_loader import (
    DataLoadError,
    get_latest_reporting_month,
    load_adverse_events,
    load_mapping_file,
    load_recalls,
)
from modules.manufacturer_mapping import apply_parent_company_mapping

# ---------------------------------------------------------------------------
# Logging setup (once, at import time)
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format=config.LOG_FORMAT,
    handlers=[
        logging.FileHandler(config.LOG_FILE),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title=config.APP_TITLE,
    page_icon=config.APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------------
# Cached data loading - the heart of the performance requirements.
# st.cache_data hashes the function's inputs; since these take no
# arguments, the expensive Excel read/merge only happens ONCE per app
# process (or until the cache is manually cleared), no matter how many
# times the user navigates between pages.
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading adverse event data...")
def _cached_load_ae() -> pd.DataFrame:
    return load_adverse_events(config.AE_DIR)


@st.cache_data(show_spinner="Loading recall data...")
def _cached_load_recalls() -> pd.DataFrame:
    return load_recalls(config.RECALL_DIR)


@st.cache_data(show_spinner="Loading mapping tables...")
def _cached_load_mappings() -> dict[str, pd.DataFrame]:
    return {
        "firm": load_mapping_file(config.FIRM_MAPPING_FILE, "Firm Mapping"),
        "fda": load_mapping_file(config.FDA_MAPPING_FILE, "FDA"),
        "pcode_ou": load_mapping_file(config.PCODE_OU_MAPPING_FILE, "Product Code -> OU"),
    }


@st.cache_data(show_spinner="Cleaning and enriching dataset...")
def _cached_prepare_master_ae(ae_df: pd.DataFrame, firm_df: pd.DataFrame, pcode_ou_df: pd.DataFrame) -> pd.DataFrame:
    """
    One-time enrichment pipeline: manufacturer rollup + OU mapping.
    Cached so this only re-runs if the underlying inputs actually change.
    """
    df = apply_parent_company_mapping(ae_df, firm_df, source_column="manufacturer")
    if not pcode_ou_df.empty and "product_code" in pcode_ou_df.columns and "operating_unit" in pcode_ou_df.columns:
        df = df.merge(pcode_ou_df[["product_code", "operating_unit"]], on="product_code", how="left")
        df["operating_unit"] = df["operating_unit"].fillna("Unmapped")
    else:
        df["operating_unit"] = "Unmapped"
    return df


def load_all_data() -> dict:
    """
    Orchestrates all cached loaders and returns a single dict bundle.
    Called once per session and stashed in st.session_state so pages
    never need to re-invoke the loaders themselves - they just read
    st.session_state['data'].
    """
    errors: list[str] = []
    ae_raw = pd.DataFrame()
    recall_df = pd.DataFrame()
    mappings = {"firm": pd.DataFrame(), "fda": pd.DataFrame(), "pcode_ou": pd.DataFrame()}

    try:
        ae_raw = _cached_load_ae()
    except DataLoadError as exc:
        errors.append(str(exc))

    try:
        recall_df = _cached_load_recalls()
    except DataLoadError as exc:
        errors.append(str(exc))

    mappings = _cached_load_mappings()

    ae_master = pd.DataFrame()
    if not ae_raw.empty:
        ae_master = _cached_prepare_master_ae(ae_raw, mappings["firm"], mappings["pcode_ou"])

    return {
        "ae_master": ae_master,
        "recall_master": recall_df,
        "firm_mapping": mappings["firm"],
        "fda_mapping": mappings["fda"],
        "pcode_ou_mapping": mappings["pcode_ou"],
        "errors": errors,
        "loaded_at": datetime.now(),
    }


def ensure_data_loaded() -> dict:
    """
    Lazy-load pattern: only load data the first time it's needed in this
    session, then reuse. Pages call this at the top of their script.
    """
    if "data" not in st.session_state:
        st.session_state["data"] = load_all_data()
    return st.session_state["data"]


def render_sidebar_status(data: dict) -> None:
    """Shared sidebar block showing dataset health, reused by every page."""
    with st.sidebar:
        st.markdown("### Dataset Status")
        ae = data["ae_master"]
        if ae.empty:
            st.error("No adverse event data loaded.")
        else:
            latest = get_latest_reporting_month(ae)
            st.success(f"AE records: {len(ae):,}")
            st.caption(f"Latest reporting month: {latest or 'N/A'}")

        recall = data["recall_master"]
        if recall.empty:
            st.warning("No recall data loaded.")
        else:
            st.success(f"Recall records: {len(recall):,}")

        if data["errors"]:
            with st.expander("⚠️ Load warnings"):
                for e in data["errors"]:
                    st.write(f"- {e}")

        config_issues = config.validate_config()
        if config_issues:
            with st.expander("⚠️ Configuration warnings"):
                for w in config_issues:
                    st.write(f"- {w}")


# ---------------------------------------------------------------------------
# Home page content (also mirrored in pages/Home.py for explicit nav entry)
# ---------------------------------------------------------------------------
def render_home() -> None:
    st.title(f"{config.APP_ICON} {config.APP_TITLE}")
    st.caption("Monthly competitor landscape intelligence for OU Quality VPs")

    data = ensure_data_loaded()
    analytics.log_event(event_type="page_view", page="Home")
    render_sidebar_status(data)

    ae = data["ae_master"]
    recall = data["recall_master"]

    st.markdown("## Project Overview")
    st.write(
        "This application analyzes FDA MAUDE adverse events, recall records, "
        "manufacturer/parent-company mapping, and product-code-to-Operating-Unit "
        "mapping to generate a monthly competitor landscape newsletter per OU, "
        "including AI-assisted future recall risk prediction for products that "
        "have not yet been recalled."
    )

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total AE Records", f"{len(ae):,}")
    with col2:
        st.metric("Total Recall Records", f"{len(recall):,}")
    with col3:
        st.metric("Latest Reporting Month", get_latest_reporting_month(ae) or "N/A")
    with col4:
        st.metric("Last Refresh", data["loaded_at"].strftime("%Y-%m-%d %H:%M"))

    if not ae.empty:
        st.markdown("## Dataset Statistics")
        stat_cols = st.columns(3)
        with stat_cols[0]:
            st.write("**Records per Operating Unit**")
            st.dataframe(ae["operating_unit"].value_counts().rename("count"), use_container_width=True)
        with stat_cols[1]:
            st.write("**Records per Parent Company**")
            st.dataframe(ae["parent_company"].value_counts().rename("count"), use_container_width=True)
        with stat_cols[2]:
            st.write("**Records per Event Type**")
            st.dataframe(ae["event_type"].value_counts().rename("count"), use_container_width=True)

    st.markdown("## Newsletter Engagement")
    open_summary = analytics.get_newsletter_open_summary()
    if open_summary.empty:
        st.info("No newsletter opens tracked yet.")
    else:
        st.dataframe(open_summary, use_container_width=True)

    st.markdown("---")
    st.markdown(
        "Use the sidebar to navigate to **Competitor Landscape**, **Emerging Issues**, "
        "**Recall Analysis**, **AI Risk Prediction**, **Newsletter Preview**, or **Feedback**."
    )


if __name__ == "__main__":
    render_home()
