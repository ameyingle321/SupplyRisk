"""
analytics.py
============
Calculates supplier performance, inventory shortage risk, and procurement
metrics from reconciled data.

WHY THIS FILE EXISTS:
    Keeps all business formulas in one place, separate from database queries
    and Streamlit UI code. Every metric is deterministic, handles zero
    denominators safely, and preserves source IDs for traceability.

FORMULAS USED (see docs/business_rules.md):
    - OTD% = (On-time completed POs / Total completed POs) * 100
    - Lead Time = mean(completion_date - order_date) for completed POs
    - Rejection Rate% = (Total rejected qty / Total received qty) * 100
    - Stock Cover Days = Available qty / Daily demand (when daily_demand > 0)
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from src.config import (
    DATA_PROCESSED_DIR,
    DATABASE_PATH,
    REPORTING_DATE,
    STOCK_COVER_CRITICAL_THRESHOLD,
    STOCK_COVER_WARNING_THRESHOLD,
)

logger = logging.getLogger(__name__)


def calculate_supplier_performance(
    suppliers_df: pd.DataFrame,
    reconciled_pos_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculates performance metrics for every supplier in suppliers_df.

    Metrics per supplier:
        - total_po_count, completed_po_count, pending_po_count
        - on_time_po_count, on_time_delivery_pct (None if 0 completed POs)
        - avg_lead_time_days (None if 0 completed POs)
        - delayed_po_count (incomplete and past expected_date)
        - total_ordered_qty, total_received_qty, total_rejected_qty, total_accepted_qty
        - rejection_rate_pct (None if total_received_qty == 0)
        - po_ids, receipt_ids, inspection_ids (for traceability)
    """
    rows = []

    for _, sup in suppliers_df.iterrows():
        sid = str(sup["supplier_id"])
        sname = str(sup["supplier_name"])

        if reconciled_pos_df.empty:
            sup_pos = reconciled_pos_df.copy()
        else:
            sup_pos = reconciled_pos_df[reconciled_pos_df["supplier_id"] == sid].copy()

        total_po_count = len(sup_pos)

        if total_po_count == 0:
            rows.append({
                "supplier_id": sid,
                "supplier_name": sname,
                "total_po_count": 0,
                "completed_po_count": 0,
                "pending_po_count": 0,
                "on_time_po_count": 0,
                "on_time_delivery_pct": None,
                "avg_lead_time_days": None,
                "delayed_po_count": 0,
                "total_ordered_qty": 0.0,
                "total_received_qty": 0.0,
                "total_rejected_qty": 0.0,
                "total_accepted_qty": 0.0,
                "rejection_rate_pct": None,
                "po_ids": "",
                "overdue_po_ids": "",
                "receipt_ids": "",
                "inspection_ids": "",
            })
            continue

        # Completed POs: received_qty_total >= ordered_qty
        completed_mask = sup_pos["received_qty_total"] >= sup_pos["ordered_qty"]
        completed_pos = sup_pos[completed_mask].copy()
        completed_po_count = len(completed_pos)
        pending_po_count = total_po_count - completed_po_count

        # OTD% and Average Lead Time (only over completed POs)
        if completed_po_count > 0:
            on_time_po_count = int(completed_pos["is_on_time"].fillna(False).astype(bool).sum())
            on_time_delivery_pct: Optional[float] = round(
                (on_time_po_count / completed_po_count) * 100.0, 2
            )

            # Lead time = completion_date - order_date (in days)
            order_dt = pd.to_datetime(completed_pos["order_date"], errors="coerce")
            comp_dt = pd.to_datetime(completed_pos["completion_date"], errors="coerce")
            lead_days = (comp_dt - order_dt).dt.days.dropna()
            avg_lead_time_days: Optional[float] = (
                round(float(lead_days.mean()), 2) if not lead_days.empty else None
            )
        else:
            on_time_po_count = 0
            on_time_delivery_pct = None
            avg_lead_time_days = None

        # Delayed (overdue) POs
        overdue_mask = sup_pos["is_overdue"].fillna(False).astype(bool)
        delayed_po_count = int(overdue_mask.sum())
        overdue_po_ids = ",".join(
            sorted(sup_pos.loc[overdue_mask, "po_id"].astype(str).tolist())
        )

        # Quantities
        total_ordered_qty = float(sup_pos["ordered_qty"].sum())
        total_received_qty = float(sup_pos["received_qty_total"].sum())
        total_rejected_qty = float(sup_pos["rejected_qty_total"].sum())
        total_accepted_qty = float(sup_pos["accepted_qty"].sum())

        # Rejection rate % (only when received_qty > 0)
        if total_received_qty > 0:
            rejection_rate_pct: Optional[float] = round(
                (total_rejected_qty / total_received_qty) * 100.0, 2
            )
        else:
            rejection_rate_pct = None

        # Source traceability IDs
        po_ids = ",".join(sorted(sup_pos["po_id"].astype(str).tolist()))
        receipt_ids = ",".join(
            sorted({
                rid
                for cell in sup_pos["receipt_ids"].dropna().astype(str)
                for rid in cell.split(",")
                if rid.strip()
            })
        )
        inspection_ids = ",".join(
            sorted({
                iid
                for cell in sup_pos["inspection_ids"].dropna().astype(str)
                for iid in cell.split(",")
                if iid.strip()
            })
        )

        rows.append({
            "supplier_id": sid,
            "supplier_name": sname,
            "total_po_count": total_po_count,
            "completed_po_count": completed_po_count,
            "pending_po_count": pending_po_count,
            "on_time_po_count": on_time_po_count,
            "on_time_delivery_pct": on_time_delivery_pct,
            "avg_lead_time_days": avg_lead_time_days,
            "delayed_po_count": delayed_po_count,
            "total_ordered_qty": total_ordered_qty,
            "total_received_qty": total_received_qty,
            "total_rejected_qty": total_rejected_qty,
            "total_accepted_qty": total_accepted_qty,
            "rejection_rate_pct": rejection_rate_pct,
            "po_ids": po_ids,
            "overdue_po_ids": overdue_po_ids,
            "receipt_ids": receipt_ids,
            "inspection_ids": inspection_ids,
        })

    return pd.DataFrame(rows)


