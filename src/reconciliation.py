"""
reconciliation.py
=================
Connects all 6 cleaned datasets to produce reconciled purchase-order and
material-level datasets, plus a list of any reconciliation issues.

WHY THIS FILE EXISTS:
    Cleaning (Phase 3) checks each file individually. Reconciliation
    (Phase 4) connects the tables together:
    - Suppliers  <-->  Purchase Orders
    - Purchase Orders  <-->  Receipts  <-->  Inspections
    - Inventory  <-->  Production Demand  <-->  Purchase Orders

IMPORTANT SAFETY RULE (NO QUANTITY MULTIPLICATION):
    One PO can have multiple receipts, and one receipt can have multiple
    inspections. If we joined raw tables directly, quantities would get
    counted multiple times! Instead, we ALWAYS aggregate child tables
    (groupby) BEFORE merging onto parent tables.

OUTPUTS (saved to data/processed/):
    - reconciled_purchase_orders.csv
    - reconciled_materials.csv
    - reconciliation_issues.csv
"""

import logging
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from src.config import DATA_PROCESSED_DIR, REPORTING_DATE

logger = logging.getLogger(__name__)


def load_processed_datasets(
    processed_dir: Path = DATA_PROCESSED_DIR,
) -> Dict[str, pd.DataFrame]:
    """
    Loads the 6 cleaned CSV files from data/processed/.

    IDs are read as strings so leading zeros/text prefixes stay intact.
    Numeric columns are converted to numbers.
    """
    processed_dir = Path(processed_dir)
    datasets = {
        "suppliers": pd.read_csv(processed_dir / "suppliers.csv", dtype=str),
        "purchase_orders": pd.read_csv(
            processed_dir / "purchase_orders.csv",
            dtype={"po_id": str, "supplier_id": str, "material_id": str},
        ),
        "receipts": pd.read_csv(
            processed_dir / "receipts.csv",
            dtype={"receipt_id": str, "po_id": str},
        ),
        "inspections": pd.read_csv(
            processed_dir / "inspections.csv",
            dtype={"inspection_id": str, "receipt_id": str},
        ),
        "inventory": pd.read_csv(
            processed_dir / "inventory.csv",
            dtype={"material_id": str},
        ),
        "production_demand": pd.read_csv(
            processed_dir / "production_demand.csv",
            dtype={"material_id": str},
        ),
    }

    # Ensure numeric types for quantity columns
    datasets["purchase_orders"]["ordered_qty"] = pd.to_numeric(
        datasets["purchase_orders"]["ordered_qty"], errors="coerce"
    ).fillna(0)
    datasets["receipts"]["received_qty"] = pd.to_numeric(
        datasets["receipts"]["received_qty"], errors="coerce"
    ).fillna(0)
    datasets["inspections"]["rejected_qty"] = pd.to_numeric(
        datasets["inspections"]["rejected_qty"], errors="coerce"
    ).fillna(0)
    datasets["inventory"]["available_qty"] = pd.to_numeric(
        datasets["inventory"]["available_qty"], errors="coerce"
    ).fillna(0)
    datasets["production_demand"]["daily_demand"] = pd.to_numeric(
        datasets["production_demand"]["daily_demand"], errors="coerce"
    ).fillna(0)

    return datasets


def _calculate_completion_date(po_receipts: pd.DataFrame, ordered_qty: float) -> object:
    """
    Finds the date when cumulative received quantity first meets or exceeds
    ordered_qty.

    Args:
        po_receipts: DataFrame of receipts for ONE purchase order.
        ordered_qty: The ordered quantity for that PO.

    Returns:
        ISO date string (YYYY-MM-DD) when the PO became complete, or None
        if total received quantity is less than ordered_qty.
    """
    if po_receipts.empty or ordered_qty <= 0:
        return None

    # Sort receipts chronologically so cumulative sum follows delivery order
    ordered = po_receipts.sort_values(by=["receipt_date", "receipt_id"])
    running_total = 0.0
    for _, row in ordered.iterrows():
        running_total += float(row["received_qty"])
        if running_total >= ordered_qty:
            return str(row["receipt_date"])

    return None


