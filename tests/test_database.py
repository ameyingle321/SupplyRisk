"""
test_database.py
================
Automated tests for Phase 5: SQLite + SQLAlchemy Database Layer.

Uses temporary SQLite databases (via pytest's tmp_path) for isolated unit
tests, and also verifies the real database created at DATABASE_PATH.

Covers:
    - Database creation and table/column existence
    - Primary key & foreign key constraints
    - Successful CSV import and exact row counts
    - Duplicate prevention and safe repeated imports (idempotency)
    - Transaction rollback on import failure
    - Source ID preservation (raw IDs, receipt_ids, inspection_ids)
    - Database contents matching source CSVs
"""

import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_PROCESSED_DIR, DATABASE_PATH
from src.database import (
    Supplier,
    create_tables,
    get_all_table_names,
    get_engine,
    get_table_counts,
    import_processed_data_to_db,
    read_table,
    run_database_load,
)


class TestDatabaseSchemaAndConstraints:
    """Tests for table creation, columns, primary keys, and foreign keys."""

    def test_tables_and_columns_created(self, tmp_path):
        db_path = tmp_path / "test.db"
        engine = get_engine(db_path)
        create_tables(engine)

        assert db_path.exists()
        tables = get_all_table_names(engine)
        expected_tables = sorted([
            "suppliers",
            "materials",
            "purchase_orders",
            "receipts",
            "inspections",
            "inventory",
            "production_demand",
            "reconciliation_issues",
        ])
        assert tables == expected_tables

        insp = inspect(engine)
        po_cols = {col["name"] for col in insp.get_columns("purchase_orders")}
        assert {"po_id", "supplier_id", "material_id", "ordered_qty", "receipt_ids"}.issubset(po_cols)

    def test_primary_key_prevents_duplicate_supplier(self, tmp_path):
        engine = get_engine(tmp_path / "pk_test.db")
        create_tables(engine)

        with Session(engine) as session:
            session.add(Supplier(supplier_id="SUP001", supplier_name="Acme", location="Mumbai"))
            session.commit()

        with pytest.raises(IntegrityError):
            with Session(engine) as session:
                session.add(Supplier(supplier_id="SUP001", supplier_name="Duplicate", location="Delhi"))
                session.commit()

    def test_foreign_key_constraint_enforced(self, tmp_path):
        engine = get_engine(tmp_path / "fk_test.db")
        create_tables(engine)

        # Copy processed CSVs into tmp_path and inject an invalid supplier_id on a PO
        proc_copy = tmp_path / "processed"
        shutil.copytree(DATA_PROCESSED_DIR, proc_copy)

        pos_path = proc_copy / "reconciled_purchase_orders.csv"
        pos_df = pd.read_csv(pos_path, dtype=str)
        pos_df.loc[0, "supplier_id"] = "SUP_DOES_NOT_EXIST"
        pos_df.to_csv(pos_path, index=False)

        with pytest.raises(IntegrityError):
            import_processed_data_to_db(engine, processed_dir=proc_copy)


class TestDatabaseImportsAndRollback:
    """Tests for CSV import, idempotency, rollback, and data integrity."""

    def test_import_counts_and_safe_repeated_import(self, tmp_path):
        engine = get_engine(tmp_path / "import_test.db")

        counts_1 = import_processed_data_to_db(engine, processed_dir=DATA_PROCESSED_DIR)
        counts_2 = import_processed_data_to_db(engine, processed_dir=DATA_PROCESSED_DIR)

        assert counts_1 == counts_2
        assert counts_1["suppliers"] == 10
        assert counts_1["materials"] == 20
        assert counts_1["purchase_orders"] == 120
        assert counts_1["receipts"] == 138
        assert counts_1["inspections"] == 165
        assert counts_1["inventory"] == 20
        assert counts_1["production_demand"] == 20

    def test_transaction_rollback_preserves_existing_data(self, tmp_path):
        """
        If a second import fails mid-transaction (e.g. FK violation),
        the original committed rows must remain untouched.
        """
        engine = get_engine(tmp_path / "rollback_test.db")
        initial_counts = import_processed_data_to_db(engine, processed_dir=DATA_PROCESSED_DIR)

        # Prepare a broken dataset copy that fails on FK constraint after deleting/inserting
        bad_proc = tmp_path / "bad_processed"
        shutil.copytree(DATA_PROCESSED_DIR, bad_proc)
        pos_path = bad_proc / "reconciled_purchase_orders.csv"
        pos_df = pd.read_csv(pos_path, dtype=str)
        pos_df.loc[0, "supplier_id"] = "SUP_INVALID"
        pos_df.to_csv(pos_path, index=False)

        with pytest.raises(IntegrityError):
            import_processed_data_to_db(engine, processed_dir=bad_proc)

        # Existing data must still be intact due to transaction rollback
        after_counts = get_table_counts(engine)
        assert after_counts == initial_counts

    def test_database_matches_csv_and_preserves_source_ids(self, tmp_path):
        engine = get_engine(tmp_path / "verify_test.db")
        import_processed_data_to_db(engine, processed_dir=DATA_PROCESSED_DIR)

        db_pos = read_table(engine, "purchase_orders")
        csv_pos = pd.read_csv(DATA_PROCESSED_DIR / "reconciled_purchase_orders.csv", dtype={"po_id": str})

        assert len(db_pos) == len(csv_pos)
        assert db_pos["ordered_qty"].sum() == pytest.approx(csv_pos["ordered_qty"].sum())
        assert db_pos["received_qty_total"].sum() == pytest.approx(csv_pos["received_qty_total"].sum())

        # Verify raw IDs and traceability columns are preserved
        assert "supplier_id_raw" in db_pos.columns
        assert "receipt_ids" in db_pos.columns
        assert db_pos["supplier_id_raw"].notna().all()

    def test_real_database_load(self):
        counts = run_database_load(db_path=DATABASE_PATH, processed_dir=DATA_PROCESSED_DIR)
        assert DATABASE_PATH.exists()
        assert counts["suppliers"] == 10
        assert counts["purchase_orders"] == 120