def calculate_inventory_risk(
    reconciled_materials_df: pd.DataFrame,
    critical_days: float = STOCK_COVER_CRITICAL_THRESHOLD,
    warning_days: float = STOCK_COVER_WARNING_THRESHOLD,
) -> pd.DataFrame:
    """
    Calculates stock-cover days and shortage risk for every material.

    Formula:
        stock_cover_days = available_qty / daily_demand (only if daily_demand > 0)

    Important rules:
        - Never divides by zero; zero/missing demand -> 'Unavailable'
        - Uses available_qty directly (does NOT add pending POs or rejected stock)
        - Distinguishes current available_qty from pending_inbound_qty
    """
    rows = []

    for _, mat in reconciled_materials_df.iterrows():
        mid = str(mat["material_id"])
        mname = str(mat.get("material_name") or mid)
        available_qty = mat.get("available_qty")
        daily_demand = mat.get("daily_demand")
        pending_inbound = float(mat.get("total_pending_qty") or 0.0)
        accepted_inbound = float(mat.get("total_accepted_qty") or 0.0)
        po_ids = str(mat.get("po_ids") or "")

        if pd.isna(available_qty) or pd.isna(daily_demand) or float(daily_demand) <= 0:
            stock_cover_days: Optional[float] = None
            risk_level = "Unavailable"
            risk_reason = "Daily demand is zero or missing; stock cover cannot be calculated"
        else:
            avail = float(available_qty)
            dem = float(daily_demand)
            stock_cover_days = round(avail / dem, 2)

            if stock_cover_days < critical_days:
                risk_level = "Critical"
                risk_reason = f"Stock cover {stock_cover_days} days < {critical_days} days threshold"
            elif stock_cover_days < warning_days:
                risk_level = "Warning"
                risk_reason = (
                    f"Stock cover {stock_cover_days} days is between "
                    f"{critical_days} and {warning_days} days"
                )
            else:
                risk_level = "Healthy"
                risk_reason = f"Stock cover {stock_cover_days} days >= {warning_days} days threshold"

        rows.append({
            "material_id": mid,
            "material_name": mname,
            "available_qty": float(available_qty) if not pd.isna(available_qty) else None,
            "daily_demand": float(daily_demand) if not pd.isna(daily_demand) else None,
            "stock_cover_days": stock_cover_days,
            "risk_level": risk_level,
            "pending_inbound_qty": pending_inbound,
            "accepted_inbound_qty": accepted_inbound,
            "inventory_as_of_date": mat.get("inventory_as_of_date"),
            "demand_as_of_date": mat.get("demand_as_of_date"),
            "as_of_date_mismatch": bool(mat.get("as_of_date_mismatch", False)),
            "po_ids": po_ids,
            "risk_reason": risk_reason,
        })

    df = pd.DataFrame(rows)
    # Sort so Critical items appear first in shortage-risk lists
    priority = {"Critical": 0, "Warning": 1, "Unavailable": 2, "Healthy": 3}
    if not df.empty:
        df["_sort"] = df["risk_level"].map(priority).fillna(4)
        df = df.sort_values(["_sort", "stock_cover_days"], na_position="last").drop(
            columns=["_sort"]
        ).reset_index(drop=True)
    return df


