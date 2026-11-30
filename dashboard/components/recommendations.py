"""
dashboard/components/recommendations.py
------------------------------------------
Rule-based procurement recommendations derived from real analytics data.

WHY THIS FILE EXISTS:
  Executives and procurement managers need clear, actionable next steps
  (e.g., which materials need urgent reordering, which suppliers need
  review, and which overdue POs require follow-up).

  All recommendations are calculated deterministically from the real
  inventory risk, supplier risk, and reconciled PO datasets — never hardcoded.

VIVA TIP:
  "Every recommendation cites its exact source ID (material_id, supplier_id,
   or po_id) and the numbers that triggered it, so there is no guesswork."
"""

import pandas as pd


def _safe_float(value, default: float = 0.0) -> float:
    """Safely convert a value to float, returning default if None or NaN."""
    if value is None or pd.isna(value):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def build_procurement_recommendations(
    inventory_risk_df: pd.DataFrame,
    supplier_risk_df: pd.DataFrame,
    reconciled_pos_df: pd.DataFrame,
    target_cover_days: int = 14,
) -> pd.DataFrame:
    """
    Generate actionable procurement recommendations from real backend outputs.

    Rules:
      1. Inventory Shortage (Critical / Warning):
         Recommend ordering enough units to reach target_cover_days (default 14 days),
         accounting for available_qty and pending_inbound_qty.
      2. High-Risk Suppliers:
         Recommend supplier performance review / backup sourcing with exact risk reasons.
      3. Overdue Purchase Orders:
         Recommend expediting POs where is_overdue is True and pending_qty > 0.

    Args:
      inventory_risk_df (pd.DataFrame): Output from calculate_inventory_risk().
      supplier_risk_df  (pd.DataFrame): Output from assess_supplier_risk().
      reconciled_pos_df (pd.DataFrame): Output from reconcile_purchase_orders().
      target_cover_days (int)         : Desired stock-cover days for reorder qty.

    Returns:
      pd.DataFrame: Recommendations with columns:
        priority, category, entity_id, entity_name, recommended_action, reason
    """
    rows = []

    # 1. Inventory reorder recommendations for Critical and Warning materials
    if not inventory_risk_df.empty and "risk_level" in inventory_risk_df.columns:
        urgent_inv = inventory_risk_df[
            inventory_risk_df["risk_level"].isin(["Critical", "Warning"])
        ]
        for _, mat in urgent_inv.iterrows():
            risk_level = str(mat["risk_level"])
            priority = "High" if risk_level == "Critical" else "Medium"
            daily_demand = _safe_float(mat.get("daily_demand"))
            available = _safe_float(mat.get("available_qty"))
            pending_in = _safe_float(mat.get("pending_inbound_qty"))
            cover_val = mat.get("stock_cover_days")
            cover_str = f"{_safe_float(cover_val):.1f}" if cover_val is not None and not pd.isna(cover_val) else "N/A"

            # Calculate recommended reorder quantity to reach target cover
            target_qty = daily_demand * target_cover_days
            suggested_order = max(0, round(target_qty - available - pending_in))

            if suggested_order > 0:
                action = (
                    f"Place urgent PO for ~{suggested_order:,} units "
                    f"(to reach {target_cover_days}-day stock cover)"
                )
            else:
                action = (
                    f"Expedite {pending_in:,.0f} pending inbound units "
                    f"(already ordered)"
                )

            rows.append({
                "priority": priority,
                "category": "Inventory Reorder",
                "entity_id": str(mat.get("material_id", "")),
                "entity_name": str(mat.get("material_name", "")),
                "recommended_action": action,
                "reason": (
                    f"{risk_level} stock: {cover_str} days cover "
                    f"(available={available:,.0f}, demand={daily_demand:,.1f}/day, "
                    f"pending inbound={pending_in:,.0f})"
                ),
            })

    # 2. Supplier risk recommendations for High Risk suppliers
    if not supplier_risk_df.empty and "risk_category" in supplier_risk_df.columns:
        high_risk_sups = supplier_risk_df[
            supplier_risk_df["risk_category"] == "High Risk"
        ]
        for _, sup in high_risk_sups.iterrows():
            rows.append({
                "priority": "High",
                "category": "Supplier Mitigation",
                "entity_id": str(sup.get("supplier_id", "")),
                "entity_name": str(sup.get("supplier_name", "")),
                "recommended_action": (
                    "Schedule supplier review and qualify a backup supplier"
                ),
                "reason": str(sup.get("risk_reasons", "High Risk thresholds triggered")),
            })

    # 3. Overdue PO follow-up recommendations
    if not reconciled_pos_df.empty and "is_overdue" in reconciled_pos_df.columns:
        overdue_mask = reconciled_pos_df["is_overdue"].fillna(False).astype(bool)
        overdue_pos = reconciled_pos_df[overdue_mask]
        for _, po in overdue_pos.iterrows():
            pending_qty = float(po.get("pending_qty", 0) or 0)
            rows.append({
                "priority": "Medium",
                "category": "Overdue PO Follow-up",
                "entity_id": str(po.get("po_id", "")),
                "entity_name": str(po.get("supplier_name", "")),
                "recommended_action": (
                    f"Follow up with {po.get('supplier_id', '')} to expedite "
                    f"{pending_qty:,.0f} pending units"
                ),
                "reason": (
                    f"Expected on {po.get('expected_date', 'N/A')}, "
                    f"status={po.get('status', 'Overdue')}"
                ),
            })

    if not rows:
        return pd.DataFrame(columns=[
            "priority", "category", "entity_id",
            "entity_name", "recommended_action", "reason",
        ])

    rec_df = pd.DataFrame(rows)
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    rec_df = rec_df.sort_values(
        by="priority",
        key=lambda col: col.map(lambda x: priority_order.get(x, 99)),
    ).reset_index(drop=True)
    return rec_df
