"""
data_cleaning.py
================
Cleans the 6 ingested DataFrames using Pandas, quarantines invalid rows with
clear reasons, saves outputs to data/processed/ and data/quarantine/, and
produces a data-quality report.

WHY THIS FILE EXISTS:
    Real-world data contains duplicates, extra spaces, inconsistent casing,
    missing values, negative numbers, invalid dates, and unmatched IDs.
    Instead of silently deleting bad rows, we:
    1. Clean and standardize valid rows into data/processed/.
    2. Move invalid or unmatched rows into data/quarantine/ with a clear
       'quarantine_reason' column so nothing is lost.
    3. Generate a data-quality report summarizing what happened.

SAFE RERUN GUARANTEE:
    Every run overwrites the files in data/processed/ and data/quarantine/
    from scratch based on data/raw/. Raw files are NEVER modified.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from src.config import (
    DATA_PROCESSED_DIR,
    DATA_QUARANTINE_DIR,
    DATA_RAW_DIR,
    DATASET_SCHEMAS,
    DATE_FORMAT,
)
from src.data_ingestion import ingest_all_datasets

logger = logging.getLogger(__name__)


def normalize_identifier(value: str) -> str:
    """
    Normalizes an identifier string by trimming whitespace and uppercasing.

    Example:
        normalize_identifier(" sup001 ") -> "SUP001"
    """
    if value is None:
        return ""
    return str(value).strip().upper()


def _append_quarantine(
    quarantine_frames: List[pd.DataFrame],
    bad_rows: pd.DataFrame,
    reason: str,
) -> None:
    """
    Helper to tag rejected rows with a quarantine_reason and store them.
    """
    if bad_rows.empty:
        return
    flagged = bad_rows.copy()
    flagged["quarantine_reason"] = reason
    quarantine_frames.append(flagged)


def clean_single_dataset(
    df: pd.DataFrame,
    dataset_name: str,
    schema: dict,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, int]]:
    """
    Cleans a single dataset and separates valid rows from quarantined rows.

    Steps performed:
        1. Count original rows and missing values.
        2. Remove exact duplicate rows (quarantined with reason).
        3. Normalize ID columns (strip + uppercase) while keeping original
           values in '<col>_raw' audit columns.
        4. Quarantine rows with missing required fields.
        5. Strictly validate date columns (YYYY-MM-DD) and date order.
        6. Strictly validate numeric columns (non-negative / positive).
        7. Clean optional fields (blank strings become None).

    Args:
        df: Raw DataFrame (all columns as strings).
        dataset_name: Name of the dataset (e.g., 'receipts').
        schema: Schema dictionary from DATASET_SCHEMAS.

    Returns:
        Tuple of:
            - cleaned_df: Valid, cleaned DataFrame.
            - quarantine_df: Rejected rows with 'quarantine_reason' column.
            - stats: Dictionary of row counts for the data-quality report.
    """
    work_df = df.copy()
    original_count = len(work_df)

    # Count total blank cells across all columns before cleaning
    missing_value_count = int((work_df.apply(lambda col: col.str.strip() == "")).sum().sum())

    quarantine_frames: List[pd.DataFrame] = []

    # --- Step 1: Exact duplicate rows ---
    dup_mask = work_df.duplicated(keep="first")
    duplicate_count = int(dup_mask.sum())
    if duplicate_count > 0:
        _append_quarantine(quarantine_frames, work_df[dup_mask], "Exact duplicate row")
        work_df = work_df[~dup_mask].copy()

    # --- Step 2: Preserve raw IDs and normalize ID columns ---
    for id_col in schema["id_columns"]:
        raw_col = f"{id_col}_raw"
        work_df[raw_col] = work_df[id_col]
        work_df[id_col] = work_df[id_col].apply(normalize_identifier)

    # --- Step 3: Check missing required fields ---
    invalid_count = 0
    for req_col in schema["required_columns"]:
        missing_mask = work_df[req_col].astype(str).str.strip() == ""
        if missing_mask.any():
            count = int(missing_mask.sum())
            invalid_count += count
            _append_quarantine(
                quarantine_frames,
                work_df[missing_mask],
                f"Missing required field: {req_col}",
            )
            work_df = work_df[~missing_mask].copy()

    # --- Step 4: Strict date parsing ---
    for date_col in schema["date_columns"]:
        parsed_dates = pd.to_datetime(
            work_df[date_col].astype(str).str.strip(),
            format=DATE_FORMAT,
            errors="coerce",
        )
        bad_date_mask = parsed_dates.isna()
        if bad_date_mask.any():
            count = int(bad_date_mask.sum())
            invalid_count += count
            _append_quarantine(
                quarantine_frames,
                work_df[bad_date_mask],
                f"Invalid date in {date_col} (expected {DATE_FORMAT})",
            )
            work_df = work_df[~bad_date_mask].copy()
            parsed_dates = parsed_dates[~bad_date_mask]

        # Store standardized ISO date string
        work_df[date_col] = parsed_dates.dt.strftime(DATE_FORMAT)

    # --- Step 4b: Sensible date relationship check for purchase_orders ---
    if dataset_name == "purchase_orders" and not work_df.empty:
        order_dt = pd.to_datetime(work_df["order_date"], format=DATE_FORMAT)
        expected_dt = pd.to_datetime(work_df["expected_date"], format=DATE_FORMAT)
        bad_order_mask = expected_dt < order_dt
        if bad_order_mask.any():
            count = int(bad_order_mask.sum())
            invalid_count += count
            _append_quarantine(
                quarantine_frames,
                work_df[bad_order_mask],
                "Invalid date relationship: expected_date is before order_date",
            )
            work_df = work_df[~bad_order_mask].copy()

    # --- Step 5: Numeric validation (positive and non-negative) ---
    for num_col in schema["positive_numeric_columns"]:
        numeric_vals = pd.to_numeric(work_df[num_col], errors="coerce")
        bad_num_mask = numeric_vals.isna() | (numeric_vals <= 0)
        if bad_num_mask.any():
            count = int(bad_num_mask.sum())
            invalid_count += count
            _append_quarantine(
                quarantine_frames,
                work_df[bad_num_mask],
                f"Invalid or non-positive quantity in {num_col}",
            )
            work_df = work_df[~bad_num_mask].copy()
            numeric_vals = numeric_vals[~bad_num_mask]
        work_df[num_col] = numeric_vals

    for num_col in schema["non_negative_numeric_columns"]:
        is_optional = num_col in schema["optional_columns"]
        raw_vals = work_df[num_col].astype(str).str.strip()
        numeric_vals = pd.to_numeric(raw_vals, errors="coerce")

        if is_optional:
            # Optional numeric field: blank is allowed, non-blank invalid or < 0 is bad
            is_blank = raw_vals == ""
            bad_num_mask = (~is_blank) & (numeric_vals.isna() | (numeric_vals < 0))
        else:
            bad_num_mask = numeric_vals.isna() | (numeric_vals < 0)

        if bad_num_mask.any():
            count = int(bad_num_mask.sum())
            invalid_count += count
            _append_quarantine(
                quarantine_frames,
                work_df[bad_num_mask],
                f"Invalid or negative quantity in {num_col}",
            )
            work_df = work_df[~bad_num_mask].copy()
            numeric_vals = numeric_vals[~bad_num_mask]

        work_df[num_col] = numeric_vals

    # --- Step 6: Clean optional text fields ---
    for opt_col in schema["optional_columns"]:
        if opt_col in work_df.columns and opt_col not in schema["non_negative_numeric_columns"]:
            work_df[opt_col] = work_df[opt_col].astype(str).str.strip()
            work_df.loc[work_df[opt_col] == "", opt_col] = pd.NA

    # Combine all quarantined rows for this dataset
    if quarantine_frames:
        quarantine_df = pd.concat(quarantine_frames, ignore_index=True)
    else:
        quarantine_df = pd.DataFrame(columns=list(work_df.columns) + ["quarantine_reason"])

    work_df = work_df.reset_index(drop=True)

    stats = {
        "dataset": dataset_name,
        "original_row_count": original_count,
        "cleaned_row_count": len(work_df),
        "duplicate_count": duplicate_count,
        "missing_value_count": missing_value_count,
        "invalid_record_count": invalid_count,
        "unmatched_identifier_count": 0,  # Updated during cross-dataset check
    }

    return work_df, quarantine_df, stats


def check_unmatched_identifiers(
    cleaned_datasets: Dict[str, pd.DataFrame],
    quarantine_datasets: Dict[str, pd.DataFrame],
    stats_by_dataset: Dict[str, Dict[str, int]],
) -> None:
    """
    Validates foreign-key relationships across cleaned datasets.

    Any child row whose normalized foreign key does not exist in the parent
    dataset is moved to quarantine with a clear reason.

    Relationships checked:
        - purchase_orders.supplier_id -> suppliers.supplier_id
        - purchase_orders.material_id -> inventory.material_id
        - receipts.po_id              -> purchase_orders.po_id
        - inspections.receipt_id      -> receipts.receipt_id
    """
    fk_checks = [
        ("purchase_orders", "supplier_id", "suppliers", "supplier_id"),
        ("purchase_orders", "material_id", "inventory", "material_id"),
        ("receipts", "po_id", "purchase_orders", "po_id"),
        ("inspections", "receipt_id", "receipts", "receipt_id"),
    ]

    for child_name, child_col, parent_name, parent_col in fk_checks:
        child_df = cleaned_datasets[child_name]
        parent_df = cleaned_datasets[parent_name]

        if child_df.empty:
            continue

        valid_parent_ids = set(parent_df[parent_col].dropna().unique())
        unmatched_mask = ~child_df[child_col].isin(valid_parent_ids)

        unmatched_count = int(unmatched_mask.sum())
        if unmatched_count > 0:
            bad_rows = child_df[unmatched_mask].copy()
            bad_rows["quarantine_reason"] = (
                f"Unmatched identifier: {child_col} not found in {parent_name}.{parent_col}"
            )

            # Append to quarantine DataFrame
            existing_q = quarantine_datasets[child_name]
            quarantine_datasets[child_name] = pd.concat(
                [existing_q, bad_rows], ignore_index=True
            )

            # Remove from cleaned DataFrame
            cleaned_datasets[child_name] = child_df[~unmatched_mask].reset_index(drop=True)

            # Update stats
            stats_by_dataset[child_name]["unmatched_identifier_count"] += unmatched_count
            stats_by_dataset[child_name]["cleaned_row_count"] = len(
                cleaned_datasets[child_name]
            )


def run_cleaning_pipeline(
    raw_dir: Path = DATA_RAW_DIR,
    processed_dir: Path = DATA_PROCESSED_DIR,
    quarantine_dir: Path = DATA_QUARANTINE_DIR,
) -> Dict[str, object]:
    """
    Runs the complete Phase 3 pipeline:
        1. Ingest all 6 raw CSVs.
        2. Clean each dataset individually.
        3. Check cross-dataset foreign-key identifiers.
        4. Save cleaned CSVs to data/processed/ (overwriting safely).
        5. Save quarantined CSVs to data/quarantine/ (overwriting safely).
        6. Save data_quality_report.csv and data_quality_report.json.

    Returns:
        Dictionary containing:
            - 'cleaned': dict of cleaned DataFrames
            - 'quarantine': dict of quarantined DataFrames
            - 'report': list of per-dataset quality stat dicts
            - 'totals': overall summary totals dict
    """
    processed_dir = Path(processed_dir)
    quarantine_dir = Path(quarantine_dir)
    processed_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Load raw datasets (never modified)
    raw_datasets = ingest_all_datasets(raw_dir=raw_dir)

    cleaned_datasets: Dict[str, pd.DataFrame] = {}
    quarantine_datasets: Dict[str, pd.DataFrame] = {}
    stats_by_dataset: Dict[str, Dict[str, int]] = {}

    # Step 2: Clean each dataset
    for dataset_name, df in raw_datasets.items():
        schema = DATASET_SCHEMAS[dataset_name]
        clean_df, quar_df, stats = clean_single_dataset(df, dataset_name, schema)
        cleaned_datasets[dataset_name] = clean_df
        quarantine_datasets[dataset_name] = quar_df
        stats_by_dataset[dataset_name] = stats

    # Step 3: Cross-dataset foreign-key checks
    check_unmatched_identifiers(cleaned_datasets, quarantine_datasets, stats_by_dataset)

    # Step 4 & 5: Save cleaned and quarantined CSVs (overwrite = safe reruns)
    for dataset_name, schema in DATASET_SCHEMAS.items():
        filename = schema["filename"]
        cleaned_datasets[dataset_name].to_csv(processed_dir / filename, index=False)

        quar_filename = filename.replace(".csv", "_quarantine.csv")
        quarantine_datasets[dataset_name].to_csv(quarantine_dir / quar_filename, index=False)

    # Step 6: Build and save data-quality report
    report_rows = list(stats_by_dataset.values())
    report_df = pd.DataFrame(report_rows)
    report_df.to_csv(processed_dir / "data_quality_report.csv", index=False)

    totals = {
        "original_row_count": sum(r["original_row_count"] for r in report_rows),
        "cleaned_row_count": sum(r["cleaned_row_count"] for r in report_rows),
        "duplicate_count": sum(r["duplicate_count"] for r in report_rows),
        "missing_value_count": sum(r["missing_value_count"] for r in report_rows),
        "invalid_record_count": sum(r["invalid_record_count"] for r in report_rows),
        "unmatched_identifier_count": sum(
            r["unmatched_identifier_count"] for r in report_rows
        ),
    }

    report_payload = {"datasets": report_rows, "totals": totals}
    with open(processed_dir / "data_quality_report.json", "w", encoding="utf-8") as f:
        json.dump(report_payload, f, indent=2)

    logger.info("Phase 3 cleaning pipeline complete. Totals: %s", totals)

    return {
        "cleaned": cleaned_datasets,
        "quarantine": quarantine_datasets,
        "report": report_rows,
        "totals": totals,
    }
