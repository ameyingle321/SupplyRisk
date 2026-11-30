"""
dashboard/pages/procurement.py
---------------------------------
Procurement & Reconciliation page — interactive PO tracking, material
reconciliation, and procurement recommendations.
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
    load_analytics_summary,
    load_reconciled_purchase_orders,
    load_reconciled_materials,
    load_procurement_summary,
    load_inventory_risk,
    load_supplier_risk,
)
from dashboard.components.charts import (
    plot_po_status_chart,
    plot_procurement_by_supplier_chart,
    empty_chart_placeholder,
)
from dashboard.components.filters import (
    supplier_filter,
    risk_level_filter,
    date_filter,
)
from dashboard.components.recommendations import build_procurement_recommendations
from src.config import REPORTING_DATE


def render_page() -> None:
    """Render the interactive Procurement & Reconciliation page."""
    render_page_header(
        title="Procurement & Reconciliation",
        icon="🛒",
        description="Purchase order tracking, quantity reconciliation, and procurement recommendations",
    )

    with st.spinner("Loading procurement and reconciliation data..."):
        summary = load_analytics_summary()
        po_df = load_reconciled_purchase_orders()
        mat_df = load_reconciled_materials()
        proc_summary_df = load_procurement_summary()
        inv_risk_df = load_inventory_risk()
        sup_risk_df = load_supplier_risk()

    if po_df.empty:
        render_error_state(
            "Reconciled purchase orders not found. Run: python -m src.run_pipeline"
        )
        return

    # ── Interactive Filters ───────────────────────────────────────────────
    f_col1, f_col2, f_col3 = st.columns(3)
    with f_col1:
        selected_statuses = risk_level_filter(
            po_df,
            column="status",
            label="Filter by PO Status",
            key="proc_status_filter",
        )
    with f_col2:
        selected_suppliers = supplier_filter(
            po_df,
            column="supplier_name",
            label="Filter by Supplier",
            key="proc_supplier_filter",
        )
    with f_col3:
        selected_dates = date_filter(
            po_df,
            date_column="order_date",
            label="Order Date Range",
            key="proc_date_filter",
        )

    filtered_po = po_df[
        po_df["status"].isin(selected_statuses)
        & po_df["supplier_name"].isin(selected_suppliers)
    ].copy()

    if selected_dates and "order_date" in filtered_po.columns:
        start_dt, end_dt = selected_dates
        parsed_dates = pd.to_datetime(filtered_po["order_date"], errors="coerce").dt.date
        filtered_po = filtered_po[(parsed_dates >= start_dt) & (parsed_dates <= end_dt)]

    # ── KPI Cards (computed dynamically from filtered POs) ────────────────
    total_count = len(filtered_po)
    completed_count = (
        int((filtered_po["received_qty_total"] >= filtered_po["ordered_qty"]).sum())
        if not filtered_po.empty
        else 0
    )
    overdue_count = int(filtered_po["is_overdue"].fillna(False).astype(bool).sum()) if not filtered_po.empty else 0

    if not filtered_po.empty and "unit_cost" in filtered_po.columns:
        valid_costs = pd.to_numeric(filtered_po["unit_cost"], errors="coerce").fillna(0)
        total_val = float((filtered_po["ordered_qty"] * valid_costs).sum())
        val_str = f"₹{total_val:,.0f}"
    else:
        val_str = "N/A"

    all_statuses = po_df["status"].dropna().astype(str).unique().tolist()
    all_sups = sorted(po_df["supplier_name"].dropna().astype(str).unique().tolist())

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card(
            "Filtered POs",
            str(total_count),
            delta=f"{len(po_df)} total",
            preset_state={"proc_status_filter": all_statuses, "proc_supplier_filter": all_sups},
            arrow_help="Reset filters to show all POs",
        )
    with col2:
        pct = round(completed_count / total_count * 100, 1) if total_count else 0
        render_metric_card(
            "Completed POs",
            str(completed_count),
            delta=f"{pct}% of shown",
            status="Healthy" if pct >= 80 else "Warning",
            preset_state={"proc_status_filter": [s for s in ["Complete", "Discrepancy"] if s in all_statuses]},
            arrow_help="Filter table to completed & over-received POs",
        )
    with col3:
        render_metric_card(
            "Overdue POs",
            str(overdue_count),
            status="Critical" if overdue_count > 10 else ("Warning" if overdue_count > 0 else "Healthy"),
            preset_state={"proc_status_filter": [s for s in ["Overdue"] if s in all_statuses]},
            arrow_help="Filter table to Overdue POs only",
        )
    with col4:
        render_metric_card(
            "Filtered PO Value",
            val_str,
            target_page="Overview",
            arrow_help="Open Overview spend intelligence",
        )

    # ── Quantity Reconciliation Summary ───────────────────────────────────
    st.markdown("#### ⚖️ Quantity Reconciliation Summary")
    q_col1, q_col2, q_col3, q_col4, q_col5 = st.columns(5)
    with q_col1:
        render_metric_card(
            "Ordered",
            f"{filtered_po['ordered_qty'].sum():,.0f}",
            target_page="Inventory & Shortage Risk",
            arrow_help="Open Inventory & Shortage Risk",
        )
    with q_col2:
        render_metric_card(
            "Received",
            f"{filtered_po['received_qty_total'].sum():,.0f}",
            target_page="Data Quality & Sources",
            arrow_help="Inspect cleaned receipts in Data Quality",
        )
    with q_col3:
        render_metric_card(
            "Accepted",
            f"{filtered_po['accepted_qty'].sum():,.0f}",
            target_page="Supplier Scorecard",
            arrow_help="Inspect supplier quality rejection rates",
        )
    with q_col4:
        pending_sum = filtered_po["pending_qty"].sum()
        render_metric_card(
            "Pending",
            f"{pending_sum:,.0f}",
            status="Warning" if pending_sum > 0 else "Healthy",
            preset_state={"proc_status_filter": [s for s in ["Overdue", "Partial", "Pending"] if s in all_statuses]},
            arrow_help="Filter to POs with pending deliveries",
        )
    with q_col5:
        over_sum = filtered_po["over_received_qty"].sum()
        render_metric_card(
            "Over-Received",
            f"{over_sum:,.0f}",
            preset_state={"proc_status_filter": [s for s in ["Discrepancy"] if s in all_statuses]},
            arrow_help="Filter to over-received Discrepancy POs",
        )

    render_info_box(
        "<strong>📐 Reconciliation Formulas:</strong> &nbsp;"
        "Accepted = Received − Rejected &nbsp;|&nbsp; "
        "Pending = Ordered − Total Received (when Received &lt; Ordered) &nbsp;|&nbsp; "
        "Over-received = Total Received − Ordered (when Received &gt; Ordered)"
    )

    if filtered_po.empty:
        render_empty_state("No purchase orders match the selected filters.")
        return

    # ── Interactive Charts ────────────────────────────────────────────────
    chart_left, chart_right = st.columns(2)
    with chart_left:
        fig_status = plot_po_status_chart(filtered_po)
        if fig_status is not None:
            st.plotly_chart(fig_status, use_container_width=True)
        else:
            empty_chart_placeholder("PO status chart unavailable.")

    with chart_right:
        filtered_proc_sum = (
            proc_summary_df[proc_summary_df["supplier_name"].isin(selected_suppliers)]
            if not proc_summary_df.empty
            else pd.DataFrame()
        )
        fig_sup_proc = plot_procurement_by_supplier_chart(filtered_proc_sum)
        if fig_sup_proc is not None:
            st.plotly_chart(fig_sup_proc, use_container_width=True)
        else:
            empty_chart_placeholder("Supplier procurement chart unavailable.")

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    with st.expander("➕ Add New Purchase Order"):
        from dashboard.components.data_entry_forms import render_add_po_form
        render_add_po_form(key_prefix="proc_page")

    # ── Tabs: PO Table / Materials / Recommendations ──────────────────────
    tab_pos, tab_mats, tab_recs = st.tabs([
        f"📋 Reconciled POs ({len(filtered_po)})",
        f"🧱 Reconciled Materials ({len(mat_df)})",
        "💡 Procurement Recommendations",
    ])

    with tab_pos:
        display_col_map = {
            "po_id": "PO ID",
            "supplier_id": "Supplier ID",
            "supplier_name": "Supplier Name",
            "material_id": "Material ID",
            "ordered_qty": "Ordered",
            "received_qty_total": "Received",
            "rejected_qty_total": "Rejected",
            "accepted_qty": "Accepted",
            "pending_qty": "Pending",
            "over_received_qty": "Over-Received",
            "status": "Status",
            "order_date": "Order Date",
            "expected_date": "Expected Date",
            "completion_date": "Completion Date",
        }
        cols_to_show = [c for c in display_col_map if c in filtered_po.columns]
        display_df = filtered_po[cols_to_show].rename(columns=display_col_map)
        st.dataframe(display_df, use_container_width=True, hide_index=True)

        st.download_button(
            label="⬇️ Download Reconciled POs CSV",
            data=display_df.to_csv(index=False).encode("utf-8"),
            file_name="reconciled_purchase_orders_filtered.csv",
            mime="text/csv",
        )

    with tab_mats:
        if mat_df.empty:
            render_empty_state("Reconciled materials data not available.")
        else:
            st.dataframe(mat_df, use_container_width=True, hide_index=True)

    with tab_recs:
        rec_df = build_procurement_recommendations(inv_risk_df, sup_risk_df, filtered_po)
        if rec_df.empty:
            render_empty_state("No procurement recommendations for the selected filters.")
        else:
            st.dataframe(rec_df, use_container_width=True, hide_index=True)
            st.download_button(
                label="⬇️ Download Recommendations CSV",
                data=rec_df.to_csv(index=False).encode("utf-8"),
                file_name="procurement_recommendations.csv",
                mime="text/csv",
            )

    st.caption(f"Data as of {REPORTING_DATE}")


if __name__ == "__main__":
    st.set_page_config(page_title="Procurement & Reconciliation · Supplier Risk Optimizer", page_icon="🛒", layout="wide")
    from dashboard.components.styles import inject_styles
    inject_styles()
    render_page()
