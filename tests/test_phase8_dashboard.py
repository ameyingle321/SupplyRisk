"""
tests/test_phase8_dashboard.py
--------------------------------
Tests for Phase 8: Dashboard Implementation and Backend Integration.

Covers:
  1. Plotly chart builders return valid Figure objects on real data and None on empty DataFrames.
  2. Procurement recommendations engine computes deterministic, traceable actions.
  3. Filter helper (filter_by_search) filters DataFrames accurately.
  4. Backend data loaders read SQLite tables, quarantine CSVs, and reconciled materials.
  5. Alert evidence drill-down integrates cleanly with src/exports.py.
  6. All 6 page modules execute without crashing when Streamlit is mocked/run via AppTest.
"""

import os
import sys
import pandas as pd
import plotly.graph_objects as go
import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ===========================================================================
# 1. Chart builders
# ===========================================================================

def test_charts_return_figures_on_real_data():
    """All Plotly chart functions must return a Figure when given real processed data."""
    from dashboard.components.data_loader import (
        load_supplier_risk,
        load_supplier_performance,
        load_inventory_risk,
        load_reconciled_purchase_orders,
        load_procurement_summary,
        load_data_quality_report,
    )
    from dashboard.components.charts import (
        plot_supplier_risk_donut,
        plot_inventory_risk_bar,
        plot_supplier_otd_chart,
        plot_supplier_rejection_chart,
        plot_inventory_stock_cover_chart,
        plot_po_status_chart,
        plot_procurement_by_supplier_chart,
        plot_data_quality_chart,
        plot_po_trend_area,
        plot_thin_donut_card,
        plot_segmented_gauge,
    )

    sup_risk = load_supplier_risk()
    sup_perf = load_supplier_performance()
    inv_risk = load_inventory_risk()
    pos = load_reconciled_purchase_orders()
    proc_sum = load_procurement_summary()
    dq = load_data_quality_report()

    assert isinstance(plot_supplier_risk_donut(sup_risk), go.Figure)
    assert isinstance(plot_inventory_risk_bar(inv_risk), go.Figure)
    assert isinstance(plot_supplier_otd_chart(sup_perf), go.Figure)
    assert isinstance(plot_supplier_rejection_chart(sup_perf), go.Figure)
    assert isinstance(plot_inventory_stock_cover_chart(inv_risk), go.Figure)
    assert isinstance(plot_po_status_chart(pos), go.Figure)
    assert isinstance(plot_procurement_by_supplier_chart(proc_sum), go.Figure)
    assert isinstance(plot_data_quality_chart(dq), go.Figure)
    assert isinstance(plot_po_trend_area(pos), go.Figure)
    assert isinstance(plot_thin_donut_card(pos), go.Figure)
    assert isinstance(plot_segmented_gauge(95.4), go.Figure)


def test_charts_return_none_on_empty_dataframe():
    """Chart builders must safely return None instead of crashing on empty DataFrames."""
    from dashboard.components.charts import (
        plot_supplier_risk_donut,
        plot_inventory_risk_bar,
        plot_supplier_otd_chart,
        plot_supplier_rejection_chart,
        plot_inventory_stock_cover_chart,
        plot_po_status_chart,
        plot_procurement_by_supplier_chart,
        plot_data_quality_chart,
    )

    empty = pd.DataFrame()
    assert plot_supplier_risk_donut(empty) is None
    assert plot_inventory_risk_bar(empty) is None
    assert plot_supplier_otd_chart(empty) is None
    assert plot_supplier_rejection_chart(empty) is None
    assert plot_inventory_stock_cover_chart(empty) is None
    assert plot_po_status_chart(empty) is None
    assert plot_procurement_by_supplier_chart(empty) is None
    assert plot_data_quality_chart(empty) is None


# ===========================================================================
# 2. Procurement recommendations engine
# ===========================================================================

