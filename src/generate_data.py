"""
generate_data.py
================
Generates synthetic (fake) source data for the Supplier Risk project.

WHY THIS FILE EXISTS:
    Real procurement data is confidential and not available for a college
    project. We generate realistic-looking fake data with a fixed random
    seed so the data is always identical every time you run it.

HOW IT WORKS:
    1. We use Python's random module with a fixed seed (42) so results are
       always the same — this is called "deterministic" or "reproducible".
    2. We create 6 CSV files matching the schema in docs/data_dictionary.md
    3. We deliberately introduce some data-quality problems (duplicates,
       whitespace in IDs, etc.) so we can demonstrate cleaning them later.

RUN THIS FILE:
    python -m src.generate_data

OUTPUT:
    6 CSV files in data/raw/
"""

import csv           # built-in Python module for reading/writing CSV files
import os            # built-in module for file and folder operations
import random        # built-in module for generating random numbers
import sys
from datetime import date, timedelta  # for working with dates

# Add the project root to Python's path so we can import src.config
# This is needed when running as a module with: python -m src.generate_data
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import (
    DATA_RAW_DIR,
    RANDOM_SEED,
    REPORTING_DATE,
)


# ===========================================================================
# CONSTANTS — fixed values used throughout this generator
# ===========================================================================

# The fixed "today" date for our synthetic dataset.
# Using a fixed date means the data looks the same every time.
REPORT_DATE = date.fromisoformat(REPORTING_DATE)   # 2025-06-30

# How many of each entity to create
NUM_SUPPLIERS = 10
NUM_MATERIALS = 20
NUM_POS = 120           # purchase orders
RECEIPT_RATIO = 1.15    # on average, 1.15 receipts per PO (some POs get 2)

# Intentional data-quality defect counts (for demonstrating cleaning)
NUM_DUPLICATE_ROWS = 3        # rows that are exact duplicates
NUM_WHITESPACE_IDS = 4        # IDs with extra spaces (e.g., " SUP001")
NUM_INVALID_DATES = 2         # rows with dates like "2025-13-01"
NUM_UNMATCHED_IDS = 3         # receipts pointing to non-existent PO IDs
NUM_NEGATIVE_QTYS = 2         # rows with quantity = -1
NUM_MISSING_REQUIRED = 2      # rows missing a required field (will be blank)


# ===========================================================================
# STEP 1: Set the random seed
# ===========================================================================

# Setting a seed means: every "random" number will be the same each run.
# Think of it as saving your random dice rolls — you get the same sequence.
random.seed(RANDOM_SEED)


# ===========================================================================
# HELPER FUNCTIONS
# ===========================================================================

def random_date(start: date, end: date) -> date:
    """
    Returns a random date between start and end (inclusive).

    Example:
        random_date(date(2025, 1, 1), date(2025, 6, 30))
        → could return date(2025, 3, 15)
    """
    # Calculate total number of days between start and end
    delta_days = (end - start).days
    # Pick a random number of days to add to start
    random_days = random.randint(0, delta_days)
    return start + timedelta(days=random_days)


def make_id(prefix: str, number: int, digits: int = 3) -> str:
    """
    Creates a formatted ID string like 'SUP001', 'PO042', 'MAT015'.

    Args:
        prefix: Text prefix, e.g., 'SUP', 'PO', 'MAT'
        number: The numeric part
        digits: How many digits to zero-pad to (default 3)

    Returns:
        A formatted string like 'SUP001'

    Example:
        make_id('SUP', 3)   → 'SUP003'
        make_id('PO', 42)   → 'PO042'
    """
    return f"{prefix}{str(number).zfill(digits)}"


def save_csv(filename: str, fieldnames: list, rows: list) -> None:
    """
    Saves a list of dictionaries to a CSV file.

    Args:
        filename: Just the file name (e.g., 'suppliers.csv')
        fieldnames: List of column names (the CSV header)
        rows: List of dictionaries, one per row

    The file is saved to the data/raw/ directory defined in config.py.
    """
    filepath = DATA_RAW_DIR / filename

    # Open the file for writing (newline='' is required for csv module on Windows)
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()     # writes the column names as the first row
        writer.writerows(rows)   # writes all the data rows

    print(f"  Created: {filepath}  ({len(rows)} rows)")