def calculate_procurement_summary(
    reconciled_pos_df: pd.DataFrame,
) -> Dict[str, Any]:
    """
    Calculates overall procurement totals, supplier-wise, and material-wise summaries.

    Total PO value is calculated ONLY if valid unit_cost values exist.
    """
    if reconciled_pos_df.empty:
        return {
            "totals": {
                "total_po_count": 0,
                "completed_po_count": 0,
                "overdue_po_count": 0,
                "total_ordered_qty": 0.0,
                "total_received_qty": 0.0,
                "total_accepted_qty": 0.0,
                "total_rejected_qty": 0.0,
                "total_pending_qty": 0.0,
                "total_over_received_qty": 0.0,
                "total_po_value": None,
                "po_value_available": False,
                "po_value_note": "No purchase orders available",
            },
            "by_supplier": pd.DataFrame(),
            "by_material": pd.DataFrame(),
        }

    completed_count = int((reconciled_pos_df["received_qty_total"] >= reconciled_pos_df["ordered_qty"]).sum())
    overdue_count = int(reconciled_pos_df["is_overdue"].fillna(False).astype(bool).sum())

    # Calculate PO value only when valid unit_cost exists
    has_unit_cost = "unit_cost" in reconciled_pos_df.columns
    if has_unit_cost:
        unit_costs = pd.to_numeric(reconciled_pos_df["unit_cost"], errors="coerce")
        valid_cost_mask = unit_costs.notna() & (unit_costs >= 0)
        if valid_cost_mask.any():
            po_value = float(
                (reconciled_pos_df.loc[valid_cost_mask, "ordered_qty"] * unit_costs[valid_cost_mask]).sum()
            )
            po_value_available = True
            valid_rows = int(valid_cost_mask.sum())
            po_value_note = f"Calculated from {valid_rows} of {len(reconciled_pos_df)} POs with valid unit_cost"
        else:
            po_value = None
            po_value_available = False
            po_value_note = "unit_cost values are missing or invalid"
    else:
        po_value = None
        po_value_available = False
        po_value_note = "unit_cost column not present"

    totals = {
        "total_po_count": int(len(reconciled_pos_df)),
        "completed_po_count": completed_count,
        "overdue_po_count": overdue_count,
        "total_ordered_qty": float(reconciled_pos_df["ordered_qty"].sum()),
        "total_received_qty": float(reconciled_pos_df["received_qty_total"].sum()),
        "total_accepted_qty": float(reconciled_pos_df["accepted_qty"].sum()),
        "total_rejected_qty": float(reconciled_pos_df["rejected_qty_total"].sum()),
        "total_pending_qty": float(reconciled_pos_df["pending_qty"].sum()),
        "total_over_received_qty": float(reconciled_pos_df["over_received_qty"].sum()),
        "total_po_value": round(po_value, 2) if po_value is not None else None,
        "po_value_available": po_value_available,
        "po_value_note": po_value_note,
    }

    by_supplier = (
        reconciled_pos_df.groupby(["supplier_id", "supplier_name"], as_index=False, dropna=False)
        .agg(
            po_count=("po_id", "count"),
            total_ordered_qty=("ordered_qty", "sum"),
            total_received_qty=("received_qty_total", "sum"),
            total_accepted_qty=("accepted_qty", "sum"),
            total_rejected_qty=("rejected_qty_total", "sum"),
            total_pending_qty=("pending_qty", "sum"),
            overdue_po_count=("is_overdue", lambda s: int(s.fillna(False).astype(bool).sum())),
        )
    )

    by_material = (
        reconciled_pos_df.groupby("material_id", as_index=False)
        .agg(
            po_count=("po_id", "count"),
            total_ordered_qty=("ordered_qty", "sum"),
            total_received_qty=("received_qty_total", "sum"),
            total_accepted_qty=("accepted_qty", "sum"),
            total_rejected_qty=("rejected_qty_total", "sum"),
            total_pending_qty=("pending_qty", "sum"),
        )
    )

    return {
        "totals": totals,
        "by_supplier": by_supplier,
        "by_material": by_material,
    }


