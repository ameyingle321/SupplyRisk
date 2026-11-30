"""
exports.py
==========
Helper functions to export filtered alert evidence and tables to CSV.
"""

from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import EXPORTS_DIR


def export_dataframe_to_csv(
    df: pd.DataFrame,
    filename: str,
    export_dir: Path = EXPORTS_DIR,
) -> Path:
    """
    Saves a DataFrame to exports/<filename> and returns the file path.
    """
    export_dir = Path(export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)
    out_path = export_dir / filename
    df.to_csv(out_path, index=False)
    return out_path


def get_alert_evidence(
    alert_row: pd.Series,
    reconciled_pos_df: pd.DataFrame,
    inventory_risk_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Returns the exact underlying source rows (POs or inventory materials)
    that caused the selected alert.
    """
    entity_type = str(alert_row.get("entity_type", ""))
    entity_id = str(alert_row.get("entity_id", ""))
    source_ids = [
        s.strip()
        for s in str(alert_row.get("source_record_ids", "")).split(",")
        if s.strip()
    ]

    if entity_type == "material" and not inventory_risk_df.empty:
        return inventory_risk_df[inventory_risk_df["material_id"] == entity_id].copy()

    if entity_type == "supplier" and not reconciled_pos_df.empty:
        if source_ids:
            matched = reconciled_pos_df[reconciled_pos_df["po_id"].isin(source_ids)]
            if not matched.empty:
                return matched.copy()
        return reconciled_pos_df[reconciled_pos_df["supplier_id"] == entity_id].copy()

    if entity_type == "purchase_order" and not reconciled_pos_df.empty:
        return reconciled_pos_df[reconciled_pos_df["po_id"] == entity_id].copy()

    return pd.DataFrame([alert_row.to_dict()])