# ===========================================================================
# STEP 2: Generate SUPPLIERS
# ===========================================================================

def generate_suppliers() -> list:
    """
    Creates 10 synthetic supplier records.

    Returns:
        A list of 10 dictionaries, each representing one supplier.

    Each supplier has: supplier_id, supplier_name, location, category,
    contact_email.
    """
    # Fixed lists to make the data look realistic and readable
    supplier_names = [
        "Acme Metals Ltd",
        "Bright Components Co",
        "Crescent Electronics",
        "Delta Parts Inc",
        "Evergreen Supplies",
        "Falcon Materials Corp",
        "Global Plastics Ltd",
        "Horizon Hardware",
        "Iron Ridge Industries",
        "Jade Precision Works",
    ]
    locations = [
        "Mumbai", "Pune", "Delhi", "Chennai", "Bangalore",
        "Hyderabad", "Ahmedabad", "Kolkata", "Jaipur", "Surat",
    ]
    categories = [
        "Metals", "Electronics", "Electronics", "Plastics", "Chemicals",
        "Raw Materials", "Plastics", "Hardware", "Metals", "Precision Parts",
    ]

    suppliers = []
    for i in range(1, NUM_SUPPLIERS + 1):
        idx = i - 1   # zero-based index for the lists above
        suppliers.append({
            "supplier_id":    make_id("SUP", i),
            "supplier_name":  supplier_names[idx],
            "location":       locations[idx],
            "category":       categories[idx],
            "contact_email":  f"contact@{supplier_names[idx].split()[0].lower()}.com",
        })

    return suppliers


# ===========================================================================
# STEP 3: Generate MATERIALS (used in inventory and demand)
# ===========================================================================

def generate_materials() -> list:
    """
    Creates 20 synthetic material records.

    Returns:
        A list of 20 dictionaries with material_id and material_name.

    Materials are referenced by purchase_orders, inventory, and
    production_demand. We define them here so all three files share
    the same material IDs.
    """
    material_names = [
        "Steel Rod 10mm",        "Copper Wire 2mm",       "Aluminum Sheet 3mm",
        "Rubber Gasket Type A",  "Plastic Housing B2",    "Circuit Board v3",
        "Bearing Set 6202",      "Hydraulic Hose 8mm",    "Stainless Bolt M8",
        "Glass Fiber Panel",     "LED Strip 5V",          "Silicone Seal Ring",
        "Carbon Brush Set",      "Titanium Plate 5mm",    "Polyurethane Foam",
        "Ceramic Filter Disc",   "Brass Fitting 1/2in",   "Nylon Gear 40T",
        "Magnesium Alloy Rod",   "Zinc Die Cast Housing",
    ]

    materials = []
    for i in range(1, NUM_MATERIALS + 1):
        materials.append({
            "material_id":   make_id("MAT", i),
            "material_name": material_names[i - 1],
        })
    return materials


# ===========================================================================
# STEP 4: Generate PURCHASE ORDERS
# ===========================================================================

