"""
dashboard/app.py
-----------------
Main entry point for the SupplyRisk Pro Bento Dashboard.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

st.set_page_config(
    page_title="SupplyRisk Pro — Supplier Risk Optimizer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from dashboard.components.styles import inject_styles
from dashboard.components.sidebar import render_sidebar, render_top_navbar

try:
    from dashboard.pages import overview as page_overview
    from dashboard.pages import supplier_scorecard as page_scorecard
    from dashboard.pages import inventory as page_inventory
    from dashboard.pages import procurement as page_procurement
    from dashboard.pages import alerts as page_alerts
    from dashboard.pages import data_quality as page_data_quality
    PAGES_LOADED = True
except ImportError as e:
    PAGES_LOADED = False
    IMPORT_ERROR = str(e)


def main():
    """Apply Bento dark styles, render top pill + sidebar nav, and route to page."""
    inject_styles()

    if not PAGES_LOADED:
        st.error(f"⚠️ Could not load page modules: {IMPORT_ERROR}")
        st.info("Run from project root: `streamlit run dashboard/app.py`")
        return

    selected_page = render_sidebar()
    render_top_navbar(selected_page)

    page_routing = {
        "Overview": page_overview.render_page,
        "Supplier Scorecard": page_scorecard.render_page,
        "Inventory & Shortage Risk": page_inventory.render_page,
        "Procurement & Reconciliation": page_procurement.render_page,
        "Alerts & Evidence": page_alerts.render_page,
        "Data Quality & Sources": page_data_quality.render_page,
    }

    if selected_page in page_routing:
        try:
            page_routing[selected_page]()
        except Exception as exc:
            st.error(f"⚠️ Error loading page '{selected_page}': {exc}")
            st.exception(exc)
    else:
        st.warning(f"Page '{selected_page}' not found.")
        page_overview.render_page()


if __name__ == "__main__" or True:
    main()
