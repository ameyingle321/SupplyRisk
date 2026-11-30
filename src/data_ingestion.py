"""
data_ingestion.py
=================
Reads and validates the 6 raw CSV source files into Pandas DataFrames.

WHY THIS FILE EXISTS:
    Before cleaning or analyzing data, we must safely load the CSV files
    from disk and check that:
    1. Every required file exists.
    2. Every file can be parsed as a valid CSV.
    3. Every file has all required columns defined in src/config.py.

IMPORTANT DESIGN CHOICE:
    We read ALL columns as strings (dtype=str) and disable Pandas' automatic
    NA conversion (keep_default_na=False). Why?
    - Identifiers like "001" or "SUP001" must stay text, never numbers.
    - Invalid dates or negative numbers won't crash pd.read_csv(); instead,
      data_cleaning.py can inspect and quarantine them with clear reasons.
"""

import logging
from pathlib import Path
from typing import Dict, List

import pandas as pd

from src.config import DATA_RAW_DIR, DATASET_SCHEMAS

# Set up a logger for operational messages
logger = logging.getLogger(__name__)


class SchemaValidationError(ValueError):
    """Raised when a CSV file is missing required columns or is malformed."""


def load_csv_file(
    filepath: Path,
    required_columns: List[str],
    dataset_name: str,
) -> pd.DataFrame:
    """
    Loads a single CSV file and validates that its required columns exist.

    Args:
        filepath: Full path to the CSV file.
        required_columns: Column names that must exist in the CSV header.
        dataset_name: Human-readable name of the dataset (for error messages).

    Returns:
        A Pandas DataFrame with all columns read as strings.

    Raises:
        FileNotFoundError: If the CSV file does not exist.
        SchemaValidationError: If the file is empty, malformed, or missing
            any required column.
    """
    if not filepath.exists():
        raise FileNotFoundError(
            f"Required source file for '{dataset_name}' not found: {filepath}"
        )

    try:
        # dtype=str keeps IDs as text; keep_default_na=False keeps blanks as ""
        df = pd.read_csv(filepath, dtype=str, keep_default_na=False)
    except Exception as exc:
        raise SchemaValidationError(
            f"Failed to read CSV file for '{dataset_name}' ({filepath}): {exc}"
        ) from exc

    # Check if the file has any columns at all
    if len(df.columns) == 0:
        raise SchemaValidationError(
            f"CSV file for '{dataset_name}' has no columns: {filepath}"
        )

    # Check for missing required columns
    missing_cols = [col for col in required_columns if col not in df.columns]
    if missing_cols:
        raise SchemaValidationError(
            f"Dataset '{dataset_name}' is missing required columns: {missing_cols}"
        )

    logger.info("Loaded '%s': %d rows, %d columns", dataset_name, len(df), len(df.columns))
    return df


def ingest_all_datasets(raw_dir: Path = DATA_RAW_DIR) -> Dict[str, pd.DataFrame]:
    """
    Loads and validates all 6 required source CSV files from raw_dir.

    Args:
        raw_dir: Directory containing the raw CSV files (default: data/raw/).

    Returns:
        Dictionary mapping dataset name (e.g. 'suppliers') to its DataFrame.

    Raises:
        FileNotFoundError: If any of the 6 CSV files is missing.
        SchemaValidationError: If any CSV file fails schema validation.
    """
    datasets: Dict[str, pd.DataFrame] = {}

    for dataset_name, schema in DATASET_SCHEMAS.items():
        filepath = Path(raw_dir) / schema["filename"]
        df = load_csv_file(
            filepath=filepath,
            required_columns=schema["required_columns"],
            dataset_name=dataset_name,
        )
        datasets[dataset_name] = df

    return datasets