def generate_purchase_orders(supplier_ids: list, material_ids: list) -> list:
    """
    Creates 120 synthetic purchase orders.

    Args:
        supplier_ids: List of valid supplier ID strings (e.g., ['SUP001', ...])
        material_ids: List of valid material ID strings (e.g., ['MAT001', ...])

    Returns:
        A list of 120 dictionaries, each representing one purchase order.

    Business logic included:
        - Each PO has a random supplier, material, quantity, order date,
          and expected delivery date (5–60 days after order)
        - Some POs are for high-value materials (larger quantities)
    """
    # Date range for PO order dates: Jan 2024 to Mar 2025
    po_start = date(2024, 1, 1)
    po_end   = date(2025, 3, 31)

    purchase_orders = []
    for i in range(1, NUM_POS + 1):
        order_date = random_date(po_start, po_end)

        # Lead time: supplier promises delivery in 5 to 60 days
        lead_time_days = random.randint(5, 60)
        expected_date = order_date + timedelta(days=lead_time_days)

        # Ordered quantity: 50 to 500 units
        ordered_qty = random.randint(50, 500)

        # Optional unit cost: 10 to 1000 rupees per unit
        unit_cost = round(random.uniform(10.0, 1000.0), 2)

        purchase_orders.append({
            "po_id":         make_id("PO", i),
            "supplier_id":   random.choice(supplier_ids),
            "material_id":   random.choice(material_ids),
            "ordered_qty":   ordered_qty,
            "order_date":    order_date.isoformat(),
            "expected_date": expected_date.isoformat(),
            "unit_cost":     unit_cost,
        })

    return purchase_orders


# ===========================================================================
# STEP 5: Generate RECEIPTS
# ===========================================================================

def generate_receipts(purchase_orders: list) -> list:
    """
    Creates receipts (deliveries) for each purchase order.

    Args:
        purchase_orders: List of PO dictionaries from generate_purchase_orders()

    Returns:
        A list of receipt dictionaries.

    Business scenarios modelled:
        - ~60% of POs get one full receipt
        - ~25% of POs get two partial receipts (split delivery)
        - ~10% of POs get a partial receipt only (still pending)
        - ~5% of POs get no receipt (open/not yet delivered)
        - Some receipts are LATE (arrived after expected_date)
        - A few POs get over-received (more than ordered)
    """
    receipts = []
    receipt_counter = 1

    for po in purchase_orders:
        po_id        = po["po_id"]
        ordered_qty  = int(po["ordered_qty"])
        order_date   = date.fromisoformat(po["order_date"])
        expected_date = date.fromisoformat(po["expected_date"])

        # Randomly decide the delivery scenario for this PO
        scenario = random.random()  # random float between 0.0 and 1.0

        if scenario < 0.05:
            # 5% chance: no receipt at all (open PO)
            continue

        elif scenario < 0.15:
            # 10% chance: partial receipt only — PO is still incomplete
            # Receive 30–70% of ordered quantity
            received_qty = int(ordered_qty * random.uniform(0.3, 0.7))

            # Arrive sometime after order_date, possibly after expected_date
            receipt_date = order_date + timedelta(days=random.randint(3, 90))

            receipts.append({
                "receipt_id":   make_id("REC", receipt_counter),
                "po_id":        po_id,
                "received_qty": received_qty,
                "receipt_date": receipt_date.isoformat(),
            })
            receipt_counter += 1

        elif scenario < 0.40:
            # 25% chance: two partial receipts (split delivery)
            # First receipt: 40–60% of quantity
            first_pct = random.uniform(0.4, 0.6)
            first_qty = int(ordered_qty * first_pct)
            second_qty = ordered_qty - first_qty  # remaining

            # First receipt arrives on or near expected date
            first_date = order_date + timedelta(days=random.randint(3, 50))

            # Second receipt arrives a few weeks later
            second_date = first_date + timedelta(days=random.randint(5, 30))

            receipts.append({
                "receipt_id":   make_id("REC", receipt_counter),
                "po_id":        po_id,
                "received_qty": first_qty,
                "receipt_date": first_date.isoformat(),
            })
            receipt_counter += 1

            receipts.append({
                "receipt_id":   make_id("REC", receipt_counter),
                "po_id":        po_id,
                "received_qty": second_qty,
                "receipt_date": second_date.isoformat(),
            })
            receipt_counter += 1

        elif scenario < 0.44:
            # 4% chance: over-receipt (10–20% more than ordered)
            received_qty = int(ordered_qty * random.uniform(1.10, 1.20))
            receipt_date = order_date + timedelta(days=random.randint(3, 70))
            receipts.append({
                "receipt_id":   make_id("REC", receipt_counter),
                "po_id":        po_id,
                "received_qty": received_qty,
                "receipt_date": receipt_date.isoformat(),
            })
            receipt_counter += 1

        else:
            # ~56% chance: one full receipt
            received_qty = ordered_qty  # exactly as ordered

            # Some are late (arrive after expected_date), some are on time
            if random.random() < 0.25:
                # 25% of full receipts are late
                days_late = random.randint(1, 20)
                receipt_date = expected_date + timedelta(days=days_late)
            else:
                # On time or early
                days_before = random.randint(0, 5)
                receipt_date = expected_date - timedelta(days=days_before)
                # Ensure receipt_date is at least 1 day after order_date
                if receipt_date <= order_date:
                    receipt_date = order_date + timedelta(days=1)

            receipts.append({
                "receipt_id":   make_id("REC", receipt_counter),
                "po_id":        po_id,
                "received_qty": received_qty,
                "receipt_date": receipt_date.isoformat(),
            })
            receipt_counter += 1

    return receipts


