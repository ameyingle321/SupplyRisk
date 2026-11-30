"""
test_data_generation.py
========================
Tests for the synthetic data generator (src/generate_data.py).

WHY THESE TESTS EXIST:
    Before we process any data, we need to know the raw data files are
    correctly structured. These tests verify:
    - All 6 CSV files exist and have data
    - Row counts meet the minimum targets
    - Required columns are present
    - IDs and foreign-key relationships are mostly valid
    - The data is reproducible (same output every run)
    - Intentional defects are present and identifiable

HOW TO RUN:
    python -m pytest tests/test_data_generation.py -v
"""

import csv
import os
import sys
from pathlib import Path

import pytest

# Add project root to path so we can import src modules
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_RAW_DIR
# Import the generator functions so we can test them directly
from src.generate_data import (
    make_id,
    random_date,
    generate_suppliers,
    generate_materials,
    generate_purchase_orders,
    generate_receipts,
    generate_inspections,
    generate_inventory,
    generate_production_demand,
    inject_defects,
)
from datetime import date


# ===========================================================================
# FIXTURES — shared setup that multiple tests can reuse
# ===========================================================================

@pytest.fixture(scope="module")
def all_data():
    """
    Generates the complete synthetic dataset once for all tests in this file.

    'scope="module"' means this runs once per test file, not once per test.
    This is an efficiency optimization — generating data is slow if repeated.

    Returns:
        A dictionary with keys: suppliers, materials, purchase_orders,
        receipts, inspections, inventory, production_demand
    """
    import random
    from src.config import RANDOM_SEED
    random.seed(RANDOM_SEED)   # always use the same seed

    suppliers        = generate_suppliers()
    materials        = generate_materials()
    supplier_ids     = [s["supplier_id"] for s in suppliers]
    material_ids     = [m["material_id"] for m in materials]
    purchase_orders  = generate_purchase_orders(supplier_ids, material_ids)
    receipts         = generate_receipts(purchase_orders)
    inspections      = generate_inspections(receipts)
    inventory        = generate_inventory(materials)
    production_demand = generate_production_demand(materials)

    # Inject defects (same as the main generator does)
    defected         = inject_defects(receipts, purchase_orders)
    receipts         = defected["receipts"]
    purchase_orders  = defected["purchase_orders"]

    return {
        "suppliers":          suppliers,
        "materials":          materials,
        "purchase_orders":    purchase_orders,
        "receipts":           receipts,
        "inspections":        inspections,
        "inventory":          inventory,
        "production_demand":  production_demand,
    }


# ===========================================================================
# HELPER: read a CSV file into a list of dicts
# ===========================================================================

