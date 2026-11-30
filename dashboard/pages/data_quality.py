"""
dashboard/pages/data_quality.py
----------------------------------
Data Quality & Sources page — data pipeline quality metrics, quarantine
inspection, reconciliation issues, and live SQLite table explorer.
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
    render_info_box,
    render_empty_state,
)
from dashboard.components.data_loader import (
    load_data_quality_report,
    load_quarantine_data,
    load_reconciliation_issues,
    get_db_counts,
    load_db_table,
)
from dashboard.components.charts import (
    plot_data_quality_chart,
    empty_chart_placeholder,
)


def render_page() -> None:
    """Render the interactive Data Quality & Sources page."""
    render_page_header(
        title="Data Quality & Sources",
        icon="🗂️",
        description="Data cleaning audit, quarantined records, and live SQLite database explorer",
    )

    with st.spinner("Loading data quality metrics and database counts..."):
        quality_df = load_data_quality_report()
        db_counts = get_db_counts()
        issues_df = load_reconciliation_issues()

    # ── Summary KPI cards ─────────────────────────────────────────────────
    if not quality_df.empty:
        total_raw = int(quality_df["original_row_count"].sum())
        total_cleaned = int(quality_df["cleaned_row_count"].sum())
        total_rejected = total_raw - total_cleaned
        pct_clean = round(total_cleaned / total_raw * 100, 1) if total_raw > 0 else 0

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            render_metric_card(
                "Total Raw Records",
                f"{total_raw:,}",
                help_text="Across 6 source CSVs",
                target_page="Overview",
                arrow_help="Open Overview",
            )
        with col2:
            render_metric_card(
                "Cleaned Records",
                f"{total_cleaned:,}",
                status="Healthy" if total_cleaned > 0 else "Critical",
                target_page="Procurement & Reconciliation",
                arrow_help="Open Procurement & Reconciliation",
            )
        with col3:
            render_metric_card(
                "Quarantined Records",
                f"{total_rejected:,}",
                status="Warning" if total_rejected > 0 else "Healthy",
                help_text="Duplicates + invalid + unmatched",
                target_page="Alerts & Evidence",
                arrow_help="Open Alerts & Evidence",
            )
        with col4:
            render_metric_card(
                "Data Quality Rate",
                f"{pct_clean}%",
                status="Healthy" if pct_clean >= 95 else "Warning",
                target_page="Supplier Scorecard",
                arrow_help="Open Supplier Scorecard",
            )

    render_info_box(
        "<strong>📐 Pipeline Lineage:</strong> &nbsp;"
        "Raw CSV (<code>data/raw/</code>) → Ingestion → Cleaning "
        "→ <strong>Processed</strong> (<code>data/processed/</code>) or <strong>Quarantine</strong> (<code>data/quarantine/</code>) "
        "→ Reconciliation → SQLite DB (<code>database/supplier_risk.db</code>) → Analytics → Dashboard"
    )

    # ── Tabs ──────────────────────────────────────────────────────────────
    tab_report, tab_add, tab_quarantine, tab_db, tab_issues = st.tabs([
        "📊 Quality Report",
        "➕ Add / Manage Data",
        "🚧 Quarantine Inspector",
        "🗃️ Live SQLite Explorer",
        "⚠️ Reconciliation Issues",
    ])

    with tab_add:
        from dashboard.components.data_entry_forms import (
            render_add_inventory_form,
            render_add_po_form,
            render_add_supplier_form,
            render_reset_baseline_button,
        )

        st.markdown("#### ➕ Add Live Records to Pipeline & SQLite")
        st.caption(
            "Records added here are saved to data/raw/, validated through Cleaning → Reconciliation → "
            "SQLite → Analytics, and immediately reflected across all dashboard pages."
        )
        entry_mode = st.radio(
            "Select record type to add:",
            ["🏭 Add Supplier", "📦 Add / Update Inventory & Demand", "🛒 Add Purchase Order"],
            horizontal=True,
            key="dq_entry_mode",
        )
        if entry_mode == "🏭 Add Supplier":
            render_add_supplier_form(key_prefix="dq_sup")
        elif entry_mode == "📦 Add / Update Inventory & Demand":
            render_add_inventory_form(key_prefix="dq_inv")
        else:
            render_add_po_form(key_prefix="dq_po")

        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
        render_reset_baseline_button(key="dq_reset_baseline")

    with tab_report:
        if quality_df.empty:
            render_empty_state("Data quality report not found. Run: python -m src.run_pipeline")
        else:
            fig_dq = plot_data_quality_chart(quality_df)
            if fig_dq is not None:
                st.plotly_chart(fig_dq, use_container_width=True)
            else:
                empty_chart_placeholder("Quality chart unavailable.")

            display_col_map = {
                "dataset": "Dataset",
                "original_row_count": "Raw Rows",
                "cleaned_row_count": "Cleaned",
                "duplicate_count": "Duplicates",
                "missing_value_count": "Missing Values",
                "invalid_record_count": "Invalid Records",
                "unmatched_identifier_count": "Unmatched IDs",
            }
            cols_to_show = [c for c in display_col_map if c in quality_df.columns]
            display_df = quality_df[cols_to_show].rename(columns=display_col_map)
            st.dataframe(display_df, use_container_width=True, hide_index=True)

    with tab_quarantine:
        dataset_options = [
            "receipts",
            "purchase_orders",
            "inspections",
            "suppliers",
            "inventory",
            "production_demand",
        ]
        chosen_ds = st.selectbox("Select dataset quarantine file:", dataset_options)
        q_df = load_quarantine_data(chosen_ds)
        if q_df.empty:
            render_empty_state(f"No quarantined records in data/quarantine/{chosen_ds}_quarantine.csv.")
        else:
            st.dataframe(q_df, use_container_width=True, hide_index=True)
            st.caption(f"Showing {len(q_df)} quarantined records for '{chosen_ds}'.")

    with tab_db:
        if not db_counts:
            render_empty_state("SQLite database counts unavailable.")
        else:
            table_names = list(db_counts.keys())
            chosen_table = st.selectbox(
                "Select a SQLite table to inspect live rows:",
                table_names,
                format_func=lambda t: f"{t} ({db_counts[t]} rows)",
            )
            table_df = load_db_table(chosen_table)
            if table_df.empty:
                render_empty_state(f"Table '{chosen_table}' has 0 rows.")
            else:
                st.dataframe(table_df.head(100), use_container_width=True, hide_index=True)
                st.caption(f"Showing up to 100 of {len(table_df)} rows from SQLite table '{chosen_table}'.")

    with tab_issues:
        if issues_df.empty:
            render_empty_state("0 reconciliation issues detected across cleaned datasets.")
        else:
            st.dataframe(issues_df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    st.set_page_config(page_title="Data Quality & Sources · Supplier Risk Optimizer", page_icon="🗂️", layout="wide")
    from dashboard.components.styles import inject_styles
    inject_styles()
    render_page()
