"""
test_analytics.py
=================
Automated tests for Phase 6: Supplier Performance, Inventory Risk, and
Procurement Analytics (src/analytics.py).

Covers:
    - OTD calculations (including excluding incomplete POs)
    - On-time and late delivery
    - Multiple receipts completion date & lead time
    - Rejection rate, accepted & rejected quantities
    - Zero denominators & missing data
    - Stock-cover calculations & exact boundary thresholds (3, 7 days)
    - Zero daily demand -> Unavailable
    - Rejected stock excluded from available_qty & pending inbound kept separate
    - Procurement totals (with and without unit_cost)
    - Repeated analytics runs produce identical results
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.analytics import (
    calculate_inventory_risk,
    calculate_procurement_summary,
    calculate_supplier_performance,
    run_analytics_pipeline,
)
from src.config import DATA_PROCESSED_DIR, DATABASE_PATH


class TestSupplierPerformance:
    """Tests for OTD%, lead time, rejection rate, and zero denominators."""

    def test_otd_excludes_incomplete_pos_and_computes_lead_time(self):
        suppliers = pd.DataFrame([
            {"supplier_id": "SUP001", "supplier_name": "Acme"},
        ])
        pos = pd.DataFrame([
            # Completed on-time: 10 days lead time
            {
                "po_id": "PO1", "supplier_id": "SUP001", "material_id": "MAT1",
                "ordered_qty": 100.0, "order_date": "2025-01-01", "expected_date": "2025-01-15",
                "received_qty_total": 100.0, "rejected_qty_total": 5.0, "accepted_qty": 95.0,
                "pending_qty": 0.0, "over_received_qty": 0.0, "completion_date": "2025-01-11",
                "is_on_time": True, "is_overdue": False, "receipt_ids": "R1", "inspection_ids": "I1",
            },
            # Completed late (from multiple receipts): 20 days lead time
            {
                "po_id": "PO2", "supplier_id": "SUP001", "material_id": "MAT1",
                "ordered_qty": 100.0, "order_date": "2025-01-01", "expected_date": "2025-01-15",
                "received_qty_total": 100.0, "rejected_qty_total": 5.0, "accepted_qty": 95.0,
                "pending_qty": 0.0, "over_received_qty": 0.0, "completion_date": "2025-01-21",
                "is_on_time": False, "is_overdue": False, "receipt_ids": "R2,R3", "inspection_ids": "I2",
            },
            # Incomplete overdue PO -> MUST be excluded from OTD denominator
            {
                "po_id": "PO3", "supplier_id": "SUP001", "material_id": "MAT1",
                "ordered_qty": 100.0, "order_date": "2025-01-01", "expected_date": "2025-01-15",
                "received_qty_total": 50.0, "rejected_qty_total": 0.0, "accepted_qty": 50.0,
                "pending_qty": 50.0, "over_received_qty": 0.0, "completion_date": None,
                "is_on_time": None, "is_overdue": True, "receipt_ids": "R4", "inspection_ids": "",
            },
        ])

        perf = calculate_supplier_performance(suppliers, pos)
        row = perf.iloc[0]

        assert row["total_po_count"] == 3
        assert row["completed_po_count"] == 2
        assert row["pending_po_count"] == 1
        assert row["delayed_po_count"] == 1
        assert row["on_time_delivery_pct"] == 50.0      # 1 of 2 completed
        assert row["avg_lead_time_days"] == 15.0        # (10 + 20) / 2
        assert row["total_received_qty"] == 250.0
        assert row["total_rejected_qty"] == 10.0
        assert row["total_accepted_qty"] == 240.0
        assert row["rejection_rate_pct"] == 4.0         # 10 / 250 * 100

    def test_zero_denominators_return_none_not_zero(self):
        suppliers = pd.DataFrame([
            {"supplier_id": "SUP_NEW", "supplier_name": "New Supplier"},
        ])
        empty_pos = pd.DataFrame(columns=[
            "po_id", "supplier_id", "ordered_qty", "received_qty_total",
            "rejected_qty_total", "accepted_qty", "is_on_time", "is_overdue",
            "order_date", "completion_date", "receipt_ids", "inspection_ids",
        ])

        perf = calculate_supplier_performance(suppliers, empty_pos)
        row = perf.iloc[0]
        assert pd.isna(row["on_time_delivery_pct"])
        assert pd.isna(row["avg_lead_time_days"])
        assert pd.isna(row["rejection_rate_pct"])


class TestInventoryRisk:
    """Tests for stock cover, exact threshold boundaries, and zero demand."""

    def test_thresholds_and_zero_demand(self):
        materials = pd.DataFrame([
            # 2.9 days -> Critical (< 3)
            {"material_id": "M1", "material_name": "Mat 1", "available_qty": 29.0, "daily_demand": 10.0,
             "total_pending_qty": 50.0, "total_accepted_qty": 100.0, "po_ids": "PO1"},
            # Exactly 3.0 days -> Warning (3 <= x < 7)
            {"material_id": "M2", "material_name": "Mat 2", "available_qty": 30.0, "daily_demand": 10.0,
             "total_pending_qty": 0.0, "total_accepted_qty": 0.0, "po_ids": ""},
            # Exactly 7.0 days -> Healthy (>= 7)
            {"material_id": "M3", "material_name": "Mat 3", "available_qty": 70.0, "daily_demand": 10.0,
             "total_pending_qty": 0.0, "total_accepted_qty": 0.0, "po_ids": ""},
            # Zero demand -> Unavailable
            {"material_id": "M4", "material_name": "Mat 4", "available_qty": 100.0, "daily_demand": 0.0,
             "total_pending_qty": 20.0, "total_accepted_qty": 0.0, "po_ids": ""},
        ])

        inv = calculate_inventory_risk(materials)
        by_id = inv.set_index("material_id")

        # Notice M1 has pending_inbound_qty=50, which MUST NOT be added to available_qty=29
        assert by_id.loc["M1", "stock_cover_days"] == 2.9
        assert by_id.loc["M1", "risk_level"] == "Critical"
        assert by_id.loc["M1", "pending_inbound_qty"] == 50.0

        assert by_id.loc["M2", "stock_cover_days"] == 3.0
        assert by_id.loc["M2", "risk_level"] == "Warning"

        assert by_id.loc["M3", "stock_cover_days"] == 7.0
        assert by_id.loc["M3", "risk_level"] == "Healthy"

        assert pd.isna(by_id.loc["M4", "stock_cover_days"])
        assert by_id.loc["M4", "risk_level"] == "Unavailable"


class TestProcurementAndConsistency:
    """Tests for procurement totals and repeated run consistency."""

    def test_procurement_totals_with_and_without_unit_cost(self):
        pos = pd.DataFrame([
            {
                "po_id": "PO1", "supplier_id": "S1", "supplier_name": "Sup 1", "material_id": "M1",
                "ordered_qty": 10.0, "received_qty_total": 10.0, "accepted_qty": 9.0,
                "rejected_qty_total": 1.0, "pending_qty": 0.0, "over_received_qty": 0.0,
                "is_overdue": False, "unit_cost": 50.0,
            },
        ])
        res = calculate_procurement_summary(pos)
        assert res["totals"]["total_po_value"] == 500.0
        assert res["totals"]["po_value_available"] is True

        pos_no_cost = pos.drop(columns=["unit_cost"])
        res_no_cost = calculate_procurement_summary(pos_no_cost)
        assert res_no_cost["totals"]["total_po_value"] is None
        assert res_no_cost["totals"]["po_value_available"] is False

    def test_repeated_analytics_runs_are_consistent(self, tmp_path):
        out1 = tmp_path / "run1"
        out2 = tmp_path / "run2"
        r1 = run_analytics_pipeline(db_path=DATABASE_PATH, output_dir=out1)
        r2 = run_analytics_pipeline(db_path=DATABASE_PATH, output_dir=out2)

        assert r1["summary_payload"] == r2["summary_payload"]
        assert len(r1["supplier_performance"]) == 10
        assert len(r1["inventory_risk"]) == 20
        assert (out1 / "supplier_performance.csv").exists()
        assert (out1 / "supplier_risk_assessment.csv").exists()
        assert (out1 / "inventory_risk.csv").exists()
        assert (out1 / "procurement_summary.csv").exists()
        assert (out1 / "analytics_summary.json").exists()
