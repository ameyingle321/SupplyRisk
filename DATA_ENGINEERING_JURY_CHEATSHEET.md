# Data Engineering Cheat Sheet — Tomorrow's Jury Guide (Short & Simple)

Read this in **5 minutes** before your jury. Everything here is in **simple, everyday words**.

---

## 1. One-Line Project Summary (Say This First)

> *"Our project is an **end-to-end Python ETL & Analytics Data Pipeline** that takes 6 messy supply-chain CSV files, cleans and reconciles them, loads them into a relational **SQLite database**, computes transparent **supplier & inventory risks**, and serves live insights on a **Streamlit dashboard**."*

---

## 2. What is a Data Pipeline & ETL? (3 Simple Lines)

A **Data Pipeline** moves raw messy data step-by-step until it becomes clean, trustworthy information for decisions.  
Our project follows **ETL**:
- **E — Extract:** Read the 6 raw CSV files (`data/raw/`).
- **T — Transform:** Clean errors, quarantine bad rows, and reconcile POs, receipts, inspections, inventory, and demand.
- **L — Load:** Save clean relational tables into **SQLite** (`database/supplier_risk.db`) and generate analytics for the UI.

---

## 3. Our 5-Stage Pipeline (Exact Project Flow)

```
[1. Raw CSVs]  --->  [2. Clean & Quarantine]  --->  [3. Reconcile]  --->  [4. SQLite DB]  --->  [5. Risk & Dashboard]
 data/raw/           data/processed/                reconciled_*.csv      8 linked tables       KPIs, Charts, Alerts
 (485 rows)          + data/quarantine/ (12 bad)    (120 POs, 20 mats)    (493 total rows)      + Live Add Data
```

| Stage | Code File | Simple Explanation (What to Say) |
|---|---|---|
| **1. Extract (Ingestion)** | `src/data_ingestion.py` | Reads all 6 CSVs as text (`dtype=str`) so IDs never lose formatting, and checks that required columns exist (`SchemaValidationError` if missing). |
| **2. Clean & Quarantine** | `src/data_cleaning.py` | Removes duplicates, fixes spaces/uppercase in IDs, rejects negative numbers & bad dates, and catches unknown IDs. **485 raw → 473 clean + 12 quarantined.** Raw files are never edited. |
| **3. Reconciliation** | `src/reconciliation.py` | Matches **POs ← Receipts ← Inspections** and **Inventory ↔ Demand**. Aggregates inspections & receipts *before* joining so multiple deliveries never multiply quantities. |
| **4. Database Load** | `src/database.py` | Loads 8 tables into SQLite using **SQLAlchemy** with Primary Keys, Foreign Keys (`PRAGMA foreign_keys=ON`), and transaction rollback. |
| **5. Analytics, Risk & UI** | `src/analytics.py`, `src/risk_detection.py`, `dashboard/` | Calculates OTD%, Rejection%, Stock Cover Days, 14 alerts, reorder recommendations, and lets users add live data (`src/data_entry.py`) through the same pipeline. |

---

## 4. Important Data Engineering Concepts the Jury Will Ask About

Know these **10 short concepts** — each one maps directly to our code:

1. **Medallion Architecture (Bronze → Silver → Gold):**
   - **Bronze (Raw):** `data/raw/*.csv` — untouched source data (`485` rows).
   - **Silver (Clean & Conformed):** `data/processed/*.csv` (`473` clean rows) + `reconciled_*.csv` + `data/quarantine/` (`12` rejected rows).
   - **Gold (Business-Ready):** `supplier_performance.csv`, `supplier_risk_assessment.csv`, `inventory_risk.csv`, `alerts.csv`, `analytics_summary.json` → shown on dashboard.

2. **Schema Validation (Fail Fast):**
   - Defined once in `src/config.py` (`DATASET_SCHEMAS`). If a CSV is missing a required column, ingestion stops immediately with a clear error instead of producing wrong analytics.

