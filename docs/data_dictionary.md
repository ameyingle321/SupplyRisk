# Data Dictionary

## Supplier Risk, Procurement & Inventory Optimization System

**Last updated:** Phase 2  
**Data type:** Synthetic (generated for academic demonstration)  
**Date format:** ISO 8601 — `YYYY-MM-DD` throughout all files  
**ID format:** All identifier columns are stored as **strings** (text), never numbers

---

## 1. `suppliers.csv` — Supplier Master

Each row represents one supplier company.

| Column | Type | Required | Key | Description |
|---|---|---|---|---|
| `supplier_id` | string | YES | Primary Key | Unique identifier for the supplier (e.g., `SUP001`) |
| `supplier_name` | string | YES | — | Full name of the supplier company |
| `location` | string | YES | — | City or region where the supplier is based |
| `category` | string | NO | — | Type of goods the supplier provides (e.g., Electronics, Metals) |
| `contact_email` | string | NO | — | Contact email (optional, not used in analytics) |

**Row count target:** 10 suppliers  
**Notes:** `supplier_id` is the join key used in `purchase_orders.csv`. It must be a string even if it looks like a number.

---

## 2. `purchase_orders.csv` — Purchase Orders (POs)

Each row represents one purchase order placed with a supplier for a specific material.

| Column | Type | Required | Key | Description |
|---|---|---|---|---|
| `po_id` | string | YES | Primary Key | Unique identifier for this purchase order (e.g., `PO001`) |
| `supplier_id` | string | YES | Foreign Key → suppliers | Which supplier this PO was placed with |
| `material_id` | string | YES | Foreign Key → inventory/demand | Which material was ordered |
| `ordered_qty` | integer (≥0) | YES | — | Quantity of material ordered |
| `order_date` | date (YYYY-MM-DD) | YES | — | Date the PO was raised |
| `expected_date` | date (YYYY-MM-DD) | YES | — | Date by which delivery was expected |
| `unit_cost` | float (≥0) | NO | — | Cost per unit (used only for spend metrics if shown) |

**Row count target:** 100+ purchase orders  
**Notes:**
- `ordered_qty` must be > 0 (zero-quantity POs are invalid)
- `expected_date` must be on or after `order_date`
- A single supplier can have many POs; a single material can appear in many POs

---

## 3. `receipts.csv` — Goods Receipts

Each row represents a delivery received against a purchase order.

| Column | Type | Required | Key | Description |
|---|---|---|---|---|
| `receipt_id` | string | YES | Primary Key | Unique identifier for this receipt (e.g., `REC001`) |
| `po_id` | string | YES | Foreign Key → purchase_orders | Which PO this delivery is against |
| `received_qty` | integer (≥0) | YES | — | Quantity of material actually received in this delivery |
| `receipt_date` | date (YYYY-MM-DD) | YES | — | Date the goods were received |

**Row count target:** 130+ receipts (some POs have multiple partial deliveries)  
**Notes:**
- Multiple receipt rows can exist for the same `po_id` (partial deliveries)
- `received_qty` = 0 is allowed (delivery attempted but nothing received — flagged)
- Receipts with unknown `po_id` are quarantined

---

## 4. `inspections.csv` — Quality Inspections

Each row represents a quality check on a received delivery.

| Column | Type | Required | Key | Description |
|---|---|---|---|---|
| `inspection_id` | string | YES | Primary Key | Unique identifier for this inspection (e.g., `INS001`) |
| `receipt_id` | string | YES | Foreign Key → receipts | Which receipt was inspected |
| `rejected_qty` | integer (≥0) | YES | — | Quantity rejected due to quality failure |
| `inspection_date` | date (YYYY-MM-DD) | YES | — | Date the inspection was performed |
| `inspection_status` | string | NO | — | Pass / Fail / Partial (optional label) |

**Row count target:** 100+ inspections  
**Additive inspection assumption:**
> Each inspection row is a **separate inspection event** for a **different batch** of units. Multiple inspection rows for the same `receipt_id` are therefore **additive** (their `rejected_qty` values are summed). The synthetic data ensures rejected totals never exceed received totals at the PO level.

---

## 5. `inventory.csv` — Current Inventory Levels

Each row represents the current stock balance for one material.

| Column | Type | Required | Key | Description |
|---|---|---|---|---|
| `material_id` | string | YES | Primary Key | Unique identifier for this material (e.g., `MAT001`) |
| `material_name` | string | YES | — | Human-readable name of the material |
| `available_qty` | integer (≥0) | YES | — | Current usable stock quantity (units) |
| `as_of_date` | date (YYYY-MM-DD) | YES | — | Date this inventory count was recorded |

**Row count target:** 20 materials  
**Notes:**
- `available_qty` represents what is physically on hand and usable
- Rejected material from inspections is **not** counted here (the inventory source is assumed to already reflect only accepted/usable stock)
- If `as_of_date` differs from the demand `as_of_date`, a data-quality warning is raised

---

## 6. `production_demand.csv` — Daily Production Demand

Each row represents the daily consumption rate of one material for production.

| Column | Type | Required | Key | Description |
|---|---|---|---|---|
| `material_id` | string | YES | Primary Key | Same material identifier as inventory |
| `daily_demand` | float (≥0) | YES | — | Units of this material consumed per day in production |
| `as_of_date` | date (YYYY-MM-DD) | YES | — | Date this demand estimate applies to |

**Row count target:** 20 materials (one row per material)  
**Notes:**
- `daily_demand = 0` means the material is not currently in active production — stock cover is shown as "Not available" (not infinity)
- `daily_demand` must not be negative

---

## Cross-File Relationships

```
suppliers.csv
    └──(supplier_id)──> purchase_orders.csv
                            └──(po_id)──> receipts.csv
                                              └──(receipt_id)──> inspections.csv

inventory.csv ←──(material_id)──> purchase_orders.csv
production_demand.csv ←──(material_id)──> inventory.csv
```

---

## Identifier Normalization Rule

Before matching IDs across files, all identifiers are:
1. Stripped of leading/trailing whitespace
2. Converted to UPPERCASE

The original (raw) identifier is preserved in audit columns. This handles common data-quality issues like `" sup001"` or `"sup001"` matching `"SUP001"`.

Fuzzy matching (e.g., treating `"SupplierA"` and `"Supplier A"` as the same) is **not performed**. Only exact matches after normalization are accepted.
