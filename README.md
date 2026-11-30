# Supplier Risk, Procurement & Inventory Optimization System

A data-engineering, SQLite analytics, and interactive Streamlit dashboard application that reconciles purchase orders, receipts, quality inspections, inventory, and production demand to surface supplier risk, shortage alerts, and procurement recommendations.

> **Note:** This project uses **deterministic synthetic data** (`RANDOM_SEED = 42`, `REPORTING_DATE = 2025-06-30`) for academic demonstration. It does not contain real company data.

---

## 1. Technology Stack & Dependencies

All Python dependencies are declared in [`requirements.txt`](requirements.txt):

| Component | Package / Version | Purpose |
|---|---|---|
| Language | Python 3.12 | Core runtime |
| Data Processing | `pandas>=2.0`, `numpy>=1.24` | Ingestion, cleaning, reconciliation, analytics |
| Database | `sqlalchemy>=2.0` + SQLite | Relational storage with foreign keys & transactions |
| Dashboard | `streamlit>=1.30` | Multi-page web interface |
| Visualizations | `plotly>=5.18` | Interactive charts with threshold reference lines |
| Excel Support | `openpyxl>=3.1` | Spreadsheet compatibility |
| Testing | `pytest>=7.4` | Unit, integration, and `AppTest` UI tests |

---

## 2. Clean Environment Setup & Execution

### Windows PowerShell

```powershell
# 1. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Navigate to the project folder and install dependencies
cd Supplier_Risk_Optimization
pip install -r requirements.txt

# 3. Generate reproducible synthetic source CSVs (data/raw/)
python -m src.generate_data

# 4. Run the complete backend pipeline (Cleaning -> Reconciliation -> SQLite -> Analytics)
python -m src.run_pipeline

# 5. Run the complete automated test suite
python -m pytest -v

# 6. Launch the interactive dashboard (http://localhost:8501)
streamlit run dashboard/app.py
```

### Configuration (`src/config.py`)

All paths, dataset schemas, reporting date, and risk thresholds are centralized in [`src/config.py`](src/config.py):

| Parameter | Value | Meaning |
|---|---|---|
| `RANDOM_SEED` | `42` | Reproducible synthetic data seed |
| `REPORTING_DATE` | `"2025-06-30"` | Fixed as-of date for overdue & stock-cover checks |
| `STOCK_COVER_CRITICAL_THRESHOLD` | `3` | `< 3` days cover → Critical inventory risk |
| `STOCK_COVER_WARNING_THRESHOLD` | `7` | `3` to `< 7` days cover → Warning inventory risk |
| `SUPPLIER_OTD_CRITICAL` | `60` | OTD% `< 60%` → High Risk factor |
| `SUPPLIER_OTD_WARNING` | `80` | OTD% `< 80%` → Medium Risk factor |
| `SUPPLIER_REJECTION_CRITICAL` | `15` | Rejection% `> 15%` → High Risk factor |
| `SUPPLIER_REJECTION_WARNING` | `5` | Rejection% `> 5%` → Medium Risk factor |
| `SUPPLIER_REPEATED_DELAY_THRESHOLD` | `2` | `>= 2` overdue POs → High Risk factor |

---

## 3. Project Architecture & Data Flow

```
  [1] Raw CSVs (data/raw/)
         │   suppliers, purchase_orders, receipts, inspections, inventory, production_demand
         ▼
  [2] Ingestion & Cleaning (src/data_ingestion.py, src/data_cleaning.py)
         ├── Valid rows ──────────────────► data/processed/*.csv (473 rows)
         └── Duplicates / Invalid / Bad IDs ► data/quarantine/*_quarantine.csv (12 rows)
         │
         ▼
  [3] Reconciliation Engine (src/reconciliation.py)
         │   Aggregates inspections -> receipts -> purchase orders; reconciles materials
         └── reconciled_purchase_orders.csv (120), reconciled_materials.csv (20), reconciliation_issues.csv (0)
         │
         ▼
  [4] SQLite Database Layer (src/database.py)
         │   Transactional load into database/supplier_risk.db (8 relational tables, PRAGMA foreign_keys=ON)
         ▼
  [5] Analytics & Transparent Risk Engine (src/analytics.py, src/risk_detection.py, src/exports.py)
         │   supplier_performance.csv, supplier_risk_assessment.csv, inventory_risk.csv,
         │   procurement_summary.csv, alerts.csv, analytics_summary.json
         ▼
  [6] Streamlit Dashboard (dashboard/app.py)
         ├── Overview · Supplier Scorecard · Inventory & Shortage Risk
         └── Procurement & Reconciliation · Alerts & Evidence · Data Quality & Sources
```

---

## 4. Database Schema & Table Relationships

Database file: `database/supplier_risk.db` (managed by SQLAlchemy in [`src/database.py`](src/database.py) with `PRAGMA foreign_keys=ON`).

| Table | Primary Key | Foreign Keys | Loaded Rows | Description |
|---|---|---|---|---|
| `suppliers` | `supplier_id` | — | 10 | Master supplier directory |
| `materials` | `material_id` | — | 20 | Consolidated material master & demand summary |
| `purchase_orders` | `po_id` | `supplier_id → suppliers.supplier_id`, `material_id → materials.material_id` | 120 | Reconciled POs with received/accepted/pending/status |
| `receipts` | `receipt_id` | `po_id → purchase_orders.po_id` | 138 | Cleaned delivery receipts |
| `inspections` | `inspection_id` | `receipt_id → receipts.receipt_id` | 165 | Quality inspection records & rejected quantities |
| `inventory` | `material_id` | `material_id → materials.material_id` | 20 | Current warehouse stock per material |
| `production_demand` | `material_id` | `material_id → materials.material_id` | 20 | Daily production consumption rate |
| `reconciliation_issues` | `id` (auto) | — | 0 | Unmatched IDs or rejection anomalies |

