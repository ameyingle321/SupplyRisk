"""
test_cleaning.py
================
Automated tests for Phase 3: Data Ingestion, Cleaning, Quarantine, and
Data-Quality Reporting.

Covers:
    - Missing source file
    - Missing required column
    - Exact duplicate row removal + quarantine
    - Identifier normalization (whitespace/case) + raw value preservation
    - Missing required identifier / required field
    - Invalid date & invalid date relationship
    - Negative / invalid quantity
    - Optional field missing (kept cleanly)
    - Unmatched foreign-key identifier
    - Repeated pipeline execution (no duplicate accumulation)
    - Real dataset pipeline verification
"""

import hashlib
import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_PROCESSED_DIR, DATA_QUARANTINE_DIR, DATA_RAW_DIR, DATASET_SCHEMAS
from src.data_cleaning import (
    clean_single_dataset,
    normalize_identifier,
    run_cleaning_pipeline,
)
from src.data_ingestion import SchemaValidationError, ingest_all_datasets, load_csv_file


def _file_sha256(path: Path) -> str:
    """Computes SHA-256 hash of a file to prove it was not modified."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _create_minimal_raw_dir(base_dir: Path) -> Path:
    """Helper that creates a tiny, valid set of 6 CSVs in a temp directory."""
    raw = base_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    pd.DataFrame([
        {"supplier_id": "SUP001", "supplier_name": "Acme", "location": "Mumbai", "category": "Metals", "contact_email": ""},
    ]).to_csv(raw / "suppliers.csv", index=False)

    pd.DataFrame([
        {"po_id": "PO001", "supplier_id": " sup001 ", "material_id": "mat001", "ordered_qty": "100", "order_date": "2025-01-01", "expected_date": "2025-01-10", "unit_cost": ""},
    ]).to_csv(raw / "purchase_orders.csv", index=False)

    pd.DataFrame([
        {"receipt_id": "REC001", "po_id": "PO001", "received_qty": "100", "receipt_date": "2025-01-09"},
    ]).to_csv(raw / "receipts.csv", index=False)

    pd.DataFrame([
        {"inspection_id": "INS001", "receipt_id": "REC001", "rejected_qty": "2", "inspection_date": "2025-01-10", "inspection_status": "Fail"},
    ]).to_csv(raw / "inspections.csv", index=False)

    pd.DataFrame([
        {"material_id": "MAT001", "material_name": "Steel", "available_qty": "50", "as_of_date": "2025-06-30"},
    ]).to_csv(raw / "inventory.csv", index=False)

    pd.DataFrame([
        {"material_id": "MAT001", "daily_demand": "10", "as_of_date": "2025-06-30"},
    ]).to_csv(raw / "production_demand.csv", index=False)

    return raw


class TestIngestion:
    """Tests for src/data_ingestion.py."""

    def test_missing_file_raises_file_not_found(self, tmp_path):
        """Missing CSV file should raise FileNotFoundError."""
        missing_path = tmp_path / "suppliers.csv"
        with pytest.raises(FileNotFoundError):
            load_csv_file(missing_path, ["supplier_id", "supplier_name", "location"], "suppliers")

    def test_missing_required_column_raises_schema_error(self, tmp_path):
        """CSV missing a required column should raise SchemaValidationError."""
        bad_csv = tmp_path / "suppliers.csv"
        pd.DataFrame([{"supplier_id": "SUP001", "supplier_name": "Acme"}]).to_csv(
            bad_csv, index=False
        )
        with pytest.raises(SchemaValidationError):
            load_csv_file(bad_csv, ["supplier_id", "supplier_name", "location"], "suppliers")

    def test_ingest_all_reads_ids_as_strings(self, tmp_path):
        """All columns must be loaded as strings so IDs are never converted to numbers."""
        raw_dir = _create_minimal_raw_dir(tmp_path)
        datasets = ingest_all_datasets(raw_dir=raw_dir)
        assert len(datasets) == 6
        assert pd.api.types.is_string_dtype(datasets["suppliers"]["supplier_id"])


class TestCleaningRules:
    """Tests for individual cleaning rules in src/data_cleaning.py."""

    def test_normalize_identifier(self):
        assert normalize_identifier(" sup001 ") == "SUP001"
        assert normalize_identifier("mat005") == "MAT005"
        assert normalize_identifier(None) == ""

    def test_exact_duplicate_removed_and_quarantined(self):
        df = pd.DataFrame([
            {"receipt_id": "REC001", "po_id": "PO001", "received_qty": "50", "receipt_date": "2025-02-01"},
            {"receipt_id": "REC001", "po_id": "PO001", "received_qty": "50", "receipt_date": "2025-02-01"},
        ])
        clean_df, quar_df, stats = clean_single_dataset(df, "receipts", DATASET_SCHEMAS["receipts"])
        assert len(clean_df) == 1
        assert len(quar_df) == 1
        assert stats["duplicate_count"] == 1
        assert "duplicate" in quar_df.iloc[0]["quarantine_reason"].lower()

    def test_whitespace_and_case_normalized_with_raw_preserved(self):
        df = pd.DataFrame([
            {
                "po_id": " po001 ",
                "supplier_id": " sup001 ",
                "material_id": "mat001",
                "ordered_qty": "10",
                "order_date": "2025-01-01",
                "expected_date": "2025-01-10",
                "unit_cost": "100",
            }
        ])
        clean_df, quar_df, _ = clean_single_dataset(
            df, "purchase_orders", DATASET_SCHEMAS["purchase_orders"]
        )
        assert len(clean_df) == 1
        assert len(quar_df) == 0
        assert clean_df.iloc[0]["po_id"] == "PO001"
        assert clean_df.iloc[0]["supplier_id"] == "SUP001"
        assert clean_df.iloc[0]["material_id"] == "MAT001"
        assert clean_df.iloc[0]["supplier_id_raw"] == " sup001 "

    def test_missing_required_identifier_quarantined(self):
        df = pd.DataFrame([
            {"receipt_id": "", "po_id": "PO001", "received_qty": "25", "receipt_date": "2025-02-01"},
        ])
        clean_df, quar_df, stats = clean_single_dataset(df, "receipts", DATASET_SCHEMAS["receipts"])
        assert len(clean_df) == 0
        assert len(quar_df) == 1
        assert stats["invalid_record_count"] == 1
        assert "Missing required field: receipt_id" in quar_df.iloc[0]["quarantine_reason"]

    def test_invalid_date_quarantined(self):
        df = pd.DataFrame([
            {"receipt_id": "REC002", "po_id": "PO001", "received_qty": "25", "receipt_date": "2025-13-45"},
        ])
        clean_df, quar_df, stats = clean_single_dataset(df, "receipts", DATASET_SCHEMAS["receipts"])
        assert len(clean_df) == 0
        assert len(quar_df) == 1
        assert stats["invalid_record_count"] == 1
        assert "Invalid date" in quar_df.iloc[0]["quarantine_reason"]

    def test_expected_date_before_order_date_quarantined(self):
        df = pd.DataFrame([
            {
                "po_id": "PO002",
                "supplier_id": "SUP001",
                "material_id": "MAT001",
                "ordered_qty": "10",
                "order_date": "2025-05-10",
                "expected_date": "2025-05-01",
                "unit_cost": "50",
            }
        ])
        clean_df, quar_df, stats = clean_single_dataset(
            df, "purchase_orders", DATASET_SCHEMAS["purchase_orders"]
        )
        assert len(clean_df) == 0
        assert len(quar_df) == 1
        assert stats["invalid_record_count"] == 1

    def test_negative_quantity_quarantined(self):
        df = pd.DataFrame([
            {"receipt_id": "REC003", "po_id": "PO001", "received_qty": "-5", "receipt_date": "2025-02-01"},
        ])
        clean_df, quar_df, stats = clean_single_dataset(df, "receipts", DATASET_SCHEMAS["receipts"])
        assert len(clean_df) == 0
        assert len(quar_df) == 1
        assert stats["invalid_record_count"] == 1
        assert "negative" in quar_df.iloc[0]["quarantine_reason"].lower()

    def test_optional_field_missing_is_kept(self):
        df = pd.DataFrame([
            {"supplier_id": "SUP001", "supplier_name": "Acme", "location": "Mumbai", "category": "", "contact_email": ""},
        ])
        clean_df, quar_df, _ = clean_single_dataset(df, "suppliers", DATASET_SCHEMAS["suppliers"])
        assert len(clean_df) == 1
        assert len(quar_df) == 0
        assert pd.isna(clean_df.iloc[0]["category"])


class TestFullPipeline:
    """Tests for end-to-end pipeline execution and idempotency."""

    def test_unmatched_foreign_key_quarantined_and_idempotent(self, tmp_path):
        raw_dir = _create_minimal_raw_dir(tmp_path)
        # Add an unmatched receipt pointing to PO9999
        receipts_path = raw_dir / "receipts.csv"
        df_rec = pd.read_csv(receipts_path, dtype=str)
        df_rec = pd.concat([
            df_rec,
            pd.DataFrame([{"receipt_id": "REC999", "po_id": "PO9999", "received_qty": "10", "receipt_date": "2025-02-01"}]),
        ], ignore_index=True)
        df_rec.to_csv(receipts_path, index=False)

        proc_dir = tmp_path / "processed"
        quar_dir = tmp_path / "quarantine"

        # Run pipeline twice to verify idempotency (no duplicate accumulation)
        res1 = run_cleaning_pipeline(raw_dir=raw_dir, processed_dir=proc_dir, quarantine_dir=quar_dir)
        res2 = run_cleaning_pipeline(raw_dir=raw_dir, processed_dir=proc_dir, quarantine_dir=quar_dir)

        assert res1["totals"]["unmatched_identifier_count"] == 1
        assert res1["totals"] == res2["totals"]
        assert len(pd.read_csv(proc_dir / "receipts.csv")) == 1
        quar_rec = pd.read_csv(quar_dir / "receipts_quarantine.csv")
        assert len(quar_rec) == 1
        assert "Unmatched identifier" in quar_rec.iloc[0]["quarantine_reason"]

    def test_real_raw_data_pipeline_preserves_raw_and_quarantines_defects(self):
        """Runs pipeline on actual data/raw/ and verifies raw files stay unchanged."""
        raw_hashes_before = {
            f.name: _file_sha256(f) for f in sorted(DATA_RAW_DIR.glob("*.csv"))
        }

        result = run_cleaning_pipeline(
            raw_dir=DATA_RAW_DIR,
            processed_dir=DATA_PROCESSED_DIR,
            quarantine_dir=DATA_QUARANTINE_DIR,
        )

        raw_hashes_after = {
            f.name: _file_sha256(f) for f in sorted(DATA_RAW_DIR.glob("*.csv"))
        }
        assert raw_hashes_before == raw_hashes_after, "Raw files must NEVER be modified!"

        totals = result["totals"]
        assert totals["duplicate_count"] >= 3
        assert totals["invalid_record_count"] >= 6
        assert totals["unmatched_identifier_count"] >= 3
        assert (DATA_PROCESSED_DIR / "data_quality_report.csv").exists()
        assert (DATA_PROCESSED_DIR / "data_quality_report.json").exists()

        # Every quarantined row across all quarantine CSVs must have a non-empty reason
        for q_file in DATA_QUARANTINE_DIR.glob("*_quarantine.csv"):
            q_df = pd.read_csv(q_file)
            if not q_df.empty:
                assert "quarantine_reason" in q_df.columns
                assert q_df["quarantine_reason"].notna().all()
                assert (q_df["quarantine_reason"].astype(str).str.strip() != "").all()