3. **Quarantine / Dead-Letter Pattern:**
   - Bad records (duplicates, negative qty, invalid dates, orphan IDs) are **never silently deleted**. They go to `data/quarantine/*_quarantine.csv` with a `quarantine_reason` column so engineers can audit and fix them.

4. **Idempotency (Safe Re-Runs):**
   - Running `python -m src.run_pipeline` 1 time or 10 times produces the **exact same counts** with zero duplicate database rows (tables are cleared in reverse FK order and reloaded inside one transaction).

5. **Data Lineage & Traceability:**
   - Every cleaned record keeps its original `*_raw` ID (e.g., `supplier_id_raw`), and every alert stores `source_record_ids`. Clicking any alert on **Alerts & Evidence** (`get_alert_evidence()`) proves the exact POs or materials behind it.

6. **Preventing the Many-to-Many Join Bug (Data Grain):**
   - 1 PO has many Receipts; 1 Receipt has many Inspections. Joining them all directly multiplies quantities!
   - **Our fix:** Aggregate `inspections` per `receipt_id` first, then aggregate `receipts` per `po_id`, then join onto `purchase_orders`.

7. **ACID Transactions & Rollback (`src/database.py`):**
   - All 8 tables load inside `with Session(engine) as session:`. If any table fails mid-import, `session.rollback()` restores the previous database state so data is never half-imported.

8. **Referential Integrity (`PRAGMA foreign_keys=ON`):**
   - SQLite disables foreign-key enforcement by default. We explicitly enable `PRAGMA foreign_keys=ON` on every connection so invalid `supplier_id` / `material_id` / `po_id` links are blocked.

9. **Separation of Concerns:**
   - **Pipeline (`src/`)** handles cleaning, SQL, and math.
   - **Frontend (`dashboard/`)** never recalculates formulas — it reads pre-computed Gold outputs cached via `@st.cache_data(ttl=300)` for speed.

10. **Live Data Ingestion Loop (`src/data_entry.py`):**
    - When a user adds a Supplier, Material/Inventory, or PO in the UI, it validates inputs, updates `data/raw/`, and **re-runs the full ETL pipeline** so Gold KPIs and SQLite update immediately.

---

## 5. Key Numbers & Formulas (Memorize These!)

- **Data counts:** `485` raw → `473` clean (`12` quarantined) · `10` suppliers · `20` materials · `120` POs (`104` completed, `16` overdue) · `14` alerts (`6` Critical, `8` Warning) · **`127` passing pytest tests**.
- **Supplier Risk:** High Risk if `OTD% < 60%` OR `Rejection% > 15%` OR `Overdue POs >= 2`.
- **Stock Cover Days:** `Available Qty / Daily Demand` → `< 3d` **Critical**, `3–7d` **Warning**, `>= 7d` **Healthy**, `0 demand` **Unavailable**.
- **Reorder Target:** `max(0, round(Daily Demand × 14 − Available Qty − Pending Inbound))` *(14-day cover)*.

---

## 6. Tough Jury Questions — 2-Sentence Answers

**Q: Why SQLite instead of PostgreSQL / MySQL?**  
> "SQLite is serverless, stores the whole database in one portable `.db` file, and works identically via SQLAlchemy. Because we used SQLAlchemy ORM, switching to PostgreSQL later only requires changing the connection URL."

**Q: What if the dataset grows from 500 rows to 5 million rows?**  
> "Today Pandas runs in memory, which is great up to ~1M rows. At 5M+ rows, we would switch CSV storage to Parquet, move to PostgreSQL/DuckDB or PySpark for distributed transforms, and schedule the ETL with Airflow instead of running it manually."

**Q: Why rule-based risk instead of Machine Learning?**  
> "In procurement, managers need exact explainable reasons before dropping a supplier. Rules give 100% transparent auditability with exact PO/inspection IDs, whereas ML needs thousands of historical rows and acts like a black box."

**Q: Why do you keep `data/raw/` unchanged and use `dtype=str`?**  
> "Keeping `data/raw/` immutable protects source truth so we can always re-run cleaning if rules change. Reading as `dtype=str` stops Pandas from stripping leading zeros from IDs like `001`."