---

## 5. Risk & Analytics Methodologies

### Quantity Reconciliation (`src/reconciliation.py`)
- **Accepted Quantity:** `max(0, received_qty_total - rejected_qty_total)`
- **Pending Quantity:** `max(0, ordered_qty - received_qty_total)`
- **Over-Received Quantity:** `max(0, received_qty_total - ordered_qty)`
- **Cumulative Completion Date:** Latest `receipt_date` once `received_qty_total >= ordered_qty`.

### Supplier Performance & Risk (`src/analytics.py`, `src/risk_detection.py`)
- **On-Time Delivery (OTD %):** `(On-time completed POs / Total completed POs) × 100` (returns `None` if 0 completed POs)
- **Average Lead Time (days):** `mean(completion_date - order_date)` over completed POs
- **Rejection Rate (%):** `(Total rejected qty / Total received qty) × 100` (returns `None` if 0 received)
- **Transparent Risk Classification:**
  - **Insufficient Data:** `0` completed POs, `0` received qty, and `0` overdue POs
  - **High Risk:** `OTD% < 60%` OR `Rejection% > 15%` OR `delayed_po_count >= 2`
  - **Medium Risk:** `OTD% < 80%` OR `Rejection% > 5%` (and no High Risk triggers)
  - **Low Risk:** All available metrics within healthy thresholds

### Inventory Shortage Risk (`src/analytics.py`)
- **Stock Cover Days:** `available_qty / daily_demand` (when `daily_demand > 0`)
- **Risk Levels:**
  - **Critical:** `stock_cover_days < 3`
  - **Warning:** `3 <= stock_cover_days < 7`
  - **Healthy:** `stock_cover_days >= 7`
  - **Unavailable:** `daily_demand <= 0` or missing demand

### Procurement Recommendations (`dashboard/components/recommendations.py`)
- **Inventory Reorder:** Targets 14-day stock cover: `suggested_order = max(0, round(daily_demand * 14 - available_qty - pending_inbound_qty))`
- **Supplier Mitigation:** Flags `High Risk` suppliers with exact `risk_reasons`
- **Overdue PO Follow-up:** Lists overdue POs with pending quantities

---

## 6. Project Structure

```
Supplier_Risk_Optimization/
├── data/
│   ├── raw/                  # Immutable generated source CSVs
│   ├── processed/            # Cleaned, reconciled, and analytics outputs
│   └── quarantine/           # Rejected records with quarantine_reason
├── database/
│   └── supplier_risk.db      # SQLite database (8 tables)
├── docs/
│   ├── data_dictionary.md    # Canonical column definitions
│   └── business_rules.md     # Formal business formulas
├── exports/                  # Exported alert evidence CSVs
├── src/                      # Backend data engineering & analytics
│   ├── config.py
│   ├── generate_data.py
│   ├── data_ingestion.py
│   ├── data_cleaning.py
│   ├── reconciliation.py
│   ├── database.py
│   ├── analytics.py
│   ├── risk_detection.py
│   ├── exports.py
│   └── run_pipeline.py
├── dashboard/                # Streamlit frontend (Phases 7 & 8)
│   ├── app.py
│   ├── components/
│   │   ├── styles.py
│   │   ├── kpi_cards.py
│   │   ├── sidebar.py
│   │   ├── data_loader.py
│   │   ├── charts.py
│   │   ├── filters.py
│   │   └── recommendations.py
│   └── pages/
│       ├── overview.py
│       ├── supplier_scorecard.py
│       ├── inventory.py
│       ├── procurement.py
│       ├── alerts.py
│       └── data_quality.py
├── tests/                    # Automated pytest suite (113 tests)
├── STUDENT_GUIDE.md          # Beginner-friendly viva preparation guide
├── requirements.txt
└── README.md
```

---

## 7. Required Screenshots for Academic Project Report

Capture these screenshots manually from `http://localhost:8501` for your final report:
1. **Overview Page:** KPI cards, Supplier Risk Donut Chart, Inventory Risk Bar Chart, and Top Recommendations.
2. **Supplier Scorecard Page:** OTD% & Rejection% Plotly charts with threshold lines, Scorecard table, and Single-Supplier Drill-Down.
3. **Inventory & Shortage Risk Page:** Stock Cover Days chart, sorted Inventory Risk table, and Urgent Reorder Recommendations.
4. **Procurement & Reconciliation Page:** PO Status Donut Chart, Supplier Procurement Chart, and Reconciled POs / Recommendations tabs.
5. **Alerts & Evidence Page:** Filtered Alerts table and Alert Evidence Drill-Down showing underlying PO/inventory source records.
6. **Data Quality & Sources Page:** Quality report chart, Quarantine Inspector (`receipts_quarantine.csv`), and Live SQLite Table Explorer.
7. **Terminal Verification:** Output of `python -m src.run_pipeline` and `python -m pytest -v` (113 passed).

---

## 8. License

Academic project — not for commercial use.
