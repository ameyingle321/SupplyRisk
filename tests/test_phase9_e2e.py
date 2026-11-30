"""
tests/test_phase9_e2e.py
--------------------------
Phase 9: End-to-End System Testing, Validation & Regression Checks.

Validates:
  1. SQLite database row counts match cleaned CSVs in data/processed/.
  2. analytics_summary.json totals match reconciled_purchase_orders.csv,
     supplier_risk_assessment.csv, inventory_risk.csv, and alerts.csv.
  3. Supplier risk and inventory risk classifications strictly obey config thresholds.
  4. Procurement recommendations handle NaN inputs safely (bug fix verification).
  5. Responsive CSS rules are present in styles.py.
  6. Interactive UI filters and empty states work across pages via Streamlit AppTest.
"""

import os
import sys
import pandas as pd
import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def test_database_and_processed_csv_consistency():
    """SQLite table counts must match the cleaned CSV row counts."""
    from src.config import DATA_PROCESSED_DIR, DATABASE_PATH
    from src.database import get_engine, get_table_counts

    engine = get_engine(str(DATABASE_PATH))
    counts = get_table_counts(engine)

    for name in [
        "suppliers",
        "purchase_orders",
        "receipts",
        "inspections",
        "inventory",
        "production_demand",
        "reconciliation_issues",
    ]:
        csv_df = pd.read_csv(DATA_PROCESSED_DIR / f"{name}.csv")
        assert counts[name] == len(csv_df), (
            f"Mismatch for '{name}': DB has {counts[name]} rows, CSV has {len(csv_df)}"
        )


def test_analytics_summary_matches_csv_outputs():
    """analytics_summary.json must match exact aggregations from processed CSVs."""
    from dashboard.components.data_loader import (
        load_analytics_summary,
        load_reconciled_purchase_orders,
        load_supplier_risk,
        load_inventory_risk,
        load_alerts,
    )

    summary = load_analytics_summary()
    po_df = load_reconciled_purchase_orders()
    sup_risk = load_supplier_risk()
    inv_risk = load_inventory_risk()
    alerts_df = load_alerts()

    proc = summary["procurement_totals"]
    assert proc["total_po_count"] == len(po_df)
    assert proc["completed_po_count"] == int(
        (po_df["received_qty_total"] >= po_df["ordered_qty"]).sum()
    )
    assert proc["overdue_po_count"] == int(po_df["is_overdue"].fillna(False).astype(bool).sum())
    assert proc["total_ordered_qty"] == pytest.approx(float(po_df["ordered_qty"].sum()))
    assert proc["total_received_qty"] == pytest.approx(float(po_df["received_qty_total"].sum()))
    assert proc["total_accepted_qty"] == pytest.approx(float(po_df["accepted_qty"].sum()))
    assert proc["total_rejected_qty"] == pytest.approx(float(po_df["rejected_qty_total"].sum()))
    assert proc["total_pending_qty"] == pytest.approx(float(po_df["pending_qty"].sum()))

    assert summary["supplier_risk_counts"] == sup_risk["risk_category"].value_counts().to_dict()
    assert summary["inventory_risk_counts"] == inv_risk["risk_level"].value_counts().to_dict()
    assert summary["alert_counts_by_severity"] == alerts_df["severity"].value_counts().to_dict()


def test_supplier_and_inventory_risk_thresholds_on_real_data():
    """Verify every High Risk supplier and Critical/Warning material obeys config rules."""
    from src.config import (
        SUPPLIER_OTD_CRITICAL,
        SUPPLIER_REJECTION_CRITICAL,
        SUPPLIER_REPEATED_DELAY_THRESHOLD,
        STOCK_COVER_CRITICAL_THRESHOLD,
        STOCK_COVER_WARNING_THRESHOLD,
    )
    from dashboard.components.data_loader import load_supplier_risk, load_inventory_risk

    sup_risk = load_supplier_risk()
    for _, row in sup_risk[sup_risk["risk_category"] == "High Risk"].iterrows():
        otd = row["on_time_delivery_pct"]
        rej = row["rejection_rate_pct"]
        delayed = int(row["delayed_po_count"])
        breached = (
            (pd.notna(otd) and float(otd) < SUPPLIER_OTD_CRITICAL)
            or (pd.notna(rej) and float(rej) > SUPPLIER_REJECTION_CRITICAL)
            or (delayed >= SUPPLIER_REPEATED_DELAY_THRESHOLD)
        )
        assert breached, f"Supplier {row['supplier_id']} marked High Risk without threshold breach"

    inv_risk = load_inventory_risk()
    for _, row in inv_risk.iterrows():
        level = row["risk_level"]
        cover = row["stock_cover_days"]
        if level == "Critical":
            assert float(cover) < STOCK_COVER_CRITICAL_THRESHOLD
        elif level == "Warning":
            assert STOCK_COVER_CRITICAL_THRESHOLD <= float(cover) < STOCK_COVER_WARNING_THRESHOLD
        elif level == "Healthy":
            assert float(cover) >= STOCK_COVER_WARNING_THRESHOLD
        elif level == "Unavailable":
            assert pd.isna(cover)


def test_recommendations_handles_nan_safely():
    """build_procurement_recommendations must not crash when numeric fields are NaN."""
    from dashboard.components.recommendations import build_procurement_recommendations

    inv_df = pd.DataFrame([
        {
            "material_id": "MAT-NAN",
            "material_name": "Test Material",
            "available_qty": float("nan"),
            "daily_demand": float("nan"),
            "stock_cover_days": float("nan"),
            "risk_level": "Critical",
            "pending_inbound_qty": float("nan"),
        }
    ])
    rec_df = build_procurement_recommendations(inv_df, pd.DataFrame(), pd.DataFrame())
    assert len(rec_df) == 1
    assert rec_df.iloc[0]["entity_id"] == "MAT-NAN"


def test_responsive_css_present():
    """styles.py must include @media (max-width: 768px) responsive rules."""
    from dashboard.components.styles import get_css_string

    css = get_css_string()
    assert "@media (max-width: 768px)" in css


def test_interactive_filters_and_empty_states_via_apptest():
    """Test interactive filtering and empty states across dashboard pages in AppTest."""
    from streamlit.testing.v1 import AppTest

    app_path = os.path.join(PROJECT_ROOT, "dashboard", "app.py")
    at = AppTest.from_file(app_path, default_timeout=15)
    at.run()

    # 1. Supplier Scorecard: clear risk filter to trigger empty state cleanly
    at.sidebar.radio(key="nav_selection").set_value("🏭  Supplier Scorecard").run()
    at.multiselect(key="sc_risk_filter").set_value([]).run()
    assert not at.exception
    assert not at.error

    # 2. Inventory & Shortage Risk: filter to Critical only
    at.sidebar.radio(key="nav_selection").set_value("📦  Inventory & Shortage Risk").run()
    at.multiselect(key="inv_risk_filter").set_value(["Critical"]).run()
    assert not at.exception
    assert not at.error

    # 3. Alerts & Evidence: filter to Critical severity only
    at.sidebar.radio(key="nav_selection").set_value("🔔  Alerts & Evidence").run()
    at.multiselect(key="alert_sev_filter").set_value(["Critical"]).run()
    assert not at.exception
    assert not at.error
