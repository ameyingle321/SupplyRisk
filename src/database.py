"""
database.py
===========
SQLite database layer using SQLAlchemy.

WHY THIS FILE EXISTS:
    Processed CSV files are great for inspection, but a database gives us:
    1. Structured tables with Primary Keys (unique IDs) and Foreign Keys
       (links between tables).
    2. Fast queries and filtering for the dashboard.
    3. Transactions: if an import fails halfway, everything rolls back so
       we never get half-loaded, broken data.

TABLES CREATED:
    - suppliers
    - materials
    - purchase_orders
    - receipts
    - inspections
    - inventory
    - production_demand
    - reconciliation_issues

Note: Keep all database code here. Do NOT put business calculations or
Streamlit UI code in this file.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    event,
    inspect,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session

from src.config import DATA_PROCESSED_DIR, DATABASE_PATH

logger = logging.getLogger(__name__)


# ===========================================================================
# SQLAlchemy Base & Table Definitions
# ===========================================================================

class Base(DeclarativeBase):
    """Base class for all SQLAlchemy table models."""


class Supplier(Base):
    __tablename__ = "suppliers"

    supplier_id = Column(String, primary_key=True)
    supplier_name = Column(String, nullable=False)
    location = Column(String, nullable=False)
    category = Column(String, nullable=True)
    contact_email = Column(String, nullable=True)
    supplier_id_raw = Column(String, nullable=True)


class Material(Base):
    __tablename__ = "materials"

    material_id = Column(String, primary_key=True)
    material_name = Column(String, nullable=True)
    material_id_raw = Column(String, nullable=True)
    available_qty = Column(Float, nullable=False, default=0.0)
    daily_demand = Column(Float, nullable=False, default=0.0)
    inventory_as_of_date = Column(String, nullable=True)
    demand_as_of_date = Column(String, nullable=True)
    po_count = Column(Integer, nullable=False, default=0)
    total_ordered_qty = Column(Float, nullable=False, default=0.0)
    total_received_qty = Column(Float, nullable=False, default=0.0)
    total_rejected_qty = Column(Float, nullable=False, default=0.0)
    total_accepted_qty = Column(Float, nullable=False, default=0.0)
    total_pending_qty = Column(Float, nullable=False, default=0.0)
    po_ids = Column(Text, nullable=True)
    in_inventory = Column(Boolean, nullable=False, default=True)
    in_demand = Column(Boolean, nullable=False, default=True)
    as_of_date_mismatch = Column(Boolean, nullable=False, default=False)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    po_id = Column(String, primary_key=True)
    supplier_id = Column(
        String, ForeignKey("suppliers.supplier_id"), nullable=False, index=True
    )
    material_id = Column(
        String, ForeignKey("materials.material_id"), nullable=False, index=True
    )
    ordered_qty = Column(Float, nullable=False)
    order_date = Column(String, nullable=False, index=True)
    expected_date = Column(String, nullable=False, index=True)
    unit_cost = Column(Float, nullable=True)
    po_id_raw = Column(String, nullable=True)
    supplier_id_raw = Column(String, nullable=True)
    material_id_raw = Column(String, nullable=True)
    supplier_name = Column(String, nullable=True)
    received_qty_total = Column(Float, nullable=False, default=0.0)
    rejected_qty_total = Column(Float, nullable=False, default=0.0)
    receipt_count = Column(Integer, nullable=False, default=0)
    receipt_ids = Column(Text, nullable=True)
    inspection_ids = Column(Text, nullable=True)
    last_receipt_date = Column(String, nullable=True)
    accepted_qty = Column(Float, nullable=False, default=0.0)
    pending_qty = Column(Float, nullable=False, default=0.0)
    over_received_qty = Column(Float, nullable=False, default=0.0)
    has_rejection_anomaly = Column(Boolean, nullable=False, default=False)
    supplier_matched = Column(Boolean, nullable=False, default=True)
    completion_date = Column(String, nullable=True)
    status = Column(String, nullable=True, index=True)
    is_on_time = Column(Boolean, nullable=True)
    is_overdue = Column(Boolean, nullable=False, default=False)


class Receipt(Base):
    __tablename__ = "receipts"

    receipt_id = Column(String, primary_key=True)
    po_id = Column(
        String, ForeignKey("purchase_orders.po_id"), nullable=False, index=True
    )
    received_qty = Column(Float, nullable=False)
    receipt_date = Column(String, nullable=False, index=True)
    receipt_id_raw = Column(String, nullable=True)
    po_id_raw = Column(String, nullable=True)


class Inspection(Base):
    __tablename__ = "inspections"

    inspection_id = Column(String, primary_key=True)
    receipt_id = Column(
        String, ForeignKey("receipts.receipt_id"), nullable=False, index=True
    )
    rejected_qty = Column(Float, nullable=False)
    inspection_date = Column(String, nullable=False, index=True)
    inspection_status = Column(String, nullable=True)
    inspection_id_raw = Column(String, nullable=True)
    receipt_id_raw = Column(String, nullable=True)


class Inventory(Base):
    __tablename__ = "inventory"

    material_id = Column(
        String, ForeignKey("materials.material_id"), primary_key=True
    )
    material_name = Column(String, nullable=False)
    available_qty = Column(Float, nullable=False)
    as_of_date = Column(String, nullable=False, index=True)
    material_id_raw = Column(String, nullable=True)


class ProductionDemand(Base):
    __tablename__ = "production_demand"

    material_id = Column(
        String, ForeignKey("materials.material_id"), primary_key=True
    )
    daily_demand = Column(Float, nullable=False)
    as_of_date = Column(String, nullable=False, index=True)
    material_id_raw = Column(String, nullable=True)


class ReconciliationIssue(Base):
    __tablename__ = "reconciliation_issues"

    id = Column(Integer, primary_key=True, autoincrement=True)
    issue_type = Column(String, nullable=False, index=True)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    related_id = Column(String, nullable=True)
    details = Column(Text, nullable=True)


# Order used when reading counts and clearing tables
TABLE_MODELS = [
    Supplier,
    Material,
    PurchaseOrder,
    Receipt,
    Inspection,
    Inventory,
    ProductionDemand,
    ReconciliationIssue,
]


# ===========================================================================
# Connection & Table Helpers
# ===========================================================================

def get_engine(db_path: Path = DATABASE_PATH) -> Engine:
    """
    Creates a SQLAlchemy Engine connected to the SQLite database file.

    Automatically creates the parent directory if needed and enables
    SQLite foreign-key enforcement (PRAGMA foreign_keys = ON).
    """
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(f"sqlite:///{db_path}", future=True)

    # Enable foreign key constraints on every SQLite connection
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_tables(engine: Engine) -> None:
    """Creates all database tables if they do not already exist."""
    Base.metadata.create_all(engine)


def get_all_table_names(engine: Engine) -> List[str]:
    """Returns a sorted list of all table names in the database."""
    inspector = inspect(engine)
    return sorted(inspector.get_table_names())


def _clean_nan(value: Any) -> Any:
    """Converts Pandas NaN/NA values to Python None for safe SQL insertion."""
    if pd.isna(value):
        return None
    return value


def _to_bool(value: Any, default: bool = False) -> Any:
    """Safely converts CSV boolean/string values to Python bool or None."""
    if pd.isna(value) or value == "":
        return None if default is None else default
    if isinstance(value, bool):
        return value
    text_val = str(value).strip().lower()
    if text_val in ("true", "1", "yes"):
        return True
    if text_val in ("false", "0", "no"):
        return False
    return default


def _load_csv_or_fail(filepath: Path, dtype: Dict[str, Any] = None) -> pd.DataFrame:
    """Loads a CSV file, raising FileNotFoundError if it does not exist."""
    if not filepath.exists():
        raise FileNotFoundError(f"Required processed CSV not found: {filepath}")
    return pd.read_csv(filepath, dtype=dtype or {})


# ===========================================================================
# Import & Query Functions
# ===========================================================================

def import_processed_data_to_db(
    engine: Engine,
    processed_dir: Path = DATA_PROCESSED_DIR,
) -> Dict[str, int]:
    """
    Imports cleaned and reconciled CSVs into SQLite inside a single transaction.

    Why a single transaction?
        If any file is missing or any constraint fails, SQLAlchemy rolls back
        the entire import so the database is never left half-updated.

    Why delete before insert?
        Clearing existing rows in reverse foreign-key order before inserting
        ensures running the pipeline multiple times never creates duplicates.

    Returns:
        Dictionary mapping table name to imported row count.
    """
    processed_dir = Path(processed_dir)
    create_tables(engine)

    # Read all required CSVs before opening the transaction
    suppliers_df = _load_csv_or_fail(
        processed_dir / "suppliers.csv",
        dtype={"supplier_id": str, "supplier_id_raw": str},
    )
    materials_df = _load_csv_or_fail(
        processed_dir / "reconciled_materials.csv",
        dtype={"material_id": str, "material_id_raw": str, "po_ids": str},
    )
    pos_df = _load_csv_or_fail(
        processed_dir / "reconciled_purchase_orders.csv",
        dtype={
            "po_id": str,
            "supplier_id": str,
            "material_id": str,
            "po_id_raw": str,
            "supplier_id_raw": str,
            "material_id_raw": str,
            "receipt_ids": str,
            "inspection_ids": str,
        },
    )
    receipts_df = _load_csv_or_fail(
        processed_dir / "receipts.csv",
        dtype={"receipt_id": str, "po_id": str, "receipt_id_raw": str, "po_id_raw": str},
    )
    inspections_df = _load_csv_or_fail(
        processed_dir / "inspections.csv",
        dtype={
            "inspection_id": str,
            "receipt_id": str,
            "inspection_id_raw": str,
            "receipt_id_raw": str,
        },
    )
    inventory_df = _load_csv_or_fail(
        processed_dir / "inventory.csv",
        dtype={"material_id": str, "material_id_raw": str},
    )
    demand_df = _load_csv_or_fail(
        processed_dir / "production_demand.csv",
        dtype={"material_id": str, "material_id_raw": str},
    )
    issues_df = _load_csv_or_fail(
        processed_dir / "reconciliation_issues.csv",
        dtype={"entity_id": str, "related_id": str},
    )

    try:
        with Session(engine) as session:
            with session.begin():
                # Clear tables in reverse foreign-key order to avoid FK errors
                for model in reversed(TABLE_MODELS):
                    session.query(model).delete()

                # 1. Suppliers
                for _, row in suppliers_df.iterrows():
                    session.add(Supplier(
                        supplier_id=str(row["supplier_id"]),
                        supplier_name=str(row["supplier_name"]),
                        location=str(row["location"]),
                        category=_clean_nan(row.get("category")),
                        contact_email=_clean_nan(row.get("contact_email")),
                        supplier_id_raw=_clean_nan(row.get("supplier_id_raw")),
                    ))

                # 2. Materials (from reconciled_materials.csv)
                for _, row in materials_df.iterrows():
                    session.add(Material(
                        material_id=str(row["material_id"]),
                        material_name=_clean_nan(row.get("material_name")),
                        material_id_raw=_clean_nan(row.get("material_id_raw")),
                        available_qty=float(row.get("available_qty") or 0.0),
                        daily_demand=float(row.get("daily_demand") or 0.0),
                        inventory_as_of_date=_clean_nan(row.get("inventory_as_of_date")),
                        demand_as_of_date=_clean_nan(row.get("demand_as_of_date")),
                        po_count=int(row.get("po_count") or 0),
                        total_ordered_qty=float(row.get("total_ordered_qty") or 0.0),
                        total_received_qty=float(row.get("total_received_qty") or 0.0),
                        total_rejected_qty=float(row.get("total_rejected_qty") or 0.0),
                        total_accepted_qty=float(row.get("total_accepted_qty") or 0.0),
                        total_pending_qty=float(row.get("total_pending_qty") or 0.0),
                        po_ids=_clean_nan(row.get("po_ids")),
                        in_inventory=_to_bool(row.get("in_inventory"), True),
                        in_demand=_to_bool(row.get("in_demand"), True),
                        as_of_date_mismatch=_to_bool(row.get("as_of_date_mismatch"), False),
                    ))

                # Flush parent tables before inserting child tables with FKs
                session.flush()

                # 3. Purchase Orders (from reconciled_purchase_orders.csv)
                for _, row in pos_df.iterrows():
                    session.add(PurchaseOrder(
                        po_id=str(row["po_id"]),
                        supplier_id=str(row["supplier_id"]),
                        material_id=str(row["material_id"]),
                        ordered_qty=float(row["ordered_qty"]),
                        order_date=str(row["order_date"]),
                        expected_date=str(row["expected_date"]),
                        unit_cost=_clean_nan(row.get("unit_cost")),
                        po_id_raw=_clean_nan(row.get("po_id_raw")),
                        supplier_id_raw=_clean_nan(row.get("supplier_id_raw")),
                        material_id_raw=_clean_nan(row.get("material_id_raw")),
                        supplier_name=_clean_nan(row.get("supplier_name")),
                        received_qty_total=float(row.get("received_qty_total") or 0.0),
                        rejected_qty_total=float(row.get("rejected_qty_total") or 0.0),
                        receipt_count=int(row.get("receipt_count") or 0),
                        receipt_ids=_clean_nan(row.get("receipt_ids")),
                        inspection_ids=_clean_nan(row.get("inspection_ids")),
                        last_receipt_date=_clean_nan(row.get("last_receipt_date")),
                        accepted_qty=float(row.get("accepted_qty") or 0.0),
                        pending_qty=float(row.get("pending_qty") or 0.0),
                        over_received_qty=float(row.get("over_received_qty") or 0.0),
                        has_rejection_anomaly=_to_bool(row.get("has_rejection_anomaly"), False),
                        supplier_matched=_to_bool(row.get("supplier_matched"), True),
                        completion_date=_clean_nan(row.get("completion_date")),
                        status=_clean_nan(row.get("status")),
                        is_on_time=_to_bool(row.get("is_on_time"), default=None),
                        is_overdue=_to_bool(row.get("is_overdue"), False),
                    ))
                session.flush()

                # 4. Receipts
                for _, row in receipts_df.iterrows():
                    session.add(Receipt(
                        receipt_id=str(row["receipt_id"]),
                        po_id=str(row["po_id"]),
                        received_qty=float(row["received_qty"]),
                        receipt_date=str(row["receipt_date"]),
                        receipt_id_raw=_clean_nan(row.get("receipt_id_raw")),
                        po_id_raw=_clean_nan(row.get("po_id_raw")),
                    ))
                session.flush()

                # 5. Inspections
                for _, row in inspections_df.iterrows():
                    session.add(Inspection(
                        inspection_id=str(row["inspection_id"]),
                        receipt_id=str(row["receipt_id"]),
                        rejected_qty=float(row["rejected_qty"]),
                        inspection_date=str(row["inspection_date"]),
                        inspection_status=_clean_nan(row.get("inspection_status")),
                        inspection_id_raw=_clean_nan(row.get("inspection_id_raw")),
                        receipt_id_raw=_clean_nan(row.get("receipt_id_raw")),
                    ))

                # 6. Inventory
                for _, row in inventory_df.iterrows():
                    session.add(Inventory(
                        material_id=str(row["material_id"]),
                        material_name=str(row["material_name"]),
                        available_qty=float(row["available_qty"]),
                        as_of_date=str(row["as_of_date"]),
                        material_id_raw=_clean_nan(row.get("material_id_raw")),
                    ))

                # 7. Production Demand
                for _, row in demand_df.iterrows():
                    session.add(ProductionDemand(
                        material_id=str(row["material_id"]),
                        daily_demand=float(row["daily_demand"]),
                        as_of_date=str(row["as_of_date"]),
                        material_id_raw=_clean_nan(row.get("material_id_raw")),
                    ))

                # 8. Reconciliation Issues
                for _, row in issues_df.iterrows():
                    session.add(ReconciliationIssue(
                        issue_type=str(row["issue_type"]),
                        entity_type=str(row["entity_type"]),
                        entity_id=str(row["entity_id"]),
                        related_id=_clean_nan(row.get("related_id")),
                        details=_clean_nan(row.get("details")),
                    ))

    except Exception as exc:
        logger.error("Database import failed and was rolled back: %s", exc)
        raise

    counts = get_table_counts(engine)
    logger.info("Database import succeeded. Row counts: %s", counts)
    return counts


def read_table(engine: Engine, table_name: str) -> pd.DataFrame:
    """
    Reads all rows from a database table into a Pandas DataFrame.

    Args:
        engine: SQLAlchemy Engine.
        table_name: Exact table name (must exist in the database).

    Returns:
        DataFrame with all rows from the table.
    """
    valid_tables = set(get_all_table_names(engine))
    if table_name not in valid_tables:
        raise ValueError(
            f"Unknown table '{table_name}'. Available tables: {sorted(valid_tables)}"
        )
    with engine.connect() as conn:
        return pd.read_sql_query(text(f"SELECT * FROM {table_name}"), conn)


def get_table_counts(engine: Engine) -> Dict[str, int]:
    """Returns a dictionary of {table_name: row_count} for all 8 tables."""
    counts: Dict[str, int] = {}
    with Session(engine) as session:
        for model in TABLE_MODELS:
            counts[model.__tablename__] = session.query(model).count()
    return counts


def run_database_load(
    db_path: Path = DATABASE_PATH,
    processed_dir: Path = DATA_PROCESSED_DIR,
) -> Dict[str, int]:
    """
    Convenience function to initialize the database and import all CSVs.
    """
    engine = get_engine(db_path=db_path)
    create_tables(engine)
    return import_processed_data_to_db(engine=engine, processed_dir=processed_dir)
