"""
Centralized configuration for the Supplier Risk Optimization system.

All canonical column names, thresholds, paths, and business-rule parameters
are defined here so they can be reused consistently across the project.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DATA_QUARANTINE_DIR = PROJECT_ROOT / "data" / "quarantine"
DATABASE_DIR = PROJECT_ROOT / "database"
EXPORTS_DIR = PROJECT_ROOT / "exports"

DATABASE_PATH = DATABASE_DIR / "supplier_risk.db"

# ---------------------------------------------------------------------------
# Synthetic-data generation
# ---------------------------------------------------------------------------
RANDOM_SEED = 42

# ---------------------------------------------------------------------------
# Inventory risk thresholds (stock-cover days)
# ---------------------------------------------------------------------------
STOCK_COVER_CRITICAL_THRESHOLD = 3    # < 3 days  → Critical
STOCK_COVER_WARNING_THRESHOLD = 7     # 3 to < 7  → Warning
                                       # >= 7      → Healthy

# ---------------------------------------------------------------------------
# Supplier risk rules (transparent, rule-based)
# ---------------------------------------------------------------------------
SUPPLIER_OTD_CRITICAL = 60            # OTD% below this → high risk factor
SUPPLIER_OTD_WARNING = 80             # OTD% below this → medium risk factor
SUPPLIER_REJECTION_CRITICAL = 15      # Rejection rate above this → high risk
SUPPLIER_REJECTION_WARNING = 5        # Rejection rate above this → medium risk
SUPPLIER_REPEATED_DELAY_THRESHOLD = 2 # >= N overdue POs → repeated-delay flag

# ---------------------------------------------------------------------------
# Dataset reporting / as-of date (fixed for deterministic synthetic data)
# ---------------------------------------------------------------------------
REPORTING_DATE = "2025-06-30"

# ---------------------------------------------------------------------------
# Date format
# ---------------------------------------------------------------------------
DATE_FORMAT = "%Y-%m-%d"

# ---------------------------------------------------------------------------
# Canonical Dataset Schemas (Single Source of Truth)
# ---------------------------------------------------------------------------
DATASET_SCHEMAS = {
    "suppliers": {
        "filename": "suppliers.csv",
        "required_columns": ["supplier_id", "supplier_name", "location"],
        "optional_columns": ["category", "contact_email"],
        "id_columns": ["supplier_id"],
        "date_columns": [],
        "non_negative_numeric_columns": [],
        "positive_numeric_columns": [],
    },
    "purchase_orders": {
        "filename": "purchase_orders.csv",
        "required_columns": [
            "po_id",
            "supplier_id",
            "material_id",
            "ordered_qty",
            "order_date",
            "expected_date",
        ],
        "optional_columns": ["unit_cost"],
        "id_columns": ["po_id", "supplier_id", "material_id"],
        "date_columns": ["order_date", "expected_date"],
        "non_negative_numeric_columns": ["unit_cost"],
        "positive_numeric_columns": ["ordered_qty"],
    },
    "receipts": {
        "filename": "receipts.csv",
        "required_columns": ["receipt_id", "po_id", "received_qty", "receipt_date"],
        "optional_columns": [],
        "id_columns": ["receipt_id", "po_id"],
        "date_columns": ["receipt_date"],
        "non_negative_numeric_columns": ["received_qty"],
        "positive_numeric_columns": [],
    },
    "inspections": {
        "filename": "inspections.csv",
        "required_columns": [
            "inspection_id",
            "receipt_id",
            "rejected_qty",
            "inspection_date",
        ],
        "optional_columns": ["inspection_status"],
        "id_columns": ["inspection_id", "receipt_id"],
        "date_columns": ["inspection_date"],
        "non_negative_numeric_columns": ["rejected_qty"],
        "positive_numeric_columns": [],
    },
    "inventory": {
        "filename": "inventory.csv",
        "required_columns": [
            "material_id",
            "material_name",
            "available_qty",
            "as_of_date",
        ],
        "optional_columns": [],
        "id_columns": ["material_id"],
        "date_columns": ["as_of_date"],
        "non_negative_numeric_columns": ["available_qty"],
        "positive_numeric_columns": [],
    },
    "production_demand": {
        "filename": "production_demand.csv",
        "required_columns": ["material_id", "daily_demand", "as_of_date"],
        "optional_columns": [],
        "id_columns": ["material_id"],
        "date_columns": ["as_of_date"],
        "non_negative_numeric_columns": ["daily_demand"],
        "positive_numeric_columns": [],
    },
}