def reconcile_purchase_orders(
    suppliers: pd.DataFrame,
    purchase_orders: pd.DataFrame,
    receipts: pd.DataFrame,
    inspections: pd.DataFrame,
    reporting_date: str = REPORTING_DATE,
) -> Tuple[pd.DataFrame, List[dict]]:
    """
    Reconciles purchase orders with suppliers, receipts, and inspections.

    Steps:
        1. Check for unknown supplier IDs on POs.
        2. Check for unmatched receipts (unknown po_id) and unmatched
           inspections (unknown receipt_id).
        3. Aggregate inspections by receipt_id (additive assumption).
        4. Detect receipt-level anomalies where rejected_qty > received_qty.
        5. Aggregate receipts (with their inspection totals) by po_id.
        6. Calculate ordered, received, rejected, accepted, pending, and
           over-received quantities, completion date, and PO status.

    Returns:
        Tuple of (reconciled_po_df, issues_list)
    """
    issues: List[dict] = []

    valid_supplier_ids = set(suppliers["supplier_id"].dropna().unique())
    valid_po_ids = set(purchase_orders["po_id"].dropna().unique())
    valid_receipt_ids = set(receipts["receipt_id"].dropna().unique())

    # --- Step 1: Identify unknown supplier IDs on POs ---
    if not purchase_orders.empty:
        unknown_sup_pos = purchase_orders[
            ~purchase_orders["supplier_id"].isin(valid_supplier_ids)
        ]
        for _, row in unknown_sup_pos.iterrows():
            issues.append({
                "issue_type": "Unknown Supplier",
                "entity_type": "purchase_order",
                "entity_id": row["po_id"],
                "related_id": row["supplier_id"],
                "details": f"PO {row['po_id']} references unknown supplier_id '{row['supplier_id']}'",
            })

    # --- Step 2: Identify unmatched receipts and unmatched inspections ---
    if not receipts.empty:
        unmatched_rec = receipts[~receipts["po_id"].isin(valid_po_ids)]
        for _, row in unmatched_rec.iterrows():
            issues.append({
                "issue_type": "Unmatched Receipt",
                "entity_type": "receipt",
                "entity_id": row["receipt_id"],
                "related_id": row["po_id"],
                "details": f"Receipt {row['receipt_id']} references unknown po_id '{row['po_id']}'",
            })
        valid_receipts = receipts[receipts["po_id"].isin(valid_po_ids)].copy()
    else:
        valid_receipts = receipts.copy()

    if not inspections.empty:
        unmatched_insp = inspections[~inspections["receipt_id"].isin(valid_receipt_ids)]
        for _, row in unmatched_insp.iterrows():
            issues.append({
                "issue_type": "Unmatched Inspection",
                "entity_type": "inspection",
                "entity_id": row["inspection_id"],
                "related_id": row["receipt_id"],
                "details": f"Inspection {row['inspection_id']} references unknown receipt_id '{row['receipt_id']}'",
            })
        valid_inspections = inspections[
            inspections["receipt_id"].isin(valid_receipt_ids)
        ].copy()
    else:
        valid_inspections = inspections.copy()

    # --- Step 3: Aggregate inspections per receipt_id (prevents many-to-many) ---
    if not valid_inspections.empty:
        insp_agg = (
            valid_inspections.sort_values("inspection_id")
            .groupby("receipt_id", as_index=False)
            .agg(
                rejected_qty_receipt=("rejected_qty", "sum"),
                inspection_ids=("inspection_id", lambda s: ",".join(s.astype(str))),
            )
        )
    else:
        insp_agg = pd.DataFrame(
            columns=["receipt_id", "rejected_qty_receipt", "inspection_ids"]
        )

    # Merge aggregated inspections onto valid receipts (1-to-1 by receipt_id)
    if not valid_receipts.empty:
        rec_with_insp = valid_receipts.merge(insp_agg, on="receipt_id", how="left")
        rec_with_insp["rejected_qty_receipt"] = rec_with_insp[
            "rejected_qty_receipt"
        ].fillna(0)
        rec_with_insp["inspection_ids"] = rec_with_insp["inspection_ids"].fillna("")
    else:
        rec_with_insp = valid_receipts.copy()
        rec_with_insp["rejected_qty_receipt"] = pd.Series(dtype=float)
        rec_with_insp["inspection_ids"] = pd.Series(dtype=str)

    # --- Step 4: Detect rejected_qty > received_qty at receipt level ---
    if not rec_with_insp.empty:
        bad_rej = rec_with_insp[
            rec_with_insp["rejected_qty_receipt"] > rec_with_insp["received_qty"]
        ]
        for _, row in bad_rej.iterrows():
            issues.append({
                "issue_type": "Rejected Exceeds Received",
                "entity_type": "receipt",
                "entity_id": row["receipt_id"],
                "related_id": row["po_id"],
                "details": (
                    f"Receipt {row['receipt_id']} has rejected_qty={row['rejected_qty_receipt']} "
                    f"> received_qty={row['received_qty']}"
                ),
            })

    # --- Step 5: Aggregate receipts per po_id ---
    if not rec_with_insp.empty:
        po_agg = (
            rec_with_insp.sort_values(["receipt_date", "receipt_id"])
            .groupby("po_id", as_index=False)
            .agg(
                received_qty_total=("received_qty", "sum"),
                rejected_qty_total=("rejected_qty_receipt", "sum"),
                receipt_count=("receipt_id", "count"),
                receipt_ids=("receipt_id", lambda s: ",".join(s.astype(str))),
                inspection_ids=(
                    "inspection_ids",
                    lambda s: ",".join([x for x in s.astype(str) if x]),
                ),
                last_receipt_date=("receipt_date", "max"),
            )
        )
    else:
        po_agg = pd.DataFrame(
            columns=[
                "po_id",
                "received_qty_total",
                "rejected_qty_total",
                "receipt_count",
                "receipt_ids",
                "inspection_ids",
                "last_receipt_date",
            ]
        )

    # --- Step 6: Merge supplier names and aggregated receipts onto POs ---
    sup_lookup = suppliers[["supplier_id", "supplier_name"]].drop_duplicates("supplier_id")
    reconciled = purchase_orders.merge(sup_lookup, on="supplier_id", how="left")
    reconciled = reconciled.merge(po_agg, on="po_id", how="left")

    reconciled["received_qty_total"] = reconciled["received_qty_total"].fillna(0.0)
    reconciled["rejected_qty_total"] = reconciled["rejected_qty_total"].fillna(0.0)
    reconciled["receipt_count"] = reconciled["receipt_count"].fillna(0).astype(int)
    reconciled["receipt_ids"] = reconciled["receipt_ids"].fillna("")
    reconciled["inspection_ids"] = reconciled["inspection_ids"].fillna("")

    # Calculate quantities using business_rules.md formulas
    reconciled["accepted_qty"] = (
        reconciled["received_qty_total"] - reconciled["rejected_qty_total"]
    ).clip(lower=0.0)
    reconciled["pending_qty"] = (
        reconciled["ordered_qty"] - reconciled["received_qty_total"]
    ).clip(lower=0.0)
    reconciled["over_received_qty"] = (
        reconciled["received_qty_total"] - reconciled["ordered_qty"]
    ).clip(lower=0.0)
    reconciled["has_rejection_anomaly"] = (
        reconciled["rejected_qty_total"] > reconciled["received_qty_total"]
    )
    reconciled["supplier_matched"] = reconciled["supplier_id"].isin(valid_supplier_ids)

    # Calculate cumulative completion_date, status, is_on_time, and is_overdue
    completion_dates = []
    statuses = []
    on_time_flags = []
    overdue_flags = []

    for _, row in reconciled.iterrows():
        po_id = row["po_id"]
        ordered_qty = float(row["ordered_qty"])
        received_total = float(row["received_qty_total"])
        rejected_total = float(row["rejected_qty_total"])
        over_received = float(row["over_received_qty"])
        expected_date = str(row["expected_date"])

        po_recs = rec_with_insp[rec_with_insp["po_id"] == po_id]
        comp_date = _calculate_completion_date(po_recs, ordered_qty)
        completion_dates.append(comp_date)

        is_complete = received_total >= ordered_qty
        if is_complete:
            # Never mark a completed PO as overdue
            overdue_flags.append(False)
            on_time_flags.append(comp_date is not None and comp_date <= expected_date)
            if rejected_total > 0 or over_received > 0:
                statuses.append("Discrepancy")
            else:
                statuses.append("Complete")
        else:
            on_time_flags.append(None)
            is_overdue = expected_date < reporting_date
            overdue_flags.append(is_overdue)
            if is_overdue:
                statuses.append("Overdue")
            elif received_total > 0:
                statuses.append("Partial")
            else:
                statuses.append("Open")

    reconciled["completion_date"] = completion_dates
    reconciled["status"] = statuses
    reconciled["is_on_time"] = on_time_flags
    reconciled["is_overdue"] = overdue_flags

    return reconciled, issues


