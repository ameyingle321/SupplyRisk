"""
src/data_entry.py
=================
Validated data-entry functions for adding new suppliers, inventory/demand
records, and purchase orders, then re-running the full backend pipeline.

All new records are appended to data/raw/ and processed through:
  Cleaning -> Reconciliation -> SQLite Database -> Analytics & Alerts

This guarantees that newly added records follow every business rule,
data-quality check, and foreign-key constraint in the system.
"""

from pathlib import Path
from typing import Optional, Tuple
import re

import pandas as pd

from src.analytics import run_analytics_pipeline
from src.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, DATABASE_PATH, REPORTING_DATE
from src.data_cleaning import normalize_identifier, run_cleaning_pipeline
from src.database import run_database_load
from src.generate_data import main as generate_baseline_raw_data
from src.reconciliation import run_reconciliation


def get_next_id(
    csv_path: Path,
    id_col: str,
    prefix: str,
    width: int = 3,
) -> str:
    """
    Generate the next sequential ID (e.g., SUP011, MAT021, PO121) from a CSV file.
    """
    if not Path(csv_path).exists():
        return f"{prefix}{1:0{width}d}"

    df = pd.read_csv(csv_path, dtype=str)
    if df.empty or id_col not in df.columns:
        return f"{prefix}{1:0{width}d}"

    max_num = 0
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$", re.IGNORECASE)
    for val in df[id_col].dropna().astype(str):
        match = pattern.match(val.strip())
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"{prefix}{max_num + 1:0{width}d}"


