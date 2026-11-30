"""
test_alerts.py
==============
Automated tests for Phase 6: Transparent Supplier Risk & Alert Detection
(src/risk_detection.py and src/exports.py).

Covers:
    - Supplier risk classifications (High, Medium, Low, Insufficient Data)
    - Traceable alert generation (Low Stock, Repeated Delay, High Rejection, Discrepancy)
    - No alerts generated from Unavailable/missing metrics
    - Alert evidence extraction matches source IDs
"""

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.exports import get_alert_evidence
from src.risk_detection import assess_supplier_risk, generate_alerts


class TestSupplierRiskClassification:
    """Tests for transparent rule-based supplier risk categories."""

    def test_high_medium_low_and_insufficient_data(self):
        perf = pd.DataFrame([
            # High Risk: OTD < 60% and 2 overdue POs
            {
                "supplier_id": "S1", "supplier_name": "Late Co",
                "completed_po_count": 4, "total_received_qty": 400.0, "delayed_po_count": 2,
                "on_time_delivery_pct": 50.0, "avg_lead_time_days": 20.0, "rejection_rate_pct": 2.0,
                "po_ids": "PO1,PO2,PO3,PO4", "overdue_po_ids": "PO5,PO6", "inspection_ids": "I1",
            },
            # Medium Risk: OTD 70% (between 60 and 80)
            {
                "supplier_id": "S2", "supplier_name": "Mid Co",
                "completed_po_count": 10, "total_received_qty": 1000.0, "delayed_po_count": 0,
                "on_time_delivery_pct": 70.0, "avg_lead_time_days": 12.0, "rejection_rate_pct": 1.0,
                "po_ids": "PO7", "overdue_po_ids": "", "inspection_ids": "I2",
            },
            # Low Risk: OTD 90%, rejection 1%, delayed 0
            {
                "supplier_id": "S3", "supplier_name": "Good Co",
                "completed_po_count": 10, "total_received_qty": 1000.0, "delayed_po_count": 0,
                "on_time_delivery_pct": 90.0, "avg_lead_time_days": 8.0, "rejection_rate_pct": 1.0,
                "po_ids": "PO8", "overdue_po_ids": "", "inspection_ids": "I3",
            },
            # Insufficient Data: no POs/receipts
            {
                "supplier_id": "S4", "supplier_name": "New Co",
                "completed_po_count": 0, "total_received_qty": 0.0, "delayed_po_count": 0,
                "on_time_delivery_pct": None, "avg_lead_time_days": None, "rejection_rate_pct": None,
                "po_ids": "", "overdue_po_ids": "", "inspection_ids": "",
            },
        ])

        risk = assess_supplier_risk(perf).set_index("supplier_id")
        assert risk.loc["S1", "risk_category"] == "High Risk"
        assert "OTD 50.0% < 60" in risk.loc["S1", "risk_reasons"]
        assert risk.loc["S2", "risk_category"] == "Medium Risk"
        assert risk.loc["S3", "risk_category"] == "Low Risk"
        assert risk.loc["S4", "risk_category"] == "Insufficient Data"


class TestAlertGenerationAndTraceability:
    """Tests for traceable alerts and evidence drill-down."""

    def test_alerts_generated_with_evidence_and_skip_unavailable(self):
        sup_risk = pd.DataFrame([
            {
                "supplier_id": "S1", "supplier_name": "Late Co", "risk_category": "High Risk",
                "delayed_po_count": 3, "rejection_rate_pct": 20.0,
                "po_ids": "PO1,PO2,PO3", "overdue_po_ids": "PO1,PO2,PO3", "inspection_ids": "I1,I2",
            },
        ])
        inv_risk = pd.DataFrame([
            {
                "material_id": "M1", "material_name": "Steel", "available_qty": 10.0,
                "daily_demand": 10.0, "stock_cover_days": 1.0, "risk_level": "Critical",
                "inventory_as_of_date": "2025-06-30", "po_ids": "PO1",
                "risk_reason": "Stock cover 1.0 days < 3 days threshold",
            },
            {
                "material_id": "M2", "material_name": "Idle Mat", "available_qty": 100.0,
                "daily_demand": 0.0, "stock_cover_days": None, "risk_level": "Unavailable",
                "inventory_as_of_date": "2025-06-30", "po_ids": "",
                "risk_reason": "Daily demand is zero",
            },
        ])
        pos = pd.DataFrame([
            {
                "po_id": "PO1", "supplier_id": "S1", "supplier_name": "Late Co",
                "ordered_qty": 100.0, "received_qty_total": 110.0, "rejected_qty_total": 0.0,
                "over_received_qty": 10.0, "has_rejection_anomaly": False,
                "last_receipt_date": "2025-06-15", "expected_date": "2025-06-10",
                "receipt_ids": "REC1",
            },
        ])
        issues = pd.DataFrame(columns=["issue_type", "entity_type", "entity_id", "related_id", "details"])

        alerts = generate_alerts(sup_risk, inv_risk, pos, issues)
        alert_types = set(alerts["alert_type"])

        assert "Low Stock" in alert_types
        assert "Repeated Delay" in alert_types
        assert "High Rejection" in alert_types
        assert "PO Discrepancy" in alert_types
        # M2 is Unavailable -> must NOT produce an alert
        assert "M2" not in set(alerts["entity_id"])

        # Evidence lookup for the Low Stock alert returns M1
        low_stock_alert = alerts[alerts["alert_type"] == "Low Stock"].iloc[0]
        evidence = get_alert_evidence(low_stock_alert, pos, inv_risk)
        assert len(evidence) == 1
        assert evidence.iloc[0]["material_id"] == "M1"