def reconcile_materials(
    inventory: pd.DataFrame,
    production_demand: pd.DataFrame,
    reconciled_pos: pd.DataFrame,
) -> Tuple[pd.DataFrame, List[dict]]:
    """
    Reconciles material IDs across inventory, production demand, and POs.

    Checks for:
        - Materials in inventory without production demand
        - Materials in production demand without inventory
        - Materials in POs not present in inventory
        - Mismatch between inventory as_of_date and demand as_of_date

    Returns:
        Tuple of (reconciled_materials_df, issues_list)
    """
    issues: List[dict] = []

    inv = inventory.rename(columns={"as_of_date": "inventory_as_of_date"}).copy()
    dem = production_demand.rename(columns={"as_of_date": "demand_as_of_date"}).copy()

    # Outer merge so unmatched materials on either side are preserved & flagged
    mat_df = inv.merge(
        dem[["material_id", "daily_demand", "demand_as_of_date"]],
        on="material_id",
        how="outer",
    )

    inv_ids = set(inv["material_id"].dropna().unique())
    dem_ids = set(dem["material_id"].dropna().unique())

    for mid in sorted(inv_ids - dem_ids):
        issues.append({
            "issue_type": "Unmatched Material",
            "entity_type": "material",
            "entity_id": mid,
            "related_id": "production_demand",
            "details": f"Material {mid} exists in inventory but has no production_demand record",
        })

    for mid in sorted(dem_ids - inv_ids):
        issues.append({
            "issue_type": "Unmatched Material",
            "entity_type": "material",
            "entity_id": mid,
            "related_id": "inventory",
            "details": f"Material {mid} exists in production_demand but has no inventory record",
        })

    # Check PO materials not in inventory
    if not reconciled_pos.empty:
        po_mat_ids = set(reconciled_pos["material_id"].dropna().unique())
        for mid in sorted(po_mat_ids - inv_ids):
            issues.append({
                "issue_type": "Unmatched Material",
                "entity_type": "material",
                "entity_id": mid,
                "related_id": "purchase_orders",
                "details": f"Material {mid} appears in purchase_orders but is missing from inventory",
            })

        # Aggregate PO metrics by material_id before merging
        po_mat_agg = (
            reconciled_pos.sort_values("po_id")
            .groupby("material_id", as_index=False)
            .agg(
                po_count=("po_id", "count"),
                total_ordered_qty=("ordered_qty", "sum"),
                total_received_qty=("received_qty_total", "sum"),
                total_rejected_qty=("rejected_qty_total", "sum"),
                total_accepted_qty=("accepted_qty", "sum"),
                total_pending_qty=("pending_qty", "sum"),
                po_ids=("po_id", lambda s: ",".join(s.astype(str))),
            )
        )
        mat_df = mat_df.merge(po_mat_agg, on="material_id", how="left")
    else:
        for col in [
            "po_count",
            "total_ordered_qty",
            "total_received_qty",
            "total_rejected_qty",
            "total_accepted_qty",
            "total_pending_qty",
        ]:
            mat_df[col] = 0
        mat_df["po_ids"] = ""

    for col in [
        "po_count",
        "total_ordered_qty",
        "total_received_qty",
        "total_rejected_qty",
        "total_accepted_qty",
        "total_pending_qty",
    ]:
        mat_df[col] = mat_df[col].fillna(0)
    mat_df["po_count"] = mat_df["po_count"].astype(int)
    mat_df["po_ids"] = mat_df["po_ids"].fillna("")

    mat_df["in_inventory"] = mat_df["material_id"].isin(inv_ids)
    mat_df["in_demand"] = mat_df["material_id"].isin(dem_ids)
    mat_df["as_of_date_mismatch"] = (
        mat_df["in_inventory"]
        & mat_df["in_demand"]
        & (mat_df["inventory_as_of_date"] != mat_df["demand_as_of_date"])
    )

    return mat_df, issues


