"""
dashboard/pages/overview.py
-----------------------------
Overview page — Obsidian-Violet Bento executive dashboard powered 100% by real data.
"""

import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st

from dashboard.components.kpi_cards import (
    render_page_header,
    render_metric_card,
    render_comparison_card,
    render_heatmap_card,
    render_purple_insight_card,
    render_error_state,
    render_empty_state,
)
from dashboard.components.data_loader import (
    load_analytics_summary,
    load_supplier_risk,
    load_inventory_risk,
    load_reconciled_purchase_orders,
    get_db_counts,
)
from dashboard.components.charts import (
    plot_po_trend_area,
    plot_thin_donut_card,
    plot_segmented_gauge,
    empty_chart_placeholder,
)
from dashboard.components.recommendations import build_procurement_recommendations
from src.config import REPORTING_DATE


def render_page() -> None:
    """Render the Bento Overview landing page with live backend data and charts."""
    render_page_header(
        title="Overview",
        icon="📊",
        description=f"SupplyRisk Procurement & Risk Intelligence · Data as of {REPORTING_DATE}",
    )

    with st.spinner("Loading dashboard intelligence..."):
        summary = load_analytics_summary()
        db_counts = get_db_counts()
        supplier_risk_df = load_supplier_risk()
        inventory_risk_df = load_inventory_risk()
        reconciled_pos_df = load_reconciled_purchase_orders()

    if not summary:
        render_error_state(
            "Could not load analytics summary. Please run: python -m src.run_pipeline"
        )
        return

    procurement = summary.get("procurement_totals", {})
    supplier_risk = summary.get("supplier_risk_counts", {})
    inventory_risk = summary.get("inventory_risk_counts", {})
    alert_counts = summary.get("alert_counts_by_severity", {})

    total_pos = int(procurement.get("total_po_count", 0) or 0)
    completed_pos = int(procurement.get("completed_po_count", 0) or 0)
    overdue_pos = int(procurement.get("overdue_po_count", 0) or 0)
    received_qty = float(procurement.get("total_received_qty", 0) or 0)
    accepted_qty = float(procurement.get("total_accepted_qty", 0) or 0)
    rejected_qty = float(procurement.get("total_rejected_qty", 0) or 0)
    po_value = procurement.get("total_po_value")

    acceptance_pct = (accepted_qty / received_qty * 100.0) if received_qty > 0 else 0.0
    rejection_pct = (rejected_qty / received_qty * 100.0) if received_qty > 0 else 0.0
    completed_pct = (completed_pos / total_pos * 100.0) if total_pos > 0 else 0.0
    overdue_pct = (overdue_pos / total_pos * 100.0) if total_pos > 0 else 0.0
    pending_pct = max(0.0, 100.0 - completed_pct - overdue_pct)

    high_risk_sups = int(supplier_risk.get("High Risk", 0) or 0)
    critical_mats = int(inventory_risk.get("Critical", 0) or 0)
    total_alerts = sum(alert_counts.values()) if alert_counts else 0
    critical_alerts = int(alert_counts.get("Critical", 0) or 0)
    supplier_count = db_counts.get("suppliers", len(supplier_risk_df))

    # ── Bento Rows 1 & 2: Left 3/4 (KPIs + Trend + Comparison) | Right 1/4 (Heatmap)
    left_main, right_tall = st.columns([2.75, 1.15])

    with left_main:
        k1, k2, k3 = st.columns(3)
        with k1:
            render_metric_card(
                title="Total Purchase Orders",
                value=str(total_pos),
                delta=f"+{completed_pos} Done",
                status="Healthy",
                icon="📦",
                target_page="Procurement & Reconciliation",
                arrow_help="Open Procurement & Reconciliation",
            )
        with k2:
            render_metric_card(
                title="Active Suppliers",
                value=str(supplier_count),
                delta=f"{high_risk_sups} High Risk",
                status="Critical" if high_risk_sups > 0 else "Healthy",
                icon="🏭",
                target_page="Supplier Scorecard",
                arrow_help="Open Supplier Scorecard",
            )
        with k3:
            render_metric_card(
                title="Active Alerts",
                value=str(total_alerts),
                delta=f"{critical_alerts} Critical",
                status="Critical" if critical_alerts > 0 else "Healthy",
                icon="🔔",
                target_page="Alerts & Evidence",
                arrow_help="Open Alerts & Evidence",
            )

        mid_left, mid_right = st.columns([1.45, 1.0])
        with mid_left:
            fig_trend = plot_po_trend_area(reconciled_pos_df)
            if fig_trend is not None:
                st.plotly_chart(fig_trend, use_container_width=True)
            else:
                empty_chart_placeholder("Order volume trend unavailable.")

        with mid_right:
            render_comparison_card(
                title="Quality vs Risk Comparison",
                left_value=f"{acceptance_pct:.0f}%",
                left_label="Accepted Qty",
                left_pct=acceptance_pct,
                right_value=f"{overdue_pct:.0f}%",
                right_label="Overdue POs",
                right_pct=max(12.0, overdue_pct * 3.0),
                note_text=(
                    f"{overdue_pos} POs are past {REPORTING_DATE} and "
                    f"{rejected_qty:,.0f} units were rejected."
                ),
            )

    with right_tall:
        render_heatmap_card(
            title="Supplier Risk Heatmap",
            supplier_risk_df=supplier_risk_df,
            completed_pct=completed_pct,
            pending_pct=pending_pct,
            overdue_pct=overdue_pct,
            forecast_note=(
                f"{high_risk_sups} suppliers show high risk across OTD, quality, or repeat delays."
            ),
        )

    # ── Bento Row 3: Purple Gradient Insight Card | Thin Donut | Segmented Gauge
    b1, b2, b3 = st.columns([1.0, 1.15, 1.0])

    with b1:
        val_display = f"₹{po_value / 1e7:.2f}Cr" if po_value else "N/A"
        filled_pills = max(1, min(10, round((completed_pos / max(1, total_pos)) * 10)))
        render_purple_insight_card(
            chip_label="💡 Insights",
            headline_html=(
                f'<span class="insight-highlight-pill">{critical_mats} Critical</span> materials and '
                f'<span class="insight-highlight-pill">{high_risk_sups} High-Risk</span> suppliers '
                f'flagged across {val_display} PO spend.'
            ),
            filled_blocks=filled_pills,
            total_blocks=10,
        )

    with b2:
        fig_donut = plot_thin_donut_card(reconciled_pos_df)
        if fig_donut is not None:
            st.plotly_chart(fig_donut, use_container_width=True)
        else:
            empty_chart_placeholder("Order breakdown chart unavailable.")

    with b3:
        fig_gauge = plot_segmented_gauge(
            score_pct=acceptance_pct,
            title="Material Acceptance Score",
            sub_label="Avg Acceptance",
        )
        st.plotly_chart(fig_gauge, use_container_width=True)

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── Bento Row 4: Top Recommendations + Spend & SQLite Summary ───────────
    rec_col, db_col = st.columns([2.0, 1.0])

    with rec_col:
        st.markdown("#### 💡 Top Priority Recommendations")
        rec_df = build_procurement_recommendations(
            inventory_risk_df, supplier_risk_df, reconciled_pos_df
        )
        if rec_df.empty:
            render_empty_state("No urgent procurement recommendations.")
        else:
            high_recs = rec_df[rec_df["priority"] == "High"]
            preview_df = high_recs.head(5) if not high_recs.empty else rec_df.head(5)
            st.dataframe(preview_df, use_container_width=True, hide_index=True)
            st.caption(f"Showing top {len(preview_df)} of {len(rec_df)} total actions.")

    with db_col:
        st.markdown("#### 🗃️ Live SQLite & Spend")
        po_val_str = f"₹{po_value:,.0f}" if po_value is not None else "Unavailable"
        render_metric_card(
            title="Total PO Spend",
            value=po_val_str,
            delta=f"{total_pos} POs",
            status="Healthy",
            icon="💰",
            target_page="Procurement & Reconciliation",
            arrow_help="View PO spend details in Procurement",
        )
        if db_counts:
            total_db_rows = sum(db_counts.values())
            render_metric_card(
                title="SQLite Records Loaded",
                value=f"{total_db_rows:,}",
                delta=f"{len(db_counts)} Tables",
                status="Healthy",
                icon="🗄️",
                target_page="Data Quality & Sources",
                arrow_help="Inspect live SQLite tables in Data Quality",
            )


if __name__ == "__main__":
    st.set_page_config(page_title="Overview · SupplyRisk Pro", page_icon="📊", layout="wide")
    from dashboard.components.styles import inject_styles
    inject_styles()
    render_page()
