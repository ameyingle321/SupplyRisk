"""
risk_detection.py
=================
Transparent, rule-based supplier risk assessment and traceable alert engine.

WHY THIS FILE EXISTS:
    Instead of using an opaque "black box" score, every risk classification
    and alert explains the exact rules, thresholds, calculation inputs, and
    source record IDs that triggered it.
"""

from typing import List

import pandas as pd

from src.config import (
    REPORTING_DATE,
    SUPPLIER_OTD_CRITICAL,
    SUPPLIER_OTD_WARNING,
    SUPPLIER_REJECTION_CRITICAL,
    SUPPLIER_REJECTION_WARNING,
    SUPPLIER_REPEATED_DELAY_THRESHOLD,
)


def assess_supplier_risk(
    supplier_perf_df: pd.DataFrame,
    otd_critical: float = SUPPLIER_OTD_CRITICAL,
    otd_warning: float = SUPPLIER_OTD_WARNING,
    rej_critical: float = SUPPLIER_REJECTION_CRITICAL,
    rej_warning: float = SUPPLIER_REJECTION_WARNING,
    repeated_delay_threshold: int = SUPPLIER_REPEATED_DELAY_THRESHOLD,
) -> pd.DataFrame:
    """
    Assigns a transparent risk category to each supplier based on documented
    thresholds in src/config.py.

    Rules:
        - Insufficient Data: 0 completed POs AND 0 received quantity.
        - High Risk: OTD% < otd_critical OR Rejection% > rej_critical
                     OR delayed_po_count >= repeated_delay_threshold.
        - Medium Risk: OTD% < otd_warning OR Rejection% > rej_warning (and no High triggers).
        - Low Risk: All available metrics within healthy thresholds.
    """
    rows = []

    for _, sup in supplier_perf_df.iterrows():
        completed = int(sup["completed_po_count"])
        received = float(sup["total_received_qty"])
        delayed = int(sup["delayed_po_count"])
        otd = sup["on_time_delivery_pct"]
        rej = sup["rejection_rate_pct"]

        high_reasons: List[str] = []
        med_reasons: List[str] = []

        if completed == 0 and received == 0 and delayed == 0:
            category = "Insufficient Data"
            reasons_text = "No completed POs, receipts, or overdue deliveries to evaluate"
        else:
            if otd is not None and not pd.isna(otd):
                if float(otd) < otd_critical:
                    high_reasons.append(f"OTD {otd}% < {otd_critical}% (Critical)")
                elif float(otd) < otd_warning:
                    med_reasons.append(f"OTD {otd}% < {otd_warning}% (Warning)")

            if rej is not None and not pd.isna(rej):
                if float(rej) > rej_critical:
                    high_reasons.append(f"Rejection rate {rej}% > {rej_critical}% (Critical)")
                elif float(rej) > rej_warning:
                    med_reasons.append(f"Rejection rate {rej}% > {rej_warning}% (Warning)")

            if delayed >= repeated_delay_threshold:
                high_reasons.append(
                    f"Repeated delays: {delayed} overdue POs >= {repeated_delay_threshold}"
                )

            if high_reasons:
                category = "High Risk"
                reasons_text = "; ".join(high_reasons + med_reasons)
            elif med_reasons:
                category = "Medium Risk"
                reasons_text = "; ".join(med_reasons)
            else:
                category = "Low Risk"
                reasons_text = "OTD, rejection rate, and delay counts are within healthy thresholds"

        rows.append({
            "supplier_id": sup["supplier_id"],
            "supplier_name": sup["supplier_name"],
            "risk_category": category,
            "on_time_delivery_pct": otd,
            "avg_lead_time_days": sup["avg_lead_time_days"],
            "rejection_rate_pct": rej,
            "completed_po_count": completed,
            "delayed_po_count": delayed,
            "risk_reasons": reasons_text,
            "po_ids": sup["po_ids"],
            "overdue_po_ids": sup["overdue_po_ids"],
            "inspection_ids": sup["inspection_ids"],
        })

    return pd.DataFrame(rows)