def run_reconciliation(
    processed_dir: Path = DATA_PROCESSED_DIR,
    reporting_date: str = REPORTING_DATE,
) -> Dict[str, pd.DataFrame]:
    """
    Runs the full Phase 4 reconciliation engine and writes outputs to
    data/processed/:
        - reconciled_purchase_orders.csv
        - reconciled_materials.csv
        - reconciliation_issues.csv
    """
    processed_dir = Path(processed_dir)
    datasets = load_processed_datasets(processed_dir=processed_dir)

    reconciled_pos, po_issues = reconcile_purchase_orders(
        suppliers=datasets["suppliers"],
        purchase_orders=datasets["purchase_orders"],
        receipts=datasets["receipts"],
        inspections=datasets["inspections"],
        reporting_date=reporting_date,
    )

    reconciled_mats, mat_issues = reconcile_materials(
        inventory=datasets["inventory"],
        production_demand=datasets["production_demand"],
        reconciled_pos=reconciled_pos,
    )

    all_issues = po_issues + mat_issues
    if all_issues:
        issues_df = pd.DataFrame(all_issues)
    else:
        issues_df = pd.DataFrame(
            columns=["issue_type", "entity_type", "entity_id", "related_id", "details"]
        )

    # Save reconciled outputs (overwrite safely so reruns are idempotent)
    reconciled_pos.to_csv(processed_dir / "reconciled_purchase_orders.csv", index=False)
    reconciled_mats.to_csv(processed_dir / "reconciled_materials.csv", index=False)
    issues_df.to_csv(processed_dir / "reconciliation_issues.csv", index=False)

    logger.info(
        "Reconciliation complete: %d POs, %d materials, %d issues",
        len(reconciled_pos),
        len(reconciled_mats),
        len(issues_df),
    )

    return {
        "reconciled_purchase_orders": reconciled_pos,
        "reconciled_materials": reconciled_mats,
        "reconciliation_issues": issues_df,
    }