def read_csv(filename: str) -> list:
    """Reads a CSV file from data/raw/ and returns rows as a list of dicts."""
    filepath = DATA_RAW_DIR / filename
    with open(filepath, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ===========================================================================
# TEST GROUP 1: Helper function tests (simple unit tests)
# ===========================================================================

class TestHelperFunctions:
    """Tests for the small utility functions used by the generator."""

    def test_make_id_format(self):
        """make_id should produce formatted strings like 'SUP001'."""
        assert make_id("SUP", 1)   == "SUP001"
        assert make_id("PO", 42)   == "PO042"
        assert make_id("MAT", 100) == "MAT100"

    def test_make_id_leading_zeros(self):
        """Single-digit numbers should be zero-padded to 3 digits."""
        result = make_id("REC", 5)
        assert result == "REC005"

    def test_random_date_in_range(self):
        """random_date should always return a date within the given range."""
        start = date(2024, 1, 1)
        end   = date(2024, 12, 31)
        for _ in range(50):   # test 50 random calls
            result = random_date(start, end)
            assert start <= result <= end, f"{result} is outside [{start}, {end}]"

    def test_random_date_same_day(self):
        """When start == end, random_date should return exactly that date."""
        d = date(2025, 6, 15)
        assert random_date(d, d) == d


# ===========================================================================
# TEST GROUP 2: Row count checks
# ===========================================================================

class TestRowCounts:
    """Tests that each dataset meets the minimum row count targets."""

    def test_suppliers_count(self, all_data):
        """Must have exactly 10 suppliers."""
        assert len(all_data["suppliers"]) == 10

    def test_materials_count(self, all_data):
        """Must have exactly 20 materials."""
        assert len(all_data["materials"]) == 20

    def test_purchase_orders_minimum(self, all_data):
        """Must have at least 100 purchase orders."""
        assert len(all_data["purchase_orders"]) >= 100

    def test_receipts_minimum(self, all_data):
        """Must have at least 80 receipts (not every PO gets one, but most do)."""
        assert len(all_data["receipts"]) >= 80

    def test_inspections_minimum(self, all_data):
        """Must have at least 60 inspections."""
        assert len(all_data["inspections"]) >= 60

    def test_inventory_count(self, all_data):
        """Must have exactly 20 inventory records (one per material)."""
        assert len(all_data["inventory"]) == 20

    def test_production_demand_count(self, all_data):
        """Must have exactly 20 demand records (one per material)."""
        assert len(all_data["production_demand"]) == 20


# ===========================================================================
# TEST GROUP 3: Required columns are present
# ===========================================================================

class TestRequiredColumns:
    """Tests that all required columns appear in each dataset."""

    def test_supplier_columns(self, all_data):
        required = ["supplier_id", "supplier_name", "location"]
        for col in required:
            assert col in all_data["suppliers"][0], f"Missing column: {col}"

    def test_purchase_order_columns(self, all_data):
        required = ["po_id", "supplier_id", "material_id",
                    "ordered_qty", "order_date", "expected_date"]
        for col in required:
            assert col in all_data["purchase_orders"][0], f"Missing column: {col}"

    def test_receipt_columns(self, all_data):
        required = ["receipt_id", "po_id", "received_qty", "receipt_date"]
        for col in required:
            assert col in all_data["receipts"][0], f"Missing column: {col}"

    def test_inspection_columns(self, all_data):
        required = ["inspection_id", "receipt_id", "rejected_qty", "inspection_date"]
        for col in required:
            assert col in all_data["inspections"][0], f"Missing column: {col}"

    def test_inventory_columns(self, all_data):
        required = ["material_id", "material_name", "available_qty", "as_of_date"]
        for col in required:
            assert col in all_data["inventory"][0], f"Missing column: {col}"

    def test_demand_columns(self, all_data):
        required = ["material_id", "daily_demand", "as_of_date"]
        for col in required:
            assert col in all_data["production_demand"][0], f"Missing column: {col}"


# ===========================================================================
# TEST GROUP 4: Foreign key relationships
# ===========================================================================

class TestRelationships:
    """
    Tests that foreign keys mostly match — except for the intentional defects.
    """

    def test_po_supplier_ids_mostly_valid(self, all_data):
        """
        Most POs should reference a valid supplier_id from suppliers.csv.
        A small number may have whitespace/case issues (intentional defects).
        """
        valid_supplier_ids = {s["supplier_id"] for s in all_data["suppliers"]}
        pos = all_data["purchase_orders"]

        # Count how many POs reference a valid supplier ID (after stripping)
        valid_count = sum(
            1 for po in pos
            if po["supplier_id"].strip().upper() in valid_supplier_ids
        )
        # Allow up to 10 invalid (our defects are only 4)
        assert valid_count >= len(pos) - 10, \
            f"Too many POs with invalid supplier IDs: {len(pos) - valid_count}"

    def test_receipt_po_ids_mostly_valid(self, all_data):
        """
        Most receipts should reference a valid po_id.
        Some will be unmatched (intentional defect).
        """
        valid_po_ids = {po["po_id"] for po in all_data["purchase_orders"]}
        receipts = all_data["receipts"]

        valid_count = sum(
            1 for r in receipts if r["po_id"] in valid_po_ids
        )
        # Allow up to 10 unmatched receipts
        assert valid_count >= len(receipts) - 10, \
            f"Too many unmatched receipt PO IDs: {len(receipts) - valid_count}"

    def test_inspection_receipt_ids_valid(self, all_data):
        """All inspection receipt_ids should reference a valid receipt_id."""
        valid_receipt_ids = {r["receipt_id"] for r in all_data["receipts"]}
        for insp in all_data["inspections"]:
            assert insp["receipt_id"] in valid_receipt_ids, \
                f"Inspection {insp['inspection_id']} has unknown receipt_id: {insp['receipt_id']}"


# ===========================================================================
# TEST GROUP 5: Intentional defects are present
# ===========================================================================

class TestIntentionalDefects:
    """
    Tests that the data-quality defects were actually injected.
    These defects will be caught and handled in Phase 3 (cleaning).
    """

    def test_duplicate_receipts_exist(self, all_data):
        """There should be at least 3 duplicate receipt rows."""
        receipt_ids = [r["receipt_id"] for r in all_data["receipts"]]
        # Count IDs that appear more than once
        from collections import Counter
        counts = Counter(receipt_ids)
        duplicates = [rid for rid, cnt in counts.items() if cnt > 1]
        assert len(duplicates) >= 3, \
            f"Expected at least 3 duplicate receipt IDs, found: {len(duplicates)}"

    def test_whitespace_in_supplier_ids(self, all_data):
        """Some POs should have supplier_id with leading/trailing spaces."""
        has_whitespace = any(
            po["supplier_id"] != po["supplier_id"].strip()
            for po in all_data["purchase_orders"]
        )
        assert has_whitespace, "No whitespace supplier IDs found — defect injection may have failed"

    def test_unmatched_receipt_po_ids_exist(self, all_data):
        """Some receipts should reference PO IDs that don't exist."""
        valid_po_ids = {po["po_id"] for po in all_data["purchase_orders"]}
        unmatched = [
            r for r in all_data["receipts"]
            if r["po_id"] not in valid_po_ids
        ]
        assert len(unmatched) >= 3, \
            f"Expected at least 3 unmatched receipts, found: {len(unmatched)}"

    def test_negative_quantities_exist(self, all_data):
        """Some receipts should have negative received_qty (invalid)."""
        has_negative = any(
            str(r["received_qty"]).strip() == "-1"
            for r in all_data["receipts"]
        )
        assert has_negative, "No negative quantities found — defect injection may have failed"

    def test_missing_date_exists(self, all_data):
        """Some receipts should have an empty receipt_date."""
        has_missing = any(
            r["receipt_date"].strip() == ""
            for r in all_data["receipts"]
        )
        assert has_missing, "No missing dates found — defect injection may have failed"

    def test_invalid_date_exists(self, all_data):
        """Some receipts should have an impossible date like '2025-13-01'."""
        has_invalid = any(
            r["receipt_date"] == "2025-13-01"
            for r in all_data["receipts"]
        )
        assert has_invalid, "No invalid dates found — defect injection may have failed"


# ===========================================================================
# TEST GROUP 6: Reproducibility — same seed produces same data
# ===========================================================================

class TestReproducibility:
    """
    Tests that running the generator twice with the same seed gives
    identical results. This is essential for a consistent demo.
    """

    def test_supplier_ids_are_deterministic(self):
        """Generating suppliers twice should give the same supplier IDs."""
        import random
        from src.config import RANDOM_SEED

        random.seed(RANDOM_SEED)
        first_run = [s["supplier_id"] for s in generate_suppliers()]

        random.seed(RANDOM_SEED)
        second_run = [s["supplier_id"] for s in generate_suppliers()]

        assert first_run == second_run

    def test_purchase_orders_are_deterministic(self):
        """Generating POs twice with the same seed should give identical results."""
        import random
        from src.config import RANDOM_SEED

        supplier_ids = [make_id("SUP", i) for i in range(1, 11)]
        material_ids = [make_id("MAT", i) for i in range(1, 21)]

        random.seed(RANDOM_SEED)
        first_run = generate_purchase_orders(supplier_ids, material_ids)
        first_po_ids = [po["po_id"] for po in first_run]

        random.seed(RANDOM_SEED)
        second_run = generate_purchase_orders(supplier_ids, material_ids)
        second_po_ids = [po["po_id"] for po in second_run]

        assert first_po_ids == second_po_ids


# ===========================================================================
# TEST GROUP 7: CSV files on disk (after main() has been called)
# ===========================================================================

class TestCSVFilesOnDisk:
    """
    Tests that the CSV files actually exist on disk and can be read.
    These tests only run after generate_data.main() has been called.
    """

    def test_all_csv_files_exist(self):
        """All 6 CSV files must exist in data/raw/."""
        expected_files = [
            "suppliers.csv",
            "purchase_orders.csv",
            "receipts.csv",
            "inspections.csv",
            "inventory.csv",
            "production_demand.csv",
        ]
        for filename in expected_files:
            filepath = DATA_RAW_DIR / filename
            assert filepath.exists(), f"Missing file: {filepath}"

    def test_csv_files_readable_by_pandas(self):
        """All CSV files should load correctly with pandas."""
        import pandas as pd
        filenames = [
            "suppliers.csv", "purchase_orders.csv", "receipts.csv",
            "inspections.csv", "inventory.csv", "production_demand.csv",
        ]
        for filename in filenames:
            filepath = DATA_RAW_DIR / filename
            # This will raise an exception if the file is malformed
            df = pd.read_csv(filepath, dtype=str)
            assert len(df) > 0, f"{filename} loaded but has 0 rows"

    def test_suppliers_csv_min_rows(self):
        """suppliers.csv should have exactly 10 rows."""
        rows = read_csv("suppliers.csv")
        assert len(rows) == 10

    def test_purchase_orders_csv_min_rows(self):
        """purchase_orders.csv should have at least 100 rows."""
        rows = read_csv("purchase_orders.csv")
        assert len(rows) >= 100

    def test_inventory_csv_row_count(self):
        """inventory.csv should have exactly 20 rows."""
        rows = read_csv("inventory.csv")
        assert len(rows) == 20

    def test_zero_demand_materials_exist(self):
        """At least 2 materials should have daily_demand = 0."""
        rows = read_csv("production_demand.csv")
        zero_demand = [r for r in rows if r["daily_demand"].strip() == "0.0"]
        assert len(zero_demand) >= 2, \
            f"Expected at least 2 zero-demand materials, found {len(zero_demand)}"

    def test_ids_stored_as_strings(self):
        """
        IDs should be stored as text, not numbers.
        A string ID like 'SUP001' cannot be converted to int.
        """
        rows = read_csv("suppliers.csv")
        for row in rows:
            sid = row["supplier_id"].strip()
            # If ID were numeric, int('SUP001') would raise ValueError — which is GOOD
            try:
                int(sid)
                pytest.fail(f"supplier_id '{sid}' looks like a plain number — should include prefix")
            except ValueError:
                pass   # This is the expected/correct behaviour