# ===========================================================================
# STEP 6: Generate INSPECTIONS
# ===========================================================================

def generate_inspections(receipts: list) -> list:
    """
    Creates quality inspection records for receipts.

    Args:
        receipts: List of receipt dictionaries from generate_receipts()

    Returns:
        A list of inspection dictionaries.

    Business scenarios:
        - ~80% of receipts get one inspection
        - ~15% get two inspections (split inspection, additive rejected_qty)
        - ~5% get no inspection
        - Rejection rate varies: most are low, a few are high
        - rejected_qty is never more than received_qty per receipt
    """
    inspections = []
    inspection_counter = 1
    statuses = ["Pass", "Fail", "Partial"]

    for receipt in receipts:
        receipt_id   = receipt["receipt_id"]
        received_qty = int(receipt["received_qty"])
        receipt_date = date.fromisoformat(receipt["receipt_date"])

        scenario = random.random()

        if scenario < 0.05:
            # No inspection for this receipt
            continue

        # Inspection date is 1–5 days after receipt date
        insp_date = receipt_date + timedelta(days=random.randint(1, 5))

        # Rejection rate for this receipt: usually 0–5%, occasionally up to 30%
        if random.random() < 0.10:
            # 10% of receipts have high rejection (10–30%)
            rejection_pct = random.uniform(0.10, 0.30)
        else:
            # 90% have low or zero rejection (0–5%)
            rejection_pct = random.uniform(0.0, 0.05)

        total_rejected = int(received_qty * rejection_pct)

        if scenario < 0.80:
            # Single inspection
            status = "Fail" if total_rejected > 0 else "Pass"
            inspections.append({
                "inspection_id":     make_id("INS", inspection_counter),
                "receipt_id":        receipt_id,
                "rejected_qty":      total_rejected,
                "inspection_date":   insp_date.isoformat(),
                "inspection_status": status,
            })
            inspection_counter += 1

        else:
            # Two inspections (split, additive)
            # Split the total rejection across two inspection events
            first_rejected  = int(total_rejected * random.uniform(0.3, 0.7))
            second_rejected = total_rejected - first_rejected

            inspections.append({
                "inspection_id":     make_id("INS", inspection_counter),
                "receipt_id":        receipt_id,
                "rejected_qty":      first_rejected,
                "inspection_date":   insp_date.isoformat(),
                "inspection_status": "Partial",
            })
            inspection_counter += 1

            second_date = insp_date + timedelta(days=random.randint(1, 3))
            inspections.append({
                "inspection_id":     make_id("INS", inspection_counter),
                "receipt_id":        receipt_id,
                "rejected_qty":      second_rejected,
                "inspection_date":   second_date.isoformat(),
                "inspection_status": "Fail" if second_rejected > 0 else "Pass",
            })
            inspection_counter += 1

    return inspections


# ===========================================================================
# STEP 7: Generate INVENTORY
# ===========================================================================

