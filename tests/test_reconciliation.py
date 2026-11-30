"""
test_reconciliation.py
======================
Automated tests for Phase 4: Data Reconciliation Engine.

Covers all required scenarios:
    - Single receipt against a PO
    - Multiple receipts against a PO (cumulative completion date)
    - Partial delivery
    - Complete delivery (on-time)
    - Late delivery
    - Over-receipt
    - Rejected quantity calculation (single and multiple additive inspections)
    - Rejected quantity exceeding received quantity
    - Unmatched PO (unknown supplier)
    - Unmatched receipt (unknown PO)
    - Unmatched inspection (unknown receipt)
    - Unmatched material (inventory vs demand vs PO)
    - No quantity multiplication from many-to-many joins
    - Real processed dataset reconciliation & total verification
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_PROCESSED_DIR
from src.reconciliation import (
    reconcile_materials,
    reconcile_purchase_orders,
    run_reconciliation,
)


def _base_suppliers():
    return pd.DataFrame([
        {"supplier_id": "SUP001", "supplier_name": "Acme Metals", "location": "Mumbai"},
    ])


def _base_inventory():
    return pd.DataFrame([
        {"material_id": "MAT001", "material_name": "Steel Rod", "available_qty": 100.0, "as_of_date": "2025-06-30"},
    ])


def _base_demand():
    return pd.DataFrame([
        {"material_id": "MAT001", "daily_demand": 10.0, "as_of_date": "2025-06-30"},
    ])


class TestPOReconciliationScenarios:
    """Small hand-calculated fixtures for every PO/receipt/inspection case."""

    def test_single_receipt_complete_on_time(self):
        pos = pd.DataFrame([{
            "po_id": "PO001", "supplier_id": "SUP001", "material_id": "MAT001",
            "ordered_qty": 100.0, "order_date": "2025-01-01", "expected_date": "2025-01-15",
        }])
        recs = pd.DataFrame([{
            "receipt_id": "REC001", "po_id": "PO001", "received_qty": 100.0, "receipt_date": "2025-01-10",
        }])
        insps = pd.DataFrame(columns=["inspection_id", "receipt_id", "rejected_qty", "inspection_date"])

        df, issues = reconcile_purchase_orders(_base_suppliers(), pos, recs, insps)
        row = df.iloc[0]
        assert len(issues) == 0
        assert row["received_qty_total"] == 100.0
        assert row["accepted_qty"] == 100.0
        assert row["pending_qty"] == 0.0
        assert row["over_received_qty"] == 0.0
        assert row["completion_date"] == "2025-01-10"
        assert row["is_on_time"] == True
        assert row["is_overdue"] == False
        assert row["status"] == "Complete"
        assert row["receipt_ids"] == "REC001"

    def test_multiple_receipts_cumulative_completion_late(self):
        pos = pd.DataFrame([{
            "po_id": "PO002", "supplier_id": "SUP001", "material_id": "MAT001",
            "ordered_qty": 100.0, "order_date": "2025-01-01", "expected_date": "2025-01-15",
        }])
        recs = pd.DataFrame([
            {"receipt_id": "REC001", "po_id": "PO002", "received_qty": 40.0, "receipt_date": "2025-01-10"},
            {"receipt_id": "REC002", "po_id": "PO002", "received_qty": 60.0, "receipt_date": "2025-01-20"},
        ])
        insps = pd.DataFrame(columns=["inspection_id", "receipt_id", "rejected_qty", "inspection_date"])

        df, _ = reconcile_purchase_orders(_base_suppliers(), pos, recs, insps)
        row = df.iloc[0]
        assert row["received_qty_total"] == 100.0
        assert row["receipt_count"] == 2
        assert row["completion_date"] == "2025-01-20"
        assert row["is_on_time"] == False
        assert row["is_overdue"] == False  # Complete PO is never overdue
        assert row["receipt_ids"] == "REC001,REC002"

    def test_partial_delivery_and_overdue_check(self):
        pos = pd.DataFrame([
            # Expected before reporting date -> Overdue
            {"po_id": "PO003", "supplier_id": "SUP001", "material_id": "MAT001",
             "ordered_qty": 100.0, "order_date": "2025-01-01", "expected_date": "2025-02-01"},
            # Expected after reporting date -> Partial
            {"po_id": "PO004", "supplier_id": "SUP001", "material_id": "MAT001",
             "ordered_qty": 100.0, "order_date": "2025-06-01", "expected_date": "2025-07-15"},
        ])
        recs = pd.DataFrame([
            {"receipt_id": "REC001", "po_id": "PO003", "received_qty": 30.0, "receipt_date": "2025-01-20"},
            {"receipt_id": "REC002", "po_id": "PO004", "received_qty": 50.0, "receipt_date": "2025-06-15"},
        ])
        insps = pd.DataFrame(columns=["inspection_id", "receipt_id", "rejected_qty", "inspection_date"])

        df, _ = reconcile_purchase_orders(
            _base_suppliers(), pos, recs, insps, reporting_date="2025-06-30"
        )
        r3 = df[df["po_id"] == "PO003"].iloc[0]
        r4 = df[df["po_id"] == "PO004"].iloc[0]

        assert r3["pending_qty"] == 70.0
        assert r3["status"] == "Overdue"
        assert r3["is_overdue"] == True
        assert pd.isna(r3["completion_date"])

        assert r4["pending_qty"] == 50.0
        assert r4["status"] == "Partial"
        assert r4["is_overdue"] == False

    def test_over_receipt(self):
        pos = pd.DataFrame([{
            "po_id": "PO005", "supplier_id": "SUP001", "material_id": "MAT001",
            "ordered_qty": 100.0, "order_date": "2025-01-01", "expected_date": "2025-01-20",
        }])
        recs = pd.DataFrame([{
            "receipt_id": "REC001", "po_id": "PO005", "received_qty": 115.0, "receipt_date": "2025-01-18",
        }])
        insps = pd.DataFrame(columns=["inspection_id", "receipt_id", "rejected_qty", "inspection_date"])

        df, _ = reconcile_purchase_orders(_base_suppliers(), pos, recs, insps)
        row = df.iloc[0]
        assert row["pending_qty"] == 0.0  # Never negative
        assert row["over_received_qty"] == 15.0
        assert row["status"] == "Discrepancy"

    def test_multiple_additive_inspections_no_quantity_multiplication(self):
        """
        1 PO (ordered 100) -> 2 receipts (60 + 40 = 100) -> 2 inspections on REC001 (3 + 2 = 5).
        Received total MUST remain 100 (NOT 160 from join multiplication!).
        """
        pos = pd.DataFrame([{
            "po_id": "PO006", "supplier_id": "SUP001", "material_id": "MAT001",
            "ordered_qty": 100.0, "order_date": "2025-01-01", "expected_date": "2025-01-20",
        }])
        recs = pd.DataFrame([
            {"receipt_id": "REC001", "po_id": "PO006", "received_qty": 60.0, "receipt_date": "2025-01-10"},
            {"receipt_id": "REC002", "po_id": "PO006", "received_qty": 40.0, "receipt_date": "2025-01-12"},
        ])
        insps = pd.DataFrame([
            {"inspection_id": "INS001", "receipt_id": "REC001", "rejected_qty": 3.0, "inspection_date": "2025-01-11"},
            {"inspection_id": "INS002", "receipt_id": "REC001", "rejected_qty": 2.0, "inspection_date": "2025-01-12"},
        ])

        df, _ = reconcile_purchase_orders(_base_suppliers(), pos, recs, insps)
        row = df.iloc[0]
        assert row["received_qty_total"] == 100.0
        assert row["rejected_qty_total"] == 5.0
        assert row["accepted_qty"] == 95.0
        assert row["inspection_ids"] == "INS001,INS002"
        assert row["status"] == "Discrepancy"

    def test_rejected_exceeds_received_flagged(self):
        pos = pd.DataFrame([{
            "po_id": "PO007", "supplier_id": "SUP001", "material_id": "MAT001",
            "ordered_qty": 50.0, "order_date": "2025-01-01", "expected_date": "2025-01-20",
        }])
        recs = pd.DataFrame([{
            "receipt_id": "REC001", "po_id": "PO007", "received_qty": 20.0, "receipt_date": "2025-01-10",
        }])
        insps = pd.DataFrame([{
            "inspection_id": "INS001", "receipt_id": "REC001", "rejected_qty": 25.0, "inspection_date": "2025-01-11",
        }])

        df, issues = reconcile_purchase_orders(_base_suppliers(), pos, recs, insps)
        row = df.iloc[0]
        assert row["accepted_qty"] == 0.0  # Clipped at 0
        assert row["has_rejection_anomaly"] == True
        assert any(i["issue_type"] == "Rejected Exceeds Received" for i in issues)

    def test_unmatched_po_supplier_receipt_and_inspection(self):
        pos = pd.DataFrame([{
            "po_id": "PO008", "supplier_id": "SUP999", "material_id": "MAT001",
            "ordered_qty": 50.0, "order_date": "2025-01-01", "expected_date": "2025-01-20",
        }])
        recs = pd.DataFrame([
            {"receipt_id": "REC001", "po_id": "PO008", "received_qty": 50.0, "receipt_date": "2025-01-10"},
            {"receipt_id": "REC999", "po_id": "PO_UNKNOWN", "received_qty": 10.0, "receipt_date": "2025-01-10"},
        ])
        insps = pd.DataFrame([
            {"inspection_id": "INS999", "receipt_id": "REC_UNKNOWN", "rejected_qty": 1.0, "inspection_date": "2025-01-11"},
        ])

        df, issues = reconcile_purchase_orders(_base_suppliers(), pos, recs, insps)
        assert df.iloc[0]["supplier_matched"] == False
        issue_types = {i["issue_type"] for i in issues}
        assert "Unknown Supplier" in issue_types
        assert "Unmatched Receipt" in issue_types
        assert "Unmatched Inspection" in issue_types


class TestMaterialReconciliation:
    """Tests for material-level reconciliation across inventory, demand, and POs."""

    def test_unmatched_materials_flagged(self):
        inv = pd.DataFrame([
            {"material_id": "MAT001", "material_name": "Steel", "available_qty": 100.0, "as_of_date": "2025-06-30"},
            {"material_id": "MAT_ONLY_INV", "material_name": "Copper", "available_qty": 50.0, "as_of_date": "2025-06-30"},
        ])
        dem = pd.DataFrame([
            {"material_id": "MAT001", "daily_demand": 10.0, "as_of_date": "2025-06-29"},  # date mismatch
            {"material_id": "MAT_ONLY_DEM", "daily_demand": 5.0, "as_of_date": "2025-06-30"},
        ])
        rec_pos = pd.DataFrame([{
            "po_id": "PO001", "material_id": "MAT_ONLY_PO",
            "ordered_qty": 20.0, "received_qty_total": 20.0,
            "rejected_qty_total": 0.0, "accepted_qty": 20.0, "pending_qty": 0.0,
        }])

        mat_df, issues = reconcile_materials(inv, dem, rec_pos)
        assert len(mat_df) == 3
        m1 = mat_df[mat_df["material_id"] == "MAT001"].iloc[0]
        assert m1["as_of_date_mismatch"] == True
        assert len([i for i in issues if i["issue_type"] == "Unmatched Material"]) == 3


class TestRealProcessedReconciliation:
    """Verifies reconciliation on the actual Phase 3 processed datasets."""

    def test_totals_reconcile_to_cleaned_sources(self):
        result = run_reconciliation(processed_dir=DATA_PROCESSED_DIR)
        rec_pos = result["reconciled_purchase_orders"]
        rec_mats = result["reconciled_materials"]

        clean_pos = pd.read_csv(DATA_PROCESSED_DIR / "purchase_orders.csv")
        clean_recs = pd.read_csv(DATA_PROCESSED_DIR / "receipts.csv")
        clean_insps = pd.read_csv(DATA_PROCESSED_DIR / "inspections.csv")

        assert len(rec_pos) == len(clean_pos)
        assert len(rec_mats) == 20
        assert rec_pos["ordered_qty"].sum() == pytest.approx(clean_pos["ordered_qty"].sum())
        assert rec_pos["received_qty_total"].sum() == pytest.approx(clean_recs["received_qty"].sum())
        assert rec_pos["rejected_qty_total"].sum() == pytest.approx(clean_insps["rejected_qty"].sum())

        assert (DATA_PROCESSED_DIR / "reconciled_purchase_orders.csv").exists()
        assert (DATA_PROCESSED_DIR / "reconciled_materials.csv").exists()
        assert (DATA_PROCESSED_DIR / "reconciliation_issues.csv").exists()