def run_analytics_pipeline(
    db_path: Path = DATABASE_PATH,
    output_dir: Path = DATA_PROCESSED_DIR,
) -> Dict[str, Any]:
    """
    Loads data from SQLite, runs analytics & transparent risk detection,
    and writes output CSVs + JSON summary to output_dir.
    """
    from src.database import get_engine, read_table
    from src.risk_detection import assess_supplier_risk, generate_alerts

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    engine = get_engine(db_path=db_path)
    suppliers_df = read_table(engine, "suppliers")
    materials_df = read_table(engine, "materials")
    reconciled_pos_df = read_table(engine, "purchase_orders")
    issues_df = read_table(engine, "reconciliation_issues")

    supplier_perf_df = calculate_supplier_performance(suppliers_df, reconciled_pos_df)
    supplier_risk_df = assess_supplier_risk(supplier_perf_df)
    inventory_risk_df = calculate_inventory_risk(materials_df)
    procurement_summary = calculate_procurement_summary(reconciled_pos_df)
    alerts_df = generate_alerts(
        supplier_risk_df=supplier_risk_df,
        inventory_risk_df=inventory_risk_df,
        reconciled_pos_df=reconciled_pos_df,
        reconciliation_issues_df=issues_df,
        reporting_date=REPORTING_DATE,
    )

    # Save CSV outputs (overwrite safely so reruns are consistent)
    supplier_perf_df.to_csv(output_dir / "supplier_performance.csv", index=False)
    supplier_risk_df.to_csv(output_dir / "supplier_risk_assessment.csv", index=False)
    inventory_risk_df.to_csv(output_dir / "inventory_risk.csv", index=False)
    procurement_summary["by_supplier"].to_csv(output_dir / "procurement_summary.csv", index=False)
    alerts_df.to_csv(output_dir / "alerts.csv", index=False)

    summary_payload = {
        "reporting_date": REPORTING_DATE,
        "procurement_totals": procurement_summary["totals"],
        "supplier_risk_counts": supplier_risk_df["risk_category"].value_counts().to_dict()
        if not supplier_risk_df.empty
        else {},
        "inventory_risk_counts": inventory_risk_df["risk_level"].value_counts().to_dict()
        if not inventory_risk_df.empty
        else {},
        "alert_counts_by_severity": alerts_df["severity"].value_counts().to_dict()
        if not alerts_df.empty
        else {},
    }
    with open(output_dir / "analytics_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary_payload, f, indent=2)

    logger.info("Analytics pipeline complete. Outputs saved to %s", output_dir)

    return {
        "supplier_performance": supplier_perf_df,
        "supplier_risk": supplier_risk_df,
        "inventory_risk": inventory_risk_df,
        "procurement_summary": procurement_summary,
        "alerts": alerts_df,
        "summary_payload": summary_payload,
    }