def add_supplier(
    supplier_id: str,
    supplier_name: str,
    location: str,
    category: str = "",
    contact_email: str = "",
    raw_dir: Path = DATA_RAW_DIR,
) -> Tuple[bool, str]:
    """
    Validate and append a new supplier record to suppliers.csv.

    Returns:
      tuple[bool, str]: (success, message)
    """
    sid = normalize_identifier(supplier_id)
    name = str(supplier_name or "").strip()
    loc = str(location or "").strip()

    if not sid:
        return False, "Supplier ID is required (e.g., SUP011)."
    if not name:
        return False, "Supplier Name is required."
    if not loc:
        return False, "Location is required."

    sup_path = Path(raw_dir) / "suppliers.csv"
    if sup_path.exists():
        df = pd.read_csv(sup_path, dtype=str)
        existing_ids = {normalize_identifier(v) for v in df["supplier_id"].dropna()}
        if sid in existing_ids:
            return False, f"Supplier ID '{sid}' already exists."
    else:
        df = pd.DataFrame(columns=["supplier_id", "supplier_name", "location", "category", "contact_email"])

    new_row = {
        "supplier_id": sid,
        "supplier_name": name,
        "location": loc,
        "category": str(category or "").strip() or "General",
        "contact_email": str(contact_email or "").strip(),
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    sup_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(sup_path, index=False)
    return True, f"Added supplier '{sid} — {name}'."


def add_or_update_inventory(
    material_id: str,
    material_name: str,
    available_qty: float,
    daily_demand: float,
    as_of_date: str = REPORTING_DATE,
    update_existing: bool = False,
    raw_dir: Path = DATA_RAW_DIR,
) -> Tuple[bool, str]:
    """
    Validate and add (or update) a material in both inventory.csv and production_demand.csv.
    """
    mid = normalize_identifier(material_id)
    mname = str(material_name or "").strip()

    if not mid:
        return False, "Material ID is required (e.g., MAT021)."
    if not mname:
        return False, "Material Name is required."
    if available_qty is None or float(available_qty) < 0:
        return False, "Available Qty must be 0 or greater."
    if daily_demand is None or float(daily_demand) < 0:
        return False, "Daily Demand must be 0 or greater."

    parsed_date = pd.to_datetime(as_of_date, format="%Y-%m-%d", errors="coerce")
    if pd.isna(parsed_date):
        return False, "As-Of Date must be valid in YYYY-MM-DD format."
    date_str = parsed_date.strftime("%Y-%m-%d")

    inv_path = Path(raw_dir) / "inventory.csv"
    dem_path = Path(raw_dir) / "production_demand.csv"

    inv_df = pd.read_csv(inv_path, dtype=str) if inv_path.exists() else pd.DataFrame(
        columns=["material_id", "material_name", "available_qty", "as_of_date"]
    )
    dem_df = pd.read_csv(dem_path, dtype=str) if dem_path.exists() else pd.DataFrame(
        columns=["material_id", "daily_demand", "as_of_date"]
    )

    inv_norm = inv_df["material_id"].apply(normalize_identifier) if not inv_df.empty else pd.Series(dtype=str)
    exists = mid in set(inv_norm.dropna())

    if exists and not update_existing:
        return False, f"Material ID '{mid}' already exists. Enable 'Update existing' to modify it."

    if exists:
        mask_inv = inv_norm == mid
        inv_df.loc[mask_inv, "material_name"] = mname
        inv_df.loc[mask_inv, "available_qty"] = str(round(float(available_qty), 2))
        inv_df.loc[mask_inv, "as_of_date"] = date_str

        dem_norm = dem_df["material_id"].apply(normalize_identifier) if not dem_df.empty else pd.Series(dtype=str)
        mask_dem = dem_norm == mid
        if mask_dem.any():
            dem_df.loc[mask_dem, "daily_demand"] = str(round(float(daily_demand), 2))
            dem_df.loc[mask_dem, "as_of_date"] = date_str
        else:
            dem_df = pd.concat([dem_df, pd.DataFrame([{
                "material_id": mid,
                "daily_demand": str(round(float(daily_demand), 2)),
                "as_of_date": date_str,
            }])], ignore_index=True)
        action_msg = f"Updated inventory & demand for '{mid} — {mname}'."
    else:
        inv_df = pd.concat([inv_df, pd.DataFrame([{
            "material_id": mid,
            "material_name": mname,
            "available_qty": str(round(float(available_qty), 2)),
            "as_of_date": date_str,
        }])], ignore_index=True)
        dem_df = pd.concat([dem_df, pd.DataFrame([{
            "material_id": mid,
            "daily_demand": str(round(float(daily_demand), 2)),
            "as_of_date": date_str,
        }])], ignore_index=True)
        action_msg = f"Added material '{mid} — {mname}' to inventory & demand."

    Path(raw_dir).mkdir(parents=True, exist_ok=True)
    inv_df.to_csv(inv_path, index=False)
    dem_df.to_csv(dem_path, index=False)
    return True, action_msg


def add_purchase_order(
    po_id: str,
    supplier_id: str,
    material_id: str,
    ordered_qty: float,
    order_date: str,
    expected_date: str,
    unit_cost: Optional[float] = None,
    raw_dir: Path = DATA_RAW_DIR,
) -> Tuple[bool, str]:
    """
    Validate and append a new purchase order to purchase_orders.csv.
    """
    pid = normalize_identifier(po_id)
    sid = normalize_identifier(supplier_id)
    mid = normalize_identifier(material_id)

    if not pid:
        return False, "PO ID is required (e.g., PO121)."
    if not sid:
        return False, "Supplier ID is required."
    if not mid:
        return False, "Material ID is required."
    if ordered_qty is None or float(ordered_qty) <= 0:
        return False, "Ordered Qty must be greater than 0."
    if unit_cost is not None and float(unit_cost) < 0:
        return False, "Unit Cost cannot be negative."

    ord_dt = pd.to_datetime(order_date, format="%Y-%m-%d", errors="coerce")
    exp_dt = pd.to_datetime(expected_date, format="%Y-%m-%d", errors="coerce")
    if pd.isna(ord_dt) or pd.isna(exp_dt):
        return False, "Order Date and Expected Date must be valid (YYYY-MM-DD)."
    if exp_dt < ord_dt:
        return False, "Expected Date cannot be earlier than Order Date."

    sup_path = Path(raw_dir) / "suppliers.csv"
    inv_path = Path(raw_dir) / "inventory.csv"
    po_path = Path(raw_dir) / "purchase_orders.csv"

    if sup_path.exists():
        sup_df = pd.read_csv(sup_path, dtype=str)
        valid_sups = {normalize_identifier(v) for v in sup_df["supplier_id"].dropna()}
        if sid not in valid_sups:
            return False, f"Supplier ID '{sid}' does not exist in suppliers.csv."

    if inv_path.exists():
        inv_df = pd.read_csv(inv_path, dtype=str)
        valid_mats = {normalize_identifier(v) for v in inv_df["material_id"].dropna()}
        if mid not in valid_mats:
            return False, f"Material ID '{mid}' does not exist in inventory.csv."

    if po_path.exists():
        po_df = pd.read_csv(po_path, dtype=str)
        existing_pos = {normalize_identifier(v) for v in po_df["po_id"].dropna()}
        if pid in existing_pos:
            return False, f"PO ID '{pid}' already exists."
    else:
        po_df = pd.DataFrame(columns=[
            "po_id", "supplier_id", "material_id", "ordered_qty",
            "order_date", "expected_date", "unit_cost",
        ])

    new_row = {
        "po_id": pid,
        "supplier_id": sid,
        "material_id": mid,
        "ordered_qty": str(round(float(ordered_qty), 2)),
        "order_date": ord_dt.strftime("%Y-%m-%d"),
        "expected_date": exp_dt.strftime("%Y-%m-%d"),
        "unit_cost": "" if unit_cost is None else str(round(float(unit_cost), 2)),
    }
    po_df = pd.concat([po_df, pd.DataFrame([new_row])], ignore_index=True)
    Path(raw_dir).mkdir(parents=True, exist_ok=True)
    po_df.to_csv(po_path, index=False)
    return True, f"Added Purchase Order '{pid}' ({sid} -> {mid}, qty={ordered_qty})."


def run_full_refresh_pipeline() -> dict:
    """
    Execute the complete Phases 3-6 pipeline so newly added records appear
    across cleaned CSVs, SQLite database, analytics, risk scores, and alerts.
    """
    clean_res = run_cleaning_pipeline()
    rec_res = run_reconciliation()
    db_counts = run_database_load()
    analytics_res = run_analytics_pipeline(db_path=DATABASE_PATH, output_dir=DATA_PROCESSED_DIR)
    return {
        "cleaning": clean_res["totals"],
        "reconciled_pos": len(rec_res["reconciled_purchase_orders"]),
        "db_counts": db_counts,
        "summary": analytics_res["summary_payload"],
    }


def reset_to_baseline_dataset() -> dict:
    """
    Restore the deterministic synthetic baseline dataset (10 suppliers,
    20 materials, 120 POs) and re-run the full pipeline.
    """
    generate_baseline_raw_data()
    return run_full_refresh_pipeline()