def test_recommendations_engine_with_synthetic_inputs():
    """Verify deterministic reorder, supplier mitigation, and overdue PO recommendations."""
    from dashboard.components.recommendations import build_procurement_recommendations

    inv_df = pd.DataFrame([
        {
            "material_id": "MAT-001",
            "material_name": "Steel Sheet",
            "available_qty": 10.0,
            "daily_demand": 5.0,
            "stock_cover_days": 2.0,
            "risk_level": "Critical",
            "pending_inbound_qty": 0.0,
        },
        {
            "material_id": "MAT-002",
            "material_name": "Copper Wire",
            "available_qty": 100.0,
            "daily_demand": 5.0,
            "stock_cover_days": 20.0,
            "risk_level": "Healthy",
            "pending_inbound_qty": 0.0,
        },
    ])
    sup_df = pd.DataFrame([
        {
            "supplier_id": "SUP-001",
            "supplier_name": "Apex Metals",
            "risk_category": "High Risk",
            "risk_reasons": "OTD 45% < 60% (Critical)",
        },
        {
            "supplier_id": "SUP-002",
            "supplier_name": "Reliable Corp",
            "risk_category": "Low Risk",
            "risk_reasons": "Healthy",
        },
    ])
    po_df = pd.DataFrame([
        {
            "po_id": "PO-001",
            "supplier_id": "SUP-001",
            "supplier_name": "Apex Metals",
            "pending_qty": 25.0,
            "expected_date": "2025-06-15",
            "status": "Overdue",
            "is_overdue": True,
        }
    ])

    rec_df = build_procurement_recommendations(inv_df, sup_df, po_df, target_cover_days=14)
    assert len(rec_df) == 3
    assert set(rec_df["category"]) == {
        "Inventory Reorder",
        "Supplier Mitigation",
        "Overdue PO Follow-up",
    }
    inv_rec = rec_df[rec_df["category"] == "Inventory Reorder"].iloc[0]
    assert inv_rec["entity_id"] == "MAT-001"
    assert "60 units" in inv_rec["recommended_action"]  # 5*14 - 10 - 0 = 60


def test_recommendations_engine_on_real_data():
    """Real processed datasets must produce non-empty traceable recommendations."""
    from dashboard.components.data_loader import (
        load_inventory_risk,
        load_supplier_risk,
        load_reconciled_purchase_orders,
    )
    from dashboard.components.recommendations import build_procurement_recommendations

    rec_df = build_procurement_recommendations(
        load_inventory_risk(),
        load_supplier_risk(),
        load_reconciled_purchase_orders(),
    )
    assert not rec_df.empty
    assert list(rec_df.columns) == [
        "priority", "category", "entity_id",
        "entity_name", "recommended_action", "reason",
    ]


# ===========================================================================
# 3. Filter helpers & Backend Data Integration
# ===========================================================================

def test_filter_by_search():
    """filter_by_search should match case-insensitively across multiple columns."""
    from dashboard.components.filters import filter_by_search

    df = pd.DataFrame([
        {"material_id": "MAT-001", "material_name": "Steel Rod"},
        {"material_id": "MAT-002", "material_name": "Aluminum Plate"},
    ])
    res = filter_by_search(df, "steel", ["material_id", "material_name"])
    assert len(res) == 1
    assert res.iloc[0]["material_id"] == "MAT-001"

    res_all = filter_by_search(df, "", ["material_id", "material_name"])
    assert len(res_all) == 2


def test_backend_db_and_quarantine_loaders():
    """Verify Phase 8 loaders read live SQLite tables, quarantine CSVs, and reconciled materials."""
    from dashboard.components.data_loader import (
        load_db_table,
        load_quarantine_data,
        load_reconciled_materials,
        load_reconciliation_issues,
    )

    sup_tbl = load_db_table("suppliers")
    assert len(sup_tbl) == 10

    q_receipts = load_quarantine_data("receipts")
    assert not q_receipts.empty
    assert "quarantine_reason" in q_receipts.columns

    mats = load_reconciled_materials()
    assert len(mats) == 20

    issues = load_reconciliation_issues()
    assert isinstance(issues, pd.DataFrame)


def test_alert_evidence_integration():
    """Alert drill-down must return real source records via src.exports.get_alert_evidence."""
    from dashboard.components.data_loader import (
        load_alerts,
        load_reconciled_purchase_orders,
        load_inventory_risk,
    )
    from src.exports import get_alert_evidence

    alerts_df = load_alerts()
    po_df = load_reconciled_purchase_orders()
    inv_df = load_inventory_risk()

    assert not alerts_df.empty
    evidence = get_alert_evidence(alerts_df.iloc[0], po_df, inv_df)
    assert not evidence.empty


# ===========================================================================
# 4. End-to-End Streamlit AppTest Verification
# ===========================================================================