def generate_inventory(materials: list) -> list:
    """
    Creates current inventory levels for all 20 materials.

    Args:
        materials: List of material dictionaries from generate_materials()

    Returns:
        A list of 20 inventory dictionaries.

    Inventory risk levels are deliberately varied:
        - Some materials have critical low stock (< 3 days cover)
        - Some have warning level stock (3–7 days cover)
        - Most are healthy (> 7 days cover)
    """
    inventory_date = "2025-06-30"   # fixed as-of date matching reporting date

    inventory = []
    for mat in materials:
        # Assign stock levels to create a mix of risk levels
        # We'll use material number to control stock level deterministically
        mat_num = int(mat["material_id"].replace("MAT", ""))

        if mat_num <= 3:
            # Critical low stock: 0–50 units
            available_qty = random.randint(0, 50)
        elif mat_num <= 6:
            # Warning level stock: 51–200 units
            available_qty = random.randint(51, 200)
        else:
            # Healthy stock: 201–1500 units
            available_qty = random.randint(201, 1500)

        inventory.append({
            "material_id":   mat["material_id"],
            "material_name": mat["material_name"],
            "available_qty": available_qty,
            "as_of_date":    inventory_date,
        })

    return inventory


# ===========================================================================
# STEP 8: Generate PRODUCTION DEMAND
# ===========================================================================

def generate_production_demand(materials: list) -> list:
    """
    Creates daily production demand for all 20 materials.

    Args:
        materials: List of material dictionaries from generate_materials()

    Returns:
        A list of 20 demand dictionaries.

    Some materials have zero demand (not in active production).
    This tests our "not available" stock cover logic.
    """
    demand_date = "2025-06-30"   # same as inventory date

    demand = []
    for mat in materials:
        mat_num = int(mat["material_id"].replace("MAT", ""))

        if mat_num in [8, 15]:
            # Two materials with zero demand (not in active production)
            daily_demand = 0.0
        else:
            # Random demand: 5 to 100 units per day
            daily_demand = round(random.uniform(5.0, 100.0), 1)

        demand.append({
            "material_id":  mat["material_id"],
            "daily_demand": daily_demand,
            "as_of_date":   demand_date,
        })

    return demand


# ===========================================================================
# STEP 9: Inject intentional data-quality defects
# ===========================================================================

def inject_defects(receipts: list, purchase_orders: list) -> dict:
    """
    Adds intentional data-quality problems to demonstrate cleaning.

    Args:
        receipts: The clean receipts list
        purchase_orders: The clean POs list

    Returns:
        A dictionary with keys 'receipts' and 'purchase_orders' containing
        the modified lists with defects injected.

    Defects injected:
        1. Exact duplicate rows (same row repeated)
        2. IDs with extra whitespace (' SUP001' instead of 'SUP001')
        3. IDs with wrong case ('sup001' instead of 'SUP001')
        4. Receipts pointing to non-existent PO IDs (unmatched foreign keys)
        5. Rows with negative quantities (data entry error)
        6. Rows with missing required fields (blank values)
        7. Rows with invalid dates (e.g., month=13)
    """
    # Work on copies so we don't modify the originals
    receipts = list(receipts)
    purchase_orders = list(purchase_orders)

    # --- Defect 1: Exact duplicate rows ---
    # Pick 3 existing receipts and append them again (duplicates)
    for i in range(NUM_DUPLICATE_ROWS):
        duplicate = dict(receipts[i * 5])   # copy an existing row
        receipts.append(duplicate)

    # --- Defect 2: Whitespace in IDs (in purchase_orders) ---
    # Grab 2 POs and add leading space to their supplier_id
    po_indices_for_whitespace = [5, 15]
    for idx in po_indices_for_whitespace:
        purchase_orders[idx]["supplier_id"] = " " + purchase_orders[idx]["supplier_id"]

    # --- Defect 3: Wrong case in IDs (in purchase_orders) ---
    # Grab 2 POs and lowercase their material_id
    po_indices_for_case = [25, 35]
    for idx in po_indices_for_case:
        purchase_orders[idx]["material_id"] = purchase_orders[idx]["material_id"].lower()

    # --- Defect 4: Unmatched foreign keys in receipts ---
    # Inject 3 receipts pointing to PO IDs that don't exist
    for i in range(NUM_UNMATCHED_IDS):
        receipts.append({
            "receipt_id":   make_id("REC", 9000 + i),   # unique IDs
            "po_id":        f"PO999{i}",                 # non-existent PO
            "received_qty": random.randint(10, 100),
            "receipt_date": "2025-04-15",
        })

    # --- Defect 5: Negative quantities in receipts ---
    # Inject 2 receipts with received_qty = -1 (invalid)
    for i in range(NUM_NEGATIVE_QTYS):
        receipts.append({
            "receipt_id":   make_id("REC", 9100 + i),
            "po_id":        purchase_orders[10]["po_id"],   # valid PO
            "received_qty": -1,                             # INVALID
            "receipt_date": "2025-05-01",
        })

    # --- Defect 6: Missing required field (receipt_date is blank) ---
    for i in range(NUM_MISSING_REQUIRED):
        receipts.append({
            "receipt_id":   make_id("REC", 9200 + i),
            "po_id":        purchase_orders[20]["po_id"],   # valid PO
            "received_qty": 100,
            "receipt_date": "",                             # MISSING date
        })

    # --- Defect 7: Invalid date (month 13 doesn't exist) ---
    for i in range(NUM_INVALID_DATES):
        receipts.append({
            "receipt_id":   make_id("REC", 9300 + i),
            "po_id":        purchase_orders[30]["po_id"],   # valid PO
            "received_qty": 50,
            "receipt_date": "2025-13-01",   # INVALID: month 13
        })

    return {
        "receipts":        receipts,
        "purchase_orders": purchase_orders,
    }


