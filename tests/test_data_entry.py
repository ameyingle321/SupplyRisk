"""
tests/test_data_entry.py
------------------------
Unit and UI tests for live data entry (adding suppliers, inventory/demand,
and purchase orders) without mutating production data/raw/ files on disk.
"""

import os
import sys
import pandas as pd
import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def _seed_temp_raw_dir(tmp_path):
    """Create minimal raw CSVs inside tmp_path for isolated data-entry tests."""
    pd.DataFrame([
        {
            "supplier_id": "SUP001",
            "supplier_name": "Acme Metals",
            "location": "Mumbai",
            "category": "Metals",
            "contact_email": "a@acme.com",
        }
    ]).to_csv(tmp_path / "suppliers.csv", index=False)

    pd.DataFrame([
        {
            "material_id": "MAT001",
            "material_name": "Steel Rod",
            "available_qty": 100,
            "as_of_date": "2025-06-30",
        }
    ]).to_csv(tmp_path / "inventory.csv", index=False)

    pd.DataFrame([
        {
            "material_id": "MAT001",
            "daily_demand": 20,
            "as_of_date": "2025-06-30",
        }
    ]).to_csv(tmp_path / "production_demand.csv", index=False)

    pd.DataFrame([
        {
            "po_id": "PO001",
            "supplier_id": "SUP001",
            "material_id": "MAT001",
            "ordered_qty": 50,
            "order_date": "2025-06-01",
            "expected_date": "2025-06-15",
            "unit_cost": 100.0,
        }
    ]).to_csv(tmp_path / "purchase_orders.csv", index=False)


def test_get_next_id_increments_cleanly(tmp_path):
    from src.data_entry import get_next_id

    _seed_temp_raw_dir(tmp_path)
    assert get_next_id(tmp_path / "suppliers.csv", "supplier_id", "SUP") == "SUP002"
    assert get_next_id(tmp_path / "inventory.csv", "material_id", "MAT") == "MAT002"
    assert get_next_id(tmp_path / "purchase_orders.csv", "po_id", "PO") == "PO002"


def test_add_supplier_validation_and_insert(tmp_path):
    from src.data_entry import add_supplier

    _seed_temp_raw_dir(tmp_path)

    # Duplicate ID rejected
    ok, msg = add_supplier("sup001", "Dup Corp", "Delhi", raw_dir=tmp_path)
    assert not ok
    assert "already exists" in msg

    # Missing required field rejected
    ok, _ = add_supplier("SUP002", "", "Delhi", raw_dir=tmp_path)
    assert not ok

    # Valid supplier added & normalized
    ok, msg = add_supplier(" sup002 ", "Apex Foundry", "Pune", "Castings", "sales@apex.in", raw_dir=tmp_path)
    assert ok
    df = pd.read_csv(tmp_path / "suppliers.csv", dtype=str)
    assert len(df) == 2
    assert df.iloc[1]["supplier_id"] == "SUP002"
    assert df.iloc[1]["supplier_name"] == "Apex Foundry"


def test_add_and_update_inventory(tmp_path):
    from src.data_entry import add_or_update_inventory

    _seed_temp_raw_dir(tmp_path)

    # Negative quantity rejected
    ok, _ = add_or_update_inventory("MAT002", "Copper Wire", -5, 10, raw_dir=tmp_path)
    assert not ok

    # Add new material -> updates both inventory.csv and production_demand.csv
    ok, _ = add_or_update_inventory("mat002", "Copper Wire", 40, 20, "2025-06-30", raw_dir=tmp_path)
    assert ok
    inv_df = pd.read_csv(tmp_path / "inventory.csv")
    dem_df = pd.read_csv(tmp_path / "production_demand.csv")
    assert len(inv_df) == 2 and len(dem_df) == 2
    assert set(inv_df["material_id"]) == {"MAT001", "MAT002"}

    # Update existing material
    ok, _ = add_or_update_inventory("MAT001", "Steel Rod", 250, 25, "2025-06-30", update_existing=True, raw_dir=tmp_path)
    assert ok
    inv_df = pd.read_csv(tmp_path / "inventory.csv")
    assert float(inv_df.loc[inv_df["material_id"] == "MAT001", "available_qty"].iloc[0]) == 250.0


def test_add_purchase_order_validation(tmp_path):
    from src.data_entry import add_purchase_order

    _seed_temp_raw_dir(tmp_path)

    # Unknown supplier rejected
    ok, msg = add_purchase_order("PO002", "SUP999", "MAT001", 50, "2025-06-05", "2025-06-20", raw_dir=tmp_path)
    assert not ok and "does not exist" in msg

    # expected_date < order_date rejected
    ok, msg = add_purchase_order("PO002", "SUP001", "MAT001", 50, "2025-06-20", "2025-06-10", raw_dir=tmp_path)
    assert not ok and "earlier" in msg

    # Valid PO accepted
    ok, _ = add_purchase_order("po002", "SUP001", "MAT001", 75, "2025-06-05", "2025-06-20", 120.5, raw_dir=tmp_path)
    assert ok
    po_df = pd.read_csv(tmp_path / "purchase_orders.csv", dtype=str)
    assert len(po_df) == 2
    assert po_df.iloc[1]["po_id"] == "PO002"


def test_add_data_forms_render_in_apptest():
    """Verify Add Data forms render cleanly on Scorecard, Inventory, Procurement, and Data Quality."""
    from streamlit.testing.v1 import AppTest

    app_path = os.path.join(PROJECT_ROOT, "dashboard", "app.py")
    at = AppTest.from_file(app_path, default_timeout=15)
    at.run()

    for btn_key in [
        "top_nav_Supplier Scorecard",
        "top_nav_Inventory & Shortage Risk",
        "top_nav_Procurement & Reconciliation",
        "top_nav_Data Quality & Sources",
    ]:
        at.button(key=btn_key).click().run()
        assert not at.exception, f"Exception on {btn_key}: {at.exception}"
        assert not at.error, f"Error on {btn_key}: {at.error}"
