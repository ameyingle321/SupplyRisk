"""
dashboard/pages/inventory.py
------------------------------
Inventory & Shortage Risk page — interactive stock-cover analytics & reorder report.

Features:
  - Interactive Risk Level and Material search filters
  - KPI cards: Total Materials, Critical, Warning, Healthy
  - Interactive Stock Cover Days horizontal bar chart with threshold lines
  - Material Inventory Risk table + CSV download
  - Actionable Reorder Recommendations for Critical & Warning materials
"""

import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st
import pandas as pd

from dashboard.components.kpi_cards import (
    render_page_header,
    render_metric_card,
    render_error_state,
    render_empty_state,
    render_info_box,
)
from dashboard.components.data_loader import (
    load_inventory_risk,
    load_supplier_risk,
    load_reconciled_purchase_orders,
)
from dashboard.components.charts import (
    plot_inventory_stock_cover_chart,
    empty_chart_placeholder,
)
from dashboard.components.filters import (
    risk_level_filter,
    search_text_filter,
    filter_by_search,
)
from dashboard.components.recommendations import build_procurement_recommendations
from src.config import (
    REPORTING_DATE,
    STOCK_COVER_CRITICAL_THRESHOLD,
    STOCK_COVER_WARNING_THRESHOLD,
)


def render_page() -> None:
    """Render the interactive Inventory & Shortage Risk page."""
    render_page_header(
        title="Inventory & Shortage Risk",
        icon="📦",
        description=(
            f"Material stock cover analysis · "
            f"Critical: <{STOCK_COVER_CRITICAL_THRESHOLD}d · "
            f"Warning: {STOCK_COVER_CRITICAL_THRESHOLD}–{STOCK_COVER_WARNING_THRESHOLD}d"
        ),
    )

    with st.spinner("Loading inventory risk data..."):
        inv_df = load_inventory_risk()
        sup_risk_df = load_supplier_risk()
        po_df = load_reconciled_purchase_orders()

    if inv_df.empty:
        render_error_state(
            "Inventory risk data not found. Run: python -m src.run_pipeline"
        )
        return

    # ── Filters ───────────────────────────────────────────────────────────
    f_col1, f_col2 = st.columns(2)
    with f_col1:
        selected_levels = risk_level_filter(
            inv_df,
            column="risk_level",
            label="Filter by Stock Risk Level",
            key="inv_risk_filter",
        )
    with f_col2:
        query = search_text_filter(
            label="Search Material",
            placeholder="e.g. MAT-001 or Steel...",
            key="inv_search_filter",
        )

    filtered_df = inv_df[inv_df["risk_level"].isin(selected_levels)].copy()
    filtered_df = filter_by_search(filtered_df, query, ["material_id", "material_name"])

    # ── KPI cards ─────────────────────────────────────────────────────────
    critical_count = int((filtered_df["risk_level"] == "Critical").sum())
    warning_count = int((filtered_df["risk_level"] == "Warning").sum())
    healthy_count = int((filtered_df["risk_level"] == "Healthy").sum())

    all_inv_levels = inv_df["risk_level"].dropna().astype(str).unique().tolist()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card(
            "Shown Materials",
            str(len(filtered_df)),
            delta=f"{len(inv_df)} total",
            preset_state={"inv_risk_filter": all_inv_levels},
            arrow_help="Reset filter to show all materials",
        )
    with col2:
        render_metric_card(
            "Critical Stock",
            str(critical_count),
            status="Critical" if critical_count > 0 else "Healthy",
            help_text=f"< {STOCK_COVER_CRITICAL_THRESHOLD} days cover",
            preset_state={"inv_risk_filter": [l for l in ["Critical"] if l in all_inv_levels]},
            arrow_help="Filter to Critical stock materials only",
        )
    with col3:
        render_metric_card(
            "Warning Stock",
            str(warning_count),
            status="Warning" if warning_count > 0 else "Healthy",
            help_text=f"< {STOCK_COVER_WARNING_THRESHOLD} days cover",
            preset_state={"inv_risk_filter": [l for l in ["Warning"] if l in all_inv_levels]},
            arrow_help="Filter to Warning stock materials only",
        )
    with col4:
        render_metric_card(
            "Healthy Stock",
            str(healthy_count),
            status="Healthy" if healthy_count > 0 else None,
            help_text=f"≥ {STOCK_COVER_WARNING_THRESHOLD} days cover",
            preset_state={"inv_risk_filter": [l for l in ["Healthy"] if l in all_inv_levels]},
            arrow_help="Filter to Healthy stock materials only",
        )

    render_info_box(
        f"<strong>📐 Stock Cover Formula:</strong> "
        f"Stock Cover Days = Available Qty ÷ Daily Demand &nbsp;|&nbsp; "
        f"<span style='color:#FCA5A5;'><strong>Critical:</strong> &lt; {STOCK_COVER_CRITICAL_THRESHOLD} days</span> &nbsp;|&nbsp; "
        f"<span style='color:#FCD34D;'><strong>Warning:</strong> {STOCK_COVER_CRITICAL_THRESHOLD}–{STOCK_COVER_WARNING_THRESHOLD} days</span> &nbsp;|&nbsp; "
        f"<span style='color:#BEF264;'><strong>Healthy:</strong> ≥ {STOCK_COVER_WARNING_THRESHOLD} days</span>"
    )

    if filtered_df.empty:
        render_empty_state("No materials match the selected filters.")
        return

    # ── Stock Cover Chart ─────────────────────────────────────────────────
    fig_cover = plot_inventory_stock_cover_chart(filtered_df)
    if fig_cover is not None:
        st.plotly_chart(fig_cover, use_container_width=True)
    else:
        empty_chart_placeholder("No numeric stock cover days available for selected materials.")

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── Inventory Risk Table ──────────────────────────────────────────────
    st.markdown("#### 📋 Material Inventory Risk Report")
    with st.expander("➕ Add / Update Material Inventory & Daily Demand"):
        from dashboard.components.data_entry_forms import render_add_inventory_form
        render_add_inventory_form(key_prefix="inv_page")
    display_col_map = {
        "material_id": "Material ID",
        "material_name": "Material Name",
        "available_qty": "Available Qty",
        "daily_demand": "Daily Demand",
        "stock_cover_days": "Stock Cover (d)",
        "risk_level": "Risk Level",
        "pending_inbound_qty": "Pending Inbound",
        "accepted_inbound_qty": "Accepted Inbound",
        "risk_reason": "Risk Reason",
    }
    cols_to_show = [c for c in display_col_map if c in filtered_df.columns]
    display_df = filtered_df[cols_to_show].rename(columns=display_col_map)

    risk_order = {"Critical": 0, "Warning": 1, "Healthy": 2, "Unavailable": 3}
    display_df = display_df.sort_values(
        by="Risk Level",
        key=lambda col: col.map(lambda x: risk_order.get(x, 99)),
    )

    st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.download_button(
        label="⬇️ Download Inventory Risk CSV",
        data=display_df.to_csv(index=False).encode("utf-8"),
        file_name="inventory_risk_report.csv",
        mime="text/csv",
    )

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── Reorder Recommendations ───────────────────────────────────────────
    st.markdown("#### 🛒 Urgent Reorder Recommendations")
    rec_df = build_procurement_recommendations(filtered_df, pd.DataFrame(), po_df)
    inv_recs = rec_df[rec_df["category"] == "Inventory Reorder"] if not rec_df.empty else pd.DataFrame()
    if inv_recs.empty:
        render_empty_state("No urgent material reorders needed for the selected items.")
    else:
        st.dataframe(inv_recs, use_container_width=True, hide_index=True)
        st.caption(f"Target stock cover: 14 days · Data as of {REPORTING_DATE}")


if __name__ == "__main__":
    st.set_page_config(page_title="Inventory & Shortage Risk · Supplier Risk Optimizer", page_icon="📦", layout="wide")
    from dashboard.components.styles import inject_styles
    inject_styles()
    render_page()