def test_streamlit_apptest_renders_without_exception():
    """Run dashboard/app.py across all 6 pages using Streamlit's AppTest harness."""
    from streamlit.testing.v1 import AppTest

    app_path = os.path.join(PROJECT_ROOT, "dashboard", "app.py")
    at = AppTest.from_file(app_path, default_timeout=15)
    at.run()

    assert not at.exception, f"Overview raised exception: {at.exception}"
    assert not at.error, f"Overview rendered error widget: {at.error}"

    expected_titles = [
        "Overview",
        "Supplier Scorecard",
        "Inventory & Shortage Risk",
        "Procurement & Reconciliation",
        "Alerts & Evidence",
        "Data Quality & Sources",
    ]

    # Navigate through all sidebar radio options and verify non-empty rendered content
    options = list(at.sidebar.radio(key="nav_selection").options)
    assert len(options) == 6

    for option, title in zip(options, expected_titles):
        at.sidebar.radio(key="nav_selection").set_value(option).run()
        assert not at.exception, f"Page '{option}' raised exception: {at.exception}"
        assert not at.error, f"Page '{option}' rendered error widget: {at.error}"
        all_md = "\n".join(m.value for m in at.markdown)
        assert title in all_md, f"Page title '{title}' missing when navigating to '{option}'"
        assert len(at.dataframe) >= 1, f"Page '{option}' rendered no dataframe content"

    # Switch back and forth multiple times to verify stable navigation
    at.sidebar.radio(key="nav_selection").set_value(options[0]).run()
    assert "Overview" in "\n".join(m.value for m in at.markdown)
    at.sidebar.radio(key="nav_selection").set_value(options[4]).run()
    assert "Alerts & Evidence" in "\n".join(m.value for m in at.markdown)
    at.sidebar.radio(key="nav_selection").set_value(options[0]).run()
    assert "Overview" in "\n".join(m.value for m in at.markdown)


@pytest.mark.parametrize(
    "filename,expected_title",
    [
        ("overview.py", "Overview"),
        ("supplier_scorecard.py", "Supplier Scorecard"),
        ("inventory.py", "Inventory & Shortage Risk"),
        ("procurement.py", "Procurement & Reconciliation"),
        ("alerts.py", "Alerts & Evidence"),
        ("data_quality.py", "Data Quality & Sources"),
    ],
)
def test_individual_page_scripts_render_standalone(filename, expected_title):
    """Each script in dashboard/pages/ must render full content when executed directly."""
    from streamlit.testing.v1 import AppTest

    page_path = os.path.join(PROJECT_ROOT, "dashboard", "pages", filename)
    at = AppTest.from_file(page_path, default_timeout=15)
    at.run()

    assert not at.exception, f"{filename} raised exception: {at.exception}"
    assert not at.error, f"{filename} rendered error widget: {at.error}"
    all_md = "\n".join(m.value for m in at.markdown)
    assert expected_title in all_md, f"Title '{expected_title}' missing when running {filename} standalone"
    assert len(at.dataframe) >= 1, f"{filename} rendered blank (no dataframe) when executed directly"


def test_sidebar_navigation_config_disables_duplicate_menu():
    """Verify .streamlit/config.toml sets showSidebarNavigation = false."""
    config_path = os.path.join(PROJECT_ROOT, ".streamlit", "config.toml")
    with open(config_path, "r") as f:
        text = f.read()
    assert "showSidebarNavigation = false" in text


def test_top_navbar_buttons_switch_all_pages():
    """Clicking each top navigation pill button must switch to that page cleanly."""
    from streamlit.testing.v1 import AppTest

    app_path = os.path.join(PROJECT_ROOT, "dashboard", "app.py")
    at = AppTest.from_file(app_path, default_timeout=15)
    at.run()

    expected_buttons = [
        ("top_nav_Supplier Scorecard", "Supplier Scorecard"),
        ("top_nav_Inventory & Shortage Risk", "Inventory & Shortage Risk"),
        ("top_nav_Procurement & Reconciliation", "Procurement & Reconciliation"),
        ("top_nav_Alerts & Evidence", "Alerts & Evidence"),
        ("top_nav_Data Quality & Sources", "Data Quality & Sources"),
        ("top_nav_Overview", "Overview"),
    ]
    for btn_key, expected_title in expected_buttons:
        at.button(key=btn_key).click().run()
        assert not at.exception, f"Clicking '{btn_key}' raised exception: {at.exception}"
        assert not at.error, f"Clicking '{btn_key}' rendered error: {at.error}"
        all_md = "\n".join(m.value for m in at.markdown)
        assert expected_title in all_md, f"Title '{expected_title}' missing after clicking '{btn_key}'"


