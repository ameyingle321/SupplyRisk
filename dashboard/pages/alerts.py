"""
dashboard/pages/alerts.py
----------------------------
Alerts & Evidence page — interactive alert filtering and source-record drill-down.

Integrates directly with src/exports.py:
  - get_alert_evidence() returns the exact underlying POs or inventory rows
  - export_dataframe_to_csv() exports evidence to exports/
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
    render_empty_state,
    render_info_box,
)
from dashboard.components.data_loader import (
    load_alerts,
    load_reconciled_purchase_orders,
    load_inventory_risk,
)
from dashboard.components.filters import (
    risk_level_filter,
    search_text_filter,
    filter_by_search,
)
from src.exports import get_alert_evidence, export_dataframe_to_csv
from src.config import REPORTING_DATE


def render_page() -> None:
    """Render the interactive Alerts & Evidence page."""
    render_page_header(
        title="Alerts & Evidence",
        icon="🔔",
        description="Traceable supplier, inventory, and discrepancy alerts with source-record drill-down",
    )

    with st.spinner("Loading alerts and source evidence..."):
        alerts_df = load_alerts()
        po_df = load_reconciled_purchase_orders()
        inv_df = load_inventory_risk()

    if alerts_df.empty:
        render_empty_state(
            "No alerts found. Either all metrics are healthy or the pipeline has not been run yet."
        )
        return

    # ── Filters ───────────────────────────────────────────────────────────
    f_col1, f_col2, f_col3 = st.columns(3)
    with f_col1:
        selected_severities = risk_level_filter(
            alerts_df,
            column="severity",
            label="Filter by Severity",
            key="alert_sev_filter",
        )
    with f_col2:
        selected_types = risk_level_filter(
            alerts_df,
            column="alert_type",
            label="Filter by Alert Type",
            key="alert_type_filter",
        )
    with f_col3:
        query = search_text_filter(
            label="Search Entity / Explanation",
            placeholder="e.g. SUP-001, MAT-003, OTD...",
            key="alert_search_filter",
        )

    filtered_alerts = alerts_df[
        alerts_df["severity"].isin(selected_severities)
        & alerts_df["alert_type"].isin(selected_types)
    ].copy()
    filtered_alerts = filter_by_search(
        filtered_alerts,
        query,
        ["alert_id", "entity_id", "entity_name", "explanation"],
    )

    severity_order = {"Critical": 0, "Warning": 1}
    if not filtered_alerts.empty:
        filtered_alerts = filtered_alerts.sort_values(
            by="severity",
            key=lambda col: col.map(lambda x: severity_order.get(x, 99)),
        ).reset_index(drop=True)

    # ── KPI Cards ─────────────────────────────────────────────────────────
    critical_count = int((filtered_alerts["severity"] == "Critical").sum()) if not filtered_alerts.empty else 0
    warning_count = int((filtered_alerts["severity"] == "Warning").sum()) if not filtered_alerts.empty else 0
    entities_count = filtered_alerts["entity_id"].nunique() if not filtered_alerts.empty else 0

    all_sevs = alerts_df["severity"].dropna().astype(str).unique().tolist()
    all_types = alerts_df["alert_type"].dropna().astype(str).unique().tolist()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card(
            "Filtered Alerts",
            str(len(filtered_alerts)),
            delta=f"{len(alerts_df)} total",
            preset_state={"alert_sev_filter": all_sevs, "alert_type_filter": all_types},
            arrow_help="Reset filters to show all alerts",
        )
    with col2:
        render_metric_card(
            "Critical Alerts",
            str(critical_count),
            status="Critical" if critical_count > 0 else "Healthy",
            help_text="Require immediate action",
            preset_state={"alert_sev_filter": [s for s in ["Critical"] if s in all_sevs]},
            arrow_help="Filter to Critical alerts only",
        )
    with col3:
        render_metric_card(
            "Warning Alerts",
            str(warning_count),
            status="Warning" if warning_count > 0 else "Healthy",
            help_text="Monitor closely",
            preset_state={"alert_sev_filter": [s for s in ["Warning"] if s in all_sevs]},
            arrow_help="Filter to Warning alerts only",
        )
    with col4:
        render_metric_card(
            "Entities Affected",
            str(entities_count),
            target_page="Supplier Scorecard",
            arrow_help="Open Supplier Scorecard",
        )

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    if filtered_alerts.empty:
        render_empty_state("No alerts match the selected filters.")
        return

    # ── Alerts Table ──────────────────────────────────────────────────────
    st.markdown("#### 📋 Alerts List")
    display_col_map = {
        "alert_id": "Alert ID",
        "severity": "Severity",
        "alert_type": "Alert Type",
        "entity_type": "Entity Type",
        "entity_id": "Entity ID",
        "entity_name": "Entity Name",
        "explanation": "Explanation",
        "calculation_inputs": "Calculation Inputs",
        "source_record_ids": "Source IDs",
    }
    cols_to_show = [c for c in display_col_map if c in filtered_alerts.columns]
    display_df = filtered_alerts[cols_to_show].rename(columns=display_col_map)
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── Interactive Alert Evidence Drill-Down ─────────────────────────────
    st.markdown("#### 🔍 Alert Evidence Drill-Down")
    alert_labels = [
        f"{row['alert_id']} | {row['severity']} | {row['alert_type']} — {row['entity_name']}"
        for _, row in filtered_alerts.iterrows()
    ]
    selected_idx = st.selectbox(
        "Select an alert to inspect the exact source records that triggered it:",
        range(len(alert_labels)),
        format_func=lambda i: alert_labels[i],
    )

    alert_row = filtered_alerts.iloc[selected_idx]
    badge_html = render_status_badge(str(alert_row["severity"]), str(alert_row["severity"]))
    render_info_box(
        f"<strong>{alert_row['alert_id']}</strong> &nbsp; {badge_html}<br><br>"
        f"<strong>Explanation:</strong> {alert_row.get('explanation', '')}<br>"
        f"<strong>Calculation Inputs:</strong> {alert_row.get('calculation_inputs', '')}<br>"
        f"<strong>Source Record IDs:</strong> <code>{alert_row.get('source_record_ids', '')}</code>"
    )

    evidence_df = get_alert_evidence(alert_row, po_df, inv_df)
    if evidence_df.empty:
        render_empty_state("No matching source records found for this alert.")
    else:
        st.dataframe(evidence_df, use_container_width=True, hide_index=True)

        b_col1, b_col2 = st.columns([1, 3])
        with b_col1:
            st.download_button(
                label="⬇️ Download Evidence CSV",
                data=evidence_df.to_csv(index=False).encode("utf-8"),
                file_name=f"evidence_{alert_row['alert_id']}.csv",
                mime="text/csv",
            )
        with b_col2:
            if st.button(f"💾 Save Evidence to exports/evidence_{alert_row['alert_id']}.csv"):
                out_path = export_dataframe_to_csv(
                    evidence_df,
                    f"evidence_{alert_row['alert_id']}.csv",
                )
                st.success(f"Saved evidence to {out_path}")

    st.caption(f"Data as of {REPORTING_DATE}")


if __name__ == "__main__":
    st.set_page_config(page_title="Alerts & Evidence · Supplier Risk Optimizer", page_icon="🔔", layout="wide")
    from dashboard.components.styles import inject_styles
    inject_styles()
    render_page()
