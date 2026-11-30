# Business Rules and Formulas

## Supplier Risk, Procurement & Inventory Optimization System

**Last updated:** Phase 2  
**Fixed reporting / as-of date:** `2025-06-30` (used for all deterministic calculations)

> All formulas below are implemented exactly as written in `src/analytics.py` and `src/risk_detection.py`. Thresholds are stored in `src/config.py`.

---

## 1. Quantity Reconciliation (per Purchase Order)

For each PO, we calculate five key quantities by linking receipts and inspections:

| Quantity | Formula | Meaning |
|---|---|---|
| `ordered_qty` | From PO record | What was ordered |
| `received_qty_total` | `SUM(receipts.received_qty)` for this PO | Total actually delivered |
| `rejected_qty_total` | `SUM(inspections.rejected_qty)` for receipts of this PO | Total failed quality check |
| `accepted_qty` | `MAX(received_qty_total − rejected_qty_total, 0)` | Usable quantity received |
| `pending_qty` | `MAX(ordered_qty − received_qty_total, 0)` | Still awaiting delivery |
| `over_received_qty` | `MAX(received_qty_total − ordered_qty, 0)` | Received more than ordered |

**Why MAX(..., 0)?**
Prevents negative values from appearing in edge cases (e.g., data error where rejected > received).

**Flag conditions:**
- `rejected_qty_total > received_qty_total` → flagged as a data anomaly
- Receipts with no matching PO → quarantined
- Inspections with no matching receipt → quarantined

---

## 2. PO Completion and Status

A PO's **completion date** is the date when **cumulative received quantity first meets or exceeds the ordered quantity**.

```
If sum of receipt quantities (sorted by date) >= ordered_qty:
    completion_date = receipt_date of the receipt that pushed total >= ordered_qty
```

**PO Status rules:**

| Status | Condition |
|---|---|
| `Complete` | `received_qty_total >= ordered_qty` |
| `Partial` | `0 < received_qty_total < ordered_qty` and not overdue |
| `Overdue` | `received_qty_total < ordered_qty` AND `expected_date < reporting_date` |
| `Discrepancy` | `Complete` but `rejected_qty_total > 0` (some accepted, some rejected) |
| `Open` | `received_qty_total == 0` and `expected_date >= reporting_date` |

> **Important:** A PO is never marked Overdue if it is already Complete.

---

## 3. On-Time Delivery Percentage (OTD%)

**What it measures:** How often a supplier delivers completely on or before the promised date.

**Formula:**
```
OTD% = (Number of on-time completed POs / Total completed POs) × 100
```

**Step by step:**
1. Find all **completed** POs (received_qty_total >= ordered_qty) for a supplier
2. For each completed PO, find the **completion date** (using cumulative receipts)
3. A PO is **on-time** if: `completion_date <= expected_date`
4. OTD% = (count of on-time POs ÷ count of all completed POs) × 100

**Edge case:** If a supplier has zero completed POs → show "Not available" (not 0%)

**Why only completed POs?**
An incomplete PO hasn't been delivered yet — we can't call it late just because we haven't received everything. Only completed deliveries tell us whether the supplier kept their promise.

---

## 4. Average Lead Time (days)

**What it measures:** Average number of days from order placement to full delivery.

**Formula:**
```
Average Lead Time = MEAN(completion_date − order_date) for all completed POs
```

Calculated only over completed POs. Result shown in days (integer or one decimal).

---

## 5. Rejection Rate (%)

**What it measures:** Percentage of received goods that failed quality inspection.

**Formula:**
```
Rejection Rate % = (total_rejected_qty / total_received_qty) × 100
```

**Rules:**
- Only calculated when `total_received_qty > 0`
- If `total_received_qty == 0` → show "Not available"
- Shown per supplier (sum all their POs' rejected and received quantities)

---

## 6. Stock Cover Days

**What it measures:** How many days of production the current inventory can support.

**Formula:**
```
Stock Cover Days = available_qty / daily_demand
```

**Rules:**
- Only calculated when `daily_demand > 0`
- If `daily_demand == 0` or missing → show "Not available" (never show infinity or 0)
- If `daily_demand < 0` → flagged as data error, show "Not available"
- Uses `inventory.available_qty` as-is (does not add pending receipts to avoid double-counting)

---

## 7. Inventory Risk Levels (Thresholds)

Based on stock cover days:

| Risk Level | Condition | Color |
|---|---|---|
| Critical | `stock_cover_days < 3` | 🔴 Red |
| Warning | `3 <= stock_cover_days < 7` | 🟡 Amber |
| Healthy | `stock_cover_days >= 7` | 🟢 Green |
| Not Available | demand is zero/missing | ⚪ Grey |

**Boundary handling:**
- Exactly 3 days → **Warning** (not Critical), because `3 <= 3 < 7`
- Exactly 7 days → **Healthy**, because `7 >= 7`

Thresholds are stored in `src/config.py` as `STOCK_COVER_CRITICAL_THRESHOLD = 3` and `STOCK_COVER_WARNING_THRESHOLD = 7`.

---

## 8. Supplier Risk Category (Transparent Rule-Based)

Each supplier is assigned a risk category based on three factors:

| Factor | High Risk | Medium Risk | Low Risk |
|---|---|---|---|
| OTD% | < 60% | 60% to < 80% | >= 80% |
| Rejection Rate | > 15% | 5% to 15% | <= 5% |
| Repeated Delays | >= 2 overdue POs | — | 0–1 overdue POs |

**Category assignment rule:**
- **High Risk** → Any one of the three factors is at high-risk level
- **Medium Risk** → Any factor is at medium-risk level (and none are high)
- **Low Risk** → All factors are at low-risk level

> This is a transparent, rule-based classification. There is **no AI or machine-learning "black box"**. Every category can be explained by pointing to the exact numbers.

Thresholds stored in `src/config.py`.

---

## 9. Repeated Delay Detection

A supplier is flagged for **repeated delays** if they have **2 or more** POs that are:
- Not yet complete (received_qty_total < ordered_qty), AND
- Past their expected delivery date (expected_date < reporting_date)

The comparison uses the **fixed reporting date** (`2025-06-30`) defined in `src/config.py`, not the machine's current date. This ensures the demo always shows the same results.

---

## 10. Alert Types

| Alert Type | Trigger Condition | Severity |
|---|---|---|
| Low Stock | stock_cover_days < 3 | Critical |
| Stock Warning | 3 <= stock_cover_days < 7 | Warning |
| Repeated Delay | Supplier has >= 2 overdue POs | Warning / Critical |
| PO Discrepancy | received_qty_total > ordered_qty (over-receipt) | Warning |
| High Rejection | Rejection rate > 15% | Critical |
| Unmatched Record | Receipt/inspection with no valid parent ID | Warning |

---

## 11. Date Rules

- All dates use `YYYY-MM-DD` format
- Invalid dates (e.g., `2024-13-45`) are quarantined with reason "invalid date"
- Date comparisons use the **fixed reporting date** `2025-06-30` for all "overdue" checks
- Do not compare `order_date` and `receipt_date` from different context without labelling

---

## 12. Data-Quality Actions

| Issue | Action |
|---|---|
| Exact duplicate row | Remove duplicates, log count |
| Missing required field | Quarantine row with reason |
| Invalid/negative quantity | Quarantine row with reason |
| ID with whitespace/case difference | Normalize (trim + uppercase), log original |
| Unmatched foreign key | Quarantine row with reason "unmatched ID" |
| Invalid date | Quarantine row with reason "invalid date" |
| Optional field missing | Accept row, fill with `None` or documented default |