def generate_alerts(
    supplier_risk_df: pd.DataFrame,
    inventory_risk_df: pd.DataFrame,
    reconciled_pos_df: pd.DataFrame,
    reconciliation_issues_df: pd.DataFrame,
    reporting_date: str = REPORTING_DATE,
) -> pd.DataFrame:
    """
    Generates traceable alerts for:
        - Low Stock (Critical) and Stock Warning (Warning)
        - Repeated Supplier Delays
        - High Supplier Rejection Rate
        - PO/Receipt Discrepancy (over-receipt or rejection anomaly)
        - Unmatched Records (from reconciliation_issues)

    Every alert includes exact calculation inputs and source record IDs.
    """
    alerts: List[dict] = []
    counter = 1

    def _next_id() -> str:
        nonlocal counter
        aid = f"ALT{str(counter).zfill(3)}"
        counter += 1
        return aid

    # 1. Inventory Shortage Alerts (skip 'Unavailable' or 'Healthy')
    for _, mat in inventory_risk_df.iterrows():
        level = mat["risk_level"]
        if level in ("Critical", "Warning"):
            alerts.append({
                "alert_id": _next_id(),
                "severity": level,
                "alert_type": "Low Stock" if level == "Critical" else "Stock Warning",
                "entity_type": "material",
                "entity_id": mat["material_id"],
                "entity_name": mat["material_name"],
                "date": mat.get("inventory_as_of_date") or reporting_date,
                "explanation": mat["risk_reason"],
                "calculation_inputs": (
                    f"available_qty={mat['available_qty']}, "
                    f"daily_demand={mat['daily_demand']}, "
                    f"stock_cover_days={mat['stock_cover_days']}"
                ),
                "source_record_ids": mat.get("po_ids") or mat["material_id"],
            })

    # 2. Supplier Repeated Delay & High Rejection Alerts
    for _, sup in supplier_risk_df.iterrows():
        delayed = int(sup["delayed_po_count"])
        if delayed >= SUPPLIER_REPEATED_DELAY_THRESHOLD:
            alerts.append({
                "alert_id": _next_id(),
                "severity": "Critical" if delayed >= 3 else "Warning",
                "alert_type": "Repeated Delay",
                "entity_type": "supplier",
                "entity_id": sup["supplier_id"],
                "entity_name": sup["supplier_name"],
                "date": reporting_date,
                "explanation": f"Supplier has {delayed} overdue/incomplete POs as of {reporting_date}",
                "calculation_inputs": f"delayed_po_count={delayed}, threshold={SUPPLIER_REPEATED_DELAY_THRESHOLD}",
                "source_record_ids": sup["overdue_po_ids"] or sup["po_ids"],
            })

        rej = sup["rejection_rate_pct"]
        if rej is not None and not pd.isna(rej) and float(rej) > SUPPLIER_REJECTION_CRITICAL:
            alerts.append({
                "alert_id": _next_id(),
                "severity": "Critical",
                "alert_type": "High Rejection",
                "entity_type": "supplier",
                "entity_id": sup["supplier_id"],
                "entity_name": sup["supplier_name"],
                "date": reporting_date,
                "explanation": f"Rejection rate {rej}% exceeds {SUPPLIER_REJECTION_CRITICAL}% threshold",
                "calculation_inputs": f"rejection_rate_pct={rej}%, threshold={SUPPLIER_REJECTION_CRITICAL}%",
                "source_record_ids": sup["inspection_ids"] or sup["po_ids"],
            })

    # 3. PO/Receipt Discrepancy Alerts (over-receipts or rejection > received anomaly)
    if not reconciled_pos_df.empty:
        disc_mask = (reconciled_pos_df["over_received_qty"] > 0) | (
            reconciled_pos_df["has_rejection_anomaly"].fillna(False).astype(bool)
        )
        for _, po in reconciled_pos_df[disc_mask].iterrows():
            alerts.append({
                "alert_id": _next_id(),
                "severity": "Warning",
                "alert_type": "PO Discrepancy",
                "entity_type": "purchase_order",
                "entity_id": po["po_id"],
                "entity_name": f"{po['po_id']} ({po.get('supplier_name') or po['supplier_id']})",
                "date": po.get("last_receipt_date") or po["expected_date"],
                "explanation": (
                    f"Ordered {po['ordered_qty']}, received {po['received_qty_total']}, "
                    f"over-received {po['over_received_qty']}, rejected {po['rejected_qty_total']}"
                ),
                "calculation_inputs": (
                    f"ordered={po['ordered_qty']}, received={po['received_qty_total']}, "
                    f"rejected={po['rejected_qty_total']}"
                ),
                "source_record_ids": po["receipt_ids"] or po["po_id"],
            })

    # 4. Unmatched Record Alerts
    if not reconciliation_issues_df.empty:
        for _, iss in reconciliation_issues_df.iterrows():
            alerts.append({
                "alert_id": _next_id(),
                "severity": "Warning",
                "alert_type": iss["issue_type"],
                "entity_type": iss["entity_type"],
                "entity_id": iss["entity_id"],
                "entity_name": str(iss["entity_id"]),
                "date": reporting_date,
                "explanation": str(iss["details"]),
                "calculation_inputs": f"related_id={iss.get('related_id', '')}",
                "source_record_ids": str(iss["entity_id"]),
            })

    if not alerts:
        return pd.DataFrame(columns=[
            "alert_id", "severity", "alert_type", "entity_type", "entity_id",
            "entity_name", "date", "explanation", "calculation_inputs", "source_record_ids",
        ])

    df = pd.DataFrame(alerts)
    sev_order = {"Critical": 0, "Warning": 1}
    df["_sev"] = df["severity"].map(sev_order).fillna(2)
    return df.sort_values(["_sev", "alert_id"]).drop(columns=["_sev"]).reset_index(drop=True)
