"""
dashboard/pages/supplier_scorecard.py
----------------------------------------
Supplier Scorecard page — interactive supplier performance & risk assessment.

Features:
  - Interactive Risk Category and Supplier filters
  - KPI summary cards (Total, High Risk, Medium Risk, Average OTD%)
  - Interactive Plotly OTD% and Rejection Rate% charts with rule thresholds
  - Merged Supplier Scorecard table + CSV export
  - Single-supplier drill-down showing exact risk reasons and source IDs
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
    render_status_badge,
    render_error_state,
    render_empty_state,
    render_info_box,
)
from dashboard.components.data_loader import (
    load_supplier_performance,
    load_supplier_risk,
    get_db_counts,
)
from dashboard.components.charts import (
    plot_supplier_otd_chart,
    plot_supplier_rejection_chart,
    empty_chart_placeholder,
)
from dashboard.components.filters import supplier_filter, risk_level_filter
from src.config import REPORTING_DATE


def render_page() -> None:
    """Render the interactive Supplier Scorecard page."""
    render_page_header(
        title="Supplier Scorecard",
        icon="🏭",
        description="Supplier delivery performance, quality rejection rates, and transparent risk rules",
    )

    with st.spinner("Loading supplier performance and risk data..."):
        perf_df = load_supplier_performance()
        risk_df = load_supplier_risk()
        db_counts = get_db_counts()

    if perf_df.empty:
        render_error_state(
            "Supplier performance data not found. Run: python -m src.run_pipeline"
        )
        return

    # Merge performance metrics with risk assessment on supplier_id
    if not risk_df.empty and "risk_category" in risk_df.columns:
        merged_df = perf_df.merge(
            risk_df[["supplier_id", "risk_category", "risk_reasons"]],
            on="supplier_id",
            how="left",
        )
    else:
        merged_df = perf_df.copy()
        merged_df["risk_category"] = "Unknown"
        merged_df["risk_reasons"] = ""

    # ── Filters ───────────────────────────────────────────────────────────
    f_col1, f_col2 = st.columns(2)
    with f_col1:
        selected_risks = risk_level_filter(
            merged_df,
            column="risk_category",
            label="Filter by Risk Category",
            key="sc_risk_filter",
        )
    with f_col2:
        selected_suppliers = supplier_filter(
            merged_df,
            column="supplier_name",
            label="Filter by Supplier",
            key="sc_supplier_filter",
        )

    filtered_df = merged_df[
        merged_df["risk_category"].isin(selected_risks)
        & merged_df["supplier_name"].isin(selected_suppliers)
    ].copy()

    # ── KPI cards row ─────────────────────────────────────────────────────
    high_count = int((filtered_df["risk_category"] == "High Risk").sum())
    med_count = int((filtered_df["risk_category"] == "Medium Risk").sum())
    avg_otd = filtered_df["on_time_delivery_pct"].dropna().mean()
    avg_otd_str = f"{avg_otd:.1f}%" if pd.notna(avg_otd) else "N/A"

    all_risks = merged_df["risk_category"].dropna().astype(str).unique().tolist()
    all_sups = sorted(merged_df["supplier_name"].dropna().astype(str).unique().tolist())

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card(
            "Shown Suppliers",
            str(len(filtered_df)),
            delta=f"{db_counts.get('suppliers', len(perf_df))} total in DB",
            preset_state={"sc_risk_filter": all_risks, "sc_supplier_filter": all_sups},
            arrow_help="Reset filters to show all suppliers",
        )
    with col2:
        render_metric_card(
            "High Risk Suppliers",
            str(high_count),
            status="Critical" if high_count > 0 else "Healthy",
            preset_state={"sc_risk_filter": [r for r in ["High Risk"] if r in all_risks]},
            arrow_help="Filter table to High Risk suppliers only",
        )
    with col3:
        render_metric_card(
            "Medium Risk Suppliers",
            str(med_count),
            status="Warning" if med_count > 0 else "Healthy",
            preset_state={"sc_risk_filter": [r for r in ["Medium Risk"] if r in all_risks]},
            arrow_help="Filter table to Medium Risk suppliers only",
        )
    with col4:
        render_metric_card(
            "Average OTD %",
            avg_otd_str,
            status="Healthy" if pd.notna(avg_otd) and avg_otd >= 80 else "Warning",
            target_page="Procurement & Reconciliation",
            arrow_help="Open Procurement & Reconciliation delivery details",
        )

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    if filtered_df.empty:
        render_empty_state("No suppliers match the selected filters.")
        return

    # ── Interactive Charts ────────────────────────────────────────────────
    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        fig_otd = plot_supplier_otd_chart(filtered_df)
        if fig_otd is not None:
            st.plotly_chart(fig_otd, use_container_width=True)
        else:
            empty_chart_placeholder("No OTD% data available for selected suppliers.")

    with chart_col2:
        fig_rej = plot_supplier_rejection_chart(filtered_df)
        if fig_rej is not None:
            st.plotly_chart(fig_rej, use_container_width=True)
        else:
            empty_chart_placeholder("No rejection rate data available for selected suppliers.")

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── Scorecard Table ───────────────────────────────────────────────────
    st.markdown("#### 📋 Supplier Performance & Risk Scorecard")
    with st.expander("➕ Add New Supplier"):
        from dashboard.components.data_entry_forms import render_add_supplier_form
        render_add_supplier_form(key_prefix="sc_page")
    display_cols = {
        "supplier_id": "Supplier ID",
        "supplier_name": "Supplier Name",
        "risk_category": "Risk Category",
        "total_po_count": "Total POs",
        "completed_po_count": "Completed",
        "pending_po_count": "Pending",
        "delayed_po_count": "Overdue",
        "on_time_delivery_pct": "OTD %",
        "avg_lead_time_days": "Avg Lead Time (d)",
        "rejection_rate_pct": "Rejection %",
        "total_received_qty": "Received Qty",
        "total_rejected_qty": "Rejected Qty",
    }
    cols_to_show = [c for c in display_cols if c in filtered_df.columns]
    display_df = filtered_df[cols_to_show].rename(columns=display_cols)

    st.dataframe(display_df, use_container_width=True, hide_index=True)

    csv_bytes = display_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download Scorecard CSV",
        data=csv_bytes,
        file_name="supplier_scorecard_filtered.csv",
        mime="text/csv",
    )

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── Single-Supplier Transparent Drill-Down ────────────────────────────
    st.markdown("#### 🔍 Supplier Risk Drill-Down (Traceability)")
    sup_options = filtered_df["supplier_name"].tolist()
    chosen_sup = st.selectbox("Select a supplier to inspect exact risk reasons & source IDs:", sup_options)

    sup_row = filtered_df[filtered_df["supplier_name"] == chosen_sup].iloc[0]
    badge_html = render_status_badge(str(sup_row["risk_category"]), str(sup_row["risk_category"]))
    render_info_box(
        f"<strong>{sup_row['supplier_id']} — {sup_row['supplier_name']}</strong> &nbsp; {badge_html}<br><br>"
        f"<strong>Risk Reasons:</strong> {sup_row.get('risk_reasons', 'N/A')}<br>"
        f"<strong>Overdue PO IDs:</strong> <code>{sup_row.get('overdue_po_ids') or 'None'}</code><br>"
        f"<strong>All PO IDs:</strong> <code>{sup_row.get('po_ids') or 'None'}</code><br>"
        f"<strong>Inspection IDs:</strong> <code>{sup_row.get('inspection_ids') or 'None'}</code>"
    )
    st.caption(f"Data as of {REPORTING_DATE}")


if __name__ == "__main__":
    st.set_page_config(page_title="Supplier Scorecard · Supplier Risk Optimizer", page_icon="🏭", layout="wide")
    from dashboard.components.styles import inject_styles
    inject_styles()
    render_page()
