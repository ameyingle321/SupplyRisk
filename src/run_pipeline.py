"""
run_pipeline.py
===============
Command-line entry point to run the complete data & analytics pipeline:
    1. Data Ingestion & Cleaning (Phase 3)
    2. Data Reconciliation Engine (Phase 4)
    3. SQLite Database Load (Phase 5)
    4. Analytics & Transparent Risk Engine (Phase 6)

Usage:
    python -m src.run_pipeline
"""

import logging

from src.analytics import run_analytics_pipeline
from src.config import DATABASE_PATH
from src.data_cleaning import run_cleaning_pipeline
from src.database import run_database_load
from src.reconciliation import run_reconciliation


def main() -> None:
    """Runs the full pipeline and prints summaries for all stages."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s - %(name)s - %(message)s",
    )

    print("=" * 70)
    print("Supplier Risk Optimization — Full Pipeline (Phases 3–6)")
    print("=" * 70)

    # Phase 3: Ingestion & Cleaning
    result = run_cleaning_pipeline()
    totals = result["totals"]
    print(
        f"\n[Phase 3] Cleaning: {totals['original_row_count']} raw -> "
        f"{totals['cleaned_row_count']} clean "
        f"(dup={totals['duplicate_count']}, invalid={totals['invalid_record_count']}, "
        f"unmatched={totals['unmatched_identifier_count']})"
    )

    # Phase 4: Reconciliation
    rec_result = run_reconciliation()
    print(
        f"[Phase 4] Reconciliation: {len(rec_result['reconciled_purchase_orders'])} POs, "
        f"{len(rec_result['reconciled_materials'])} materials, "
        f"{len(rec_result['reconciliation_issues'])} issues"
    )

    # Phase 5: Database Load
    db_counts = run_database_load()
    print(f"[Phase 5] Database loaded at {DATABASE_PATH}: {db_counts}")

    # Phase 6: Analytics & Risk Engine
    analytics_res = run_analytics_pipeline()
    summary = analytics_res["summary_payload"]
    proc = summary["procurement_totals"]

    print("\n[Phase 6] Analytics & Risk Summary:")
    print("-" * 70)
    print(f"  Total POs            : {proc['total_po_count']} (Completed: {proc['completed_po_count']}, Overdue: {proc['overdue_po_count']})")
    print(f"  Total Ordered Qty    : {proc['total_ordered_qty']:,.0f}")
    print(f"  Total Received Qty   : {proc['total_received_qty']:,.0f}")
    print(f"  Total Accepted Qty   : {proc['total_accepted_qty']:,.0f}")
    print(f"  Total Rejected Qty   : {proc['total_rejected_qty']:,.0f}")
    print(f"  Total Pending Qty    : {proc['total_pending_qty']:,.0f}")
    print(f"  Total PO Value       : {proc['total_po_value']:,.2f}" if proc['total_po_value'] is not None else "  Total PO Value       : Not available")
    print(f"  Supplier Risk        : {summary['supplier_risk_counts']}")
    print(f"  Inventory Risk       : {summary['inventory_risk_counts']}")
    print(f"  Alerts Generated     : {summary['alert_counts_by_severity']}")
    print("=" * 70)


if __name__ == "__main__":
    main()
