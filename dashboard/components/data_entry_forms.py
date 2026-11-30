"""
dashboard/components/data_entry_forms.py
----------------------------------------
Reusable Streamlit forms allowing users to add new suppliers, add/update
material inventory & demand, add purchase orders, or reset to baseline data.

Every submission goes through src/data_entry.py and triggers the full
backend pipeline (Cleaning -> Reconciliation -> SQLite -> Analytics).
"""

import pandas as pd
import streamlit as st

from src.config import DATA_RAW_DIR, REPORTING_DATE
from src.data_entry import (
    add_or_update_inventory,
    add_purchase_order,
    add_supplier,
    get_next_id,
    reset_to_baseline_dataset,
    run_full_refresh_pipeline,
)


def _commit_and_refresh(ok: bool, msg: str) -> None:
    """If validation succeeded, re-run the full backend pipeline and clear Streamlit cache."""
    if not ok:
        st.error(f"⚠️ {msg}")
        return

    with st.spinner("Updating cleaned data, SQLite database, analytics & alerts..."):
        run_full_refresh_pipeline()
        st.cache_data.clear()
    st.success(f"✅ {msg} Dashboard & SQLite updated!")
    st.rerun()


def render_add_supplier_form(key_prefix: str = "dq") -> None:
    """Render form to add a new supplier."""
    suggested_id = get_next_id(DATA_RAW_DIR / "suppliers.csv", "supplier_id", "SUP")
    with st.form(key=f"{key_prefix}_add_supplier_form"):
        c1, c2 = st.columns(2)
        with c1:
            sup_id = st.text_input("Supplier ID *", value=suggested_id, placeholder="e.g. SUP011")
            location = st.text_input("Location *", placeholder="e.g. Pune")
            email = st.text_input("Contact Email", placeholder="e.g. orders@supplier.com")
        with c2:
            sup_name = st.text_input("Supplier Name *", placeholder="e.g. Bharat Precision Works")
            category = st.text_input("Category", value="Metals", placeholder="e.g. Metals, Electronics")

        submitted = st.form_submit_button("➕ Add Supplier & Update System", use_container_width=True)
        if submitted:
            ok, msg = add_supplier(sup_id, sup_name, location, category, email)
            _commit_and_refresh(ok, msg)


def render_add_inventory_form(key_prefix: str = "dq") -> None:
    """Render form to add a new material or update existing material inventory & daily demand."""
    suggested_id = get_next_id(DATA_RAW_DIR / "inventory.csv", "material_id", "MAT")
    inv_path = DATA_RAW_DIR / "inventory.csv"
    existing_map = {}
    if inv_path.exists():
        raw_inv = pd.read_csv(inv_path, dtype=str)
        existing_map = dict(zip(raw_inv["material_id"], raw_inv["material_name"]))

    with st.form(key=f"{key_prefix}_add_inventory_form"):
        update_mode = st.checkbox(
            "Update an existing material instead of adding a new one",
            value=False,
            key=f"{key_prefix}_inv_update_mode",
        )
        c1, c2 = st.columns(2)
        with c1:
            if update_mode and existing_map:
                mat_id = st.selectbox(
                    "Select Existing Material *",
                    options=sorted(existing_map.keys()),
                    format_func=lambda m: f"{m} — {existing_map.get(m, '')}",
                )
                default_name = existing_map.get(mat_id, "")
            else:
                mat_id = st.text_input("Material ID *", value=suggested_id, placeholder="e.g. MAT021")
                default_name = ""
            avail_qty = st.number_input("Available Quantity *", min_value=0.0, value=120.0, step=10.0)
        with c2:
            mat_name = st.text_input("Material Name *", value=default_name, placeholder="e.g. Titanium Bolt M10")
            daily_demand = st.number_input("Daily Production Demand *", min_value=0.0, value=25.0, step=5.0)
            as_of_dt = st.date_input(
                "As-Of Date *",
                value=pd.to_datetime(REPORTING_DATE).date(),
            )

        submitted = st.form_submit_button("📦 Save Inventory & Recalculate Risk", use_container_width=True)
        if submitted:
            ok, msg = add_or_update_inventory(
                material_id=mat_id,
                material_name=mat_name,
                available_qty=avail_qty,
                daily_demand=daily_demand,
                as_of_date=as_of_dt.strftime("%Y-%m-%d"),
                update_existing=update_mode,
            )
            _commit_and_refresh(ok, msg)


def render_add_po_form(key_prefix: str = "dq") -> None:
    """Render form to add a new Purchase Order linked to existing suppliers and materials."""
    suggested_po = get_next_id(DATA_RAW_DIR / "purchase_orders.csv", "po_id", "PO")
    sup_path = DATA_RAW_DIR / "suppliers.csv"
    inv_path = DATA_RAW_DIR / "inventory.csv"

    sup_opts = (
        sorted(pd.read_csv(sup_path, dtype=str)["supplier_id"].dropna().unique().tolist())
        if sup_path.exists()
        else []
    )
    mat_opts = (
        sorted(pd.read_csv(inv_path, dtype=str)["material_id"].dropna().unique().tolist())
        if inv_path.exists()
        else []
    )

    with st.form(key=f"{key_prefix}_add_po_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            po_id = st.text_input("PO ID *", value=suggested_po, placeholder="e.g. PO121")
            ordered_qty = st.number_input("Ordered Qty *", min_value=1.0, value=100.0, step=10.0)
        with c2:
            sup_id = st.selectbox("Supplier ID *", options=sup_opts) if sup_opts else st.text_input("Supplier ID *")
            unit_cost = st.number_input("Unit Cost (₹)", min_value=0.0, value=250.0, step=25.0)
        with c3:
            mat_id = st.selectbox("Material ID *", options=mat_opts) if mat_opts else st.text_input("Material ID *")
            order_dt = st.date_input("Order Date *", value=pd.to_datetime("2025-06-15").date())
            expected_dt = st.date_input("Expected Date *", value=pd.to_datetime("2025-06-28").date())

        submitted = st.form_submit_button("🛒 Add Purchase Order & Update System", use_container_width=True)
        if submitted:
            ok, msg = add_purchase_order(
                po_id=po_id,
                supplier_id=sup_id,
                material_id=mat_id,
                ordered_qty=ordered_qty,
                order_date=order_dt.strftime("%Y-%m-%d"),
                expected_date=expected_dt.strftime("%Y-%m-%d"),
                unit_cost=unit_cost,
            )
            _commit_and_refresh(ok, msg)


def render_reset_baseline_button(key: str = "reset_baseline_btn") -> None:
    """Render button to reset all data back to the reproducible baseline synthetic dataset."""
    if st.button("↺ Reset to Baseline Demo Data (10 Suppliers / 20 Materials / 120 POs)", key=key):
        with st.spinner("Regenerating baseline dataset and rebuilding SQLite & analytics..."):
            reset_to_baseline_dataset()
            st.cache_data.clear()
        st.success("✅ Dataset reset to baseline (10 suppliers, 20 materials, 120 POs).")
        st.rerun()