def test_kpi_and_heatmap_arrows_work_everywhere():
    """Clicking ↗ arrows on Overview and detail pages must navigate or filter accurately."""
    from streamlit.testing.v1 import AppTest

    app_path = os.path.join(PROJECT_ROOT, "dashboard", "app.py")
    at = AppTest.from_file(app_path, default_timeout=15)
    at.run()

    # 1. Overview -> Total Purchase Orders arrow opens Procurement & Reconciliation
    at.button(key="arrow_btn_total_purchase_orders").click().run()
    assert not at.exception
    assert "Procurement & Reconciliation" in "\n".join(m.value for m in at.markdown)

    # 2. Procurement -> Overdue POs arrow filters status to ['Overdue'] (16 rows)
    at.button(key="arrow_btn_overdue_pos").click().run()
    assert not at.exception
    assert at.multiselect(key="proc_status_filter").value == ["Overdue"]
    assert len(at.dataframe[0].value) == 16

    # 3. Procurement -> Filtered POs arrow resets back to all POs (120 rows)
    at.button(key="arrow_btn_filtered_pos").click().run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 120

    # 4. Overview -> Heatmap arrow opens Supplier Scorecard
    at.button(key="top_nav_Overview").click().run()
    at.button(key="arrow_btn_heatmap").click().run()
    assert not at.exception
    assert "Supplier Scorecard" in "\n".join(m.value for m in at.markdown)

    # 5. Supplier Scorecard -> High Risk Suppliers arrow filters to ['High Risk']
    at.button(key="arrow_btn_high_risk_suppliers").click().run()
    assert not at.exception
    assert at.multiselect(key="sc_risk_filter").value == ["High Risk"]

    # 6. Inventory -> Critical Stock arrow filters to ['Critical']
    at.button(key="top_nav_Inventory & Shortage Risk").click().run()
    at.button(key="arrow_btn_critical_stock").click().run()
    assert not at.exception
    assert at.multiselect(key="inv_risk_filter").value == ["Critical"]

    # 7. Alerts -> Critical Alerts arrow filters to ['Critical']
    at.button(key="top_nav_Alerts & Evidence").click().run()
    at.button(key="arrow_btn_critical_alerts").click().run()
    assert not at.exception
    assert at.multiselect(key="alert_sev_filter").value == ["Critical"]

    # 8. Data Quality -> Total Raw Records arrow returns to Overview
    at.button(key="top_nav_Data Quality & Sources").click().run()
    at.button(key="arrow_btn_total_raw_records").click().run()
    assert not at.exception
    assert "Overview" in "\n".join(m.value for m in at.markdown)

    # 9. Top date popover quick-navigation buttons work cleanly
    at.button(key="popover_goto_dq").click().run()
    assert not at.exception
    assert "Data Quality & Sources" in "\n".join(m.value for m in at.markdown)

    at.button(key="popover_goto_proc").click().run()
    assert not at.exception
    assert "Procurement & Reconciliation" in "\n".join(m.value for m in at.markdown)

    # 10. Top Refresh button runs cleanly without errors
    at.button(key="top_refresh_btn").click().run()
    assert not at.exception
    assert not at.error

    # 11. Segmented gauge starts at -90 / 270 degrees (top arch, not upside-down)
    from dashboard.components.charts import plot_segmented_gauge, plot_supplier_otd_chart
    from dashboard.components.data_loader import load_supplier_performance
    gauge_fig = plot_segmented_gauge(95.0)
    assert gauge_fig.data[0].rotation in (-90, 270)

    # 12. Threshold annotations sit above bars (yref='paper', y >= 1.0) so they never overlap 100.0% bar text
    otd_fig = plot_supplier_otd_chart(load_supplier_performance())
    assert len(otd_fig.layout.annotations) >= 2
    for ann in otd_fig.layout.annotations:
        assert ann.yref == "paper" and ann.y >= 1.0