# ===========================================================================
# STEP 10: Schema validation — check the generated data before saving
# ===========================================================================

def validate_schema(dataset_name: str, rows: list, required_columns: list) -> bool:
    """
    Checks that all required columns exist in every row of a dataset.

    Args:
        dataset_name: Name of the dataset (for error messages)
        rows: List of dictionaries representing the rows
        required_columns: List of column names that must be present

    Returns:
        True if validation passes, False if any required column is missing.

    This is a basic sanity check to catch programmer mistakes — it does NOT
    check the actual data values (that happens in the cleaning phase).
    """
    if not rows:
        print(f"  WARNING: {dataset_name} has 0 rows!")
        return False

    # Check that every required column appears as a key in each row
    for i, row in enumerate(rows):
        for col in required_columns:
            if col not in row:
                print(f"  ERROR: {dataset_name} row {i} is missing column '{col}'")
                return False

    print(f"  Schema OK: {dataset_name} — all required columns present")
    return True


# ===========================================================================
# MAIN FUNCTION — orchestrates all the steps
# ===========================================================================

def main():
    """
    Main entry point. Runs all data generation steps in order.

    Steps:
        1. Create output directories if they don't exist
        2. Generate each dataset
        3. Inject intentional defects
        4. Validate schema
        5. Save each dataset to data/raw/
    """
    print("=" * 60)
    print("Synthetic Data Generator")
    print(f"Random seed: {RANDOM_SEED} (results are always identical)")
    print(f"Reporting date: {REPORTING_DATE}")
    print("=" * 60)

    # --- Create data directories if they don't exist ---
    os.makedirs(DATA_RAW_DIR, exist_ok=True)

    # --- Generate base data ---
    print("\n[1/6] Generating suppliers...")
    suppliers = generate_suppliers()

    print("[2/6] Generating materials...")
    materials = generate_materials()

    # Extract just the ID lists for use in PO and inventory generation
    supplier_ids = [s["supplier_id"] for s in suppliers]
    material_ids = [m["material_id"] for m in materials]

    print("[3/6] Generating purchase orders...")
    purchase_orders = generate_purchase_orders(supplier_ids, material_ids)

    print("[4/6] Generating receipts...")
    receipts = generate_receipts(purchase_orders)

    print("[5/6] Generating inspections...")
    inspections = generate_inspections(receipts)

    print("[6/6] Generating inventory and production demand...")
    inventory = generate_inventory(materials)
    production_demand = generate_production_demand(materials)

    # --- Inject intentional data-quality defects ---
    print("\n[+] Injecting intentional data-quality defects...")
    defected = inject_defects(receipts, purchase_orders)
    receipts        = defected["receipts"]
    purchase_orders = defected["purchase_orders"]

    # --- Validate schema before saving ---
    print("\n[+] Validating schemas...")
    all_ok = True
    all_ok &= validate_schema("suppliers",          suppliers,          ["supplier_id", "supplier_name", "location"])
    all_ok &= validate_schema("purchase_orders",    purchase_orders,    ["po_id", "supplier_id", "material_id", "ordered_qty", "order_date", "expected_date"])
    all_ok &= validate_schema("receipts",           receipts,           ["receipt_id", "po_id", "received_qty", "receipt_date"])
    all_ok &= validate_schema("inspections",        inspections,        ["inspection_id", "receipt_id", "rejected_qty", "inspection_date"])
    all_ok &= validate_schema("inventory",          inventory,          ["material_id", "material_name", "available_qty", "as_of_date"])
    all_ok &= validate_schema("production_demand",  production_demand,  ["material_id", "daily_demand", "as_of_date"])

    if not all_ok:
        print("\nERROR: Schema validation failed. Aborting.")
        return

    # --- Save to CSV files ---
    print("\n[+] Saving CSV files to data/raw/...")
    save_csv("suppliers.csv",          ["supplier_id", "supplier_name", "location", "category", "contact_email"],                              suppliers)
    save_csv("purchase_orders.csv",    ["po_id", "supplier_id", "material_id", "ordered_qty", "order_date", "expected_date", "unit_cost"],     purchase_orders)
    save_csv("receipts.csv",           ["receipt_id", "po_id", "received_qty", "receipt_date"],                                                receipts)
    save_csv("inspections.csv",        ["inspection_id", "receipt_id", "rejected_qty", "inspection_date", "inspection_status"],               inspections)
    save_csv("inventory.csv",          ["material_id", "material_name", "available_qty", "as_of_date"],                                        inventory)
    save_csv("production_demand.csv",  ["material_id", "daily_demand", "as_of_date"],                                                          production_demand)

    # --- Summary ---
    print("\n" + "=" * 60)
    print("Data generation complete!")
    print(f"  Suppliers:         {len(suppliers)}")
    print(f"  Materials:         {len(materials)}")
    print(f"  Purchase Orders:   {len(purchase_orders)}")
    print(f"  Receipts:          {len(receipts)}  (includes {NUM_DUPLICATE_ROWS} duplicates, {NUM_UNMATCHED_IDS} unmatched, {NUM_NEGATIVE_QTYS} negative, {NUM_MISSING_REQUIRED} missing date, {NUM_INVALID_DATES} invalid date)")
    print(f"  Inspections:       {len(inspections)}")
    print(f"  Inventory:         {len(inventory)}")
    print(f"  Production Demand: {len(production_demand)}")
    print("=" * 60)
    print("\nKnown defects injected (for cleaning demo):")
    print(f"  Duplicate rows:          {NUM_DUPLICATE_ROWS}")
    print(f"  Whitespace in IDs:       2 (supplier_id in POs)")
    print(f"  Wrong-case IDs:          2 (material_id in POs)")
    print(f"  Unmatched receipt PO IDs:{NUM_UNMATCHED_IDS}")
    print(f"  Negative quantities:     {NUM_NEGATIVE_QTYS}")
    print(f"  Missing required fields: {NUM_MISSING_REQUIRED}")
    print(f"  Invalid dates:           {NUM_INVALID_DATES}")
    print("=" * 60)


# This block runs only when you execute this file directly
# (not when it's imported by another file)
if __name__ == "__main__":
    main()
