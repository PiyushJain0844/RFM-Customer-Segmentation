# Customer Segmentation using RFM (Retail & E-Commerce Analytics)

**Program:** B.Tech 2nd Year Minor / Domain Analytics Project  
**Domain:** Retail & E-Commerce  
**Stack:** Python (`pandas`, `numpy`, `matplotlib`, `seaborn`, `openpyxl`, `pytest`), SQLite 3, Oracle SQL (19c/21c compatible), Power BI Desktop  
**Demo Video:** `[Demo Video Link Placeholder — Add YouTube / Loom / Drive Walkthrough URL Here]`

---

## 1. Problem Statement

Online retail businesses accumulate thousands of raw transactional records containing duplicates, missing customer identifiers, cancelled orders, and pricing anomalies that obscure true purchasing behavior. Without a structured customer valuation framework, marketing and retention teams treat high-value repeat buyers, occasional shoppers, and churn-risk customers identically, leading to wasted promotional spend and missed retention opportunities. This project implements a reproducible Recency, Frequency, and Monetary (RFM) segmentation pipeline using Python, SQLite, Oracle SQL, and Power BI to transform raw e-commerce transaction logs into actionable customer segments verified through quantitative auditing.

---

## 2. Key Verified Results

Metrics sourced directly from [reports/kpis.json](reports/kpis.json), [reports/sql_q5.csv](reports/sql_q5.csv), and [data/clean/data_quality_log.csv](data/clean/data_quality_log.csv):

| KPI / Metric | Verified Value |
| :--- | ---: |
| **Analysis Snapshot Date** | `2026-11-01` |
| **Total Valid Customers** | **1,200** |
| **Total Valid Orders** | **4,969** |
| **Clean Order Line Items** | **13,735** *(from 15,075 raw rows; 1,340 defective rows removed)* |
| **Total Net Revenue** | **$1,344,526.56** |
| **Average Order Value (AOV)** | **$270.58** |
| **Average Recency** | **100.99 days** |
| **Average Order Frequency** | **4.14 orders / customer** |
| **Repeat Customer Rate** | **82.0%** *(984 repeat buyers vs. 216 single-order customers)* |
| **Champions Revenue Share** | **68.21%** *(257 Champions = 21.42% of customers generating $917,040.45)* |
| **Python ↔ SQLite Parity** | **0 mismatches** across all 1,200 customers (`7/7` automated tests PASS) |

---

## 3. Repository Structure

```text
RFM - Customer Segmentation/
├── data/
│   ├── raw/
│   │   ├── customers.csv
│   │   ├── products.csv
│   │   └── transactions.csv
│   └── clean/
│       ├── data_quality_log.csv
│       ├── dim_customer.csv
│       ├── dim_date.csv
│       ├── dim_product.csv
│       ├── fact_sales.csv
│       └── rfm_customers.csv
├── docs/
│   ├── 01_Synopsis.md
│   ├── 02_SRS.md
│   ├── 03_Report.md
│   ├── Data_Dictionary.md
│   ├── Data_Dictionary.xlsx
│   ├── er_diagram.md
│   ├── PowerBI_Guide.md
│   └── Viva_Prep.md
├── notebooks/
│   └── Analysis.ipynb
├── powerbi/
│   └── README.md
├── reports/
│   ├── chart1_monthly_trend.png
│   ├── chart2_rfm_segments.png
│   ├── chart3_by_region.png
│   ├── chart4_one_time_vs_repeat.png
│   ├── kpis.json
│   ├── rfm_20_sample_check.csv
│   ├── rfm_project.db
│   ├── sql_q1.csv .. sql_q7.csv
│   └── test_results.csv
├── sql/
│   ├── queries.sql
│   └── schema.sql
├── src/
│   ├── 01_generate_data.py
│   ├── 02_clean_data.py
│   ├── 03_load_sql.py
│   └── 04_analysis_charts.py
├── tests/
│   └── test_pipeline.py
└── README.md
```

---

## 4. Quickstart

Run from the repository root using Python 3.10+ (`pandas`, `numpy`, `matplotlib`, `seaborn`, `openpyxl`, `streamlit`, `plotly`, `pytest` installed):

```bash
# 1. Run the full end-to-end ETL, SQLite load, and RFM scoring pipeline
python run_all.py

# 2. Launch the interactive Streamlit analytics dashboard
streamlit run app.py

# --- Or run individual pipeline steps manually ---
# Step 1: Generate deterministic raw retail datasets (seed=42)
python src/01_generate_data.py

# Step 2: Clean raw CSVs, log data-quality drops, and export star-schema tables
python src/02_clean_data.py

# Step 3: Build SQLite database from sql/schema.sql and execute Q1-Q7 queries
python src/03_load_sql.py

# Step 4: Compute Python RFM scores, verify SQL parity, export KPIs/20-sample & 4 charts
python src/04_analysis_charts.py

# Step 5: Execute the automated validation & reconciliation test suite
python tests/test_pipeline.py



*(Optionally run `pytest -v tests/test_pipeline.py` and open [notebooks/Analysis.ipynb](notebooks/Analysis.ipynb) or follow [docs/PowerBI_Guide.md](docs/PowerBI_Guide.md) to build the Power BI `.pbix` workbook.)*

---

## 5. Dataset & Analytical Assumptions

1. **Synthetic Data (`seed=42`):** [src/01_generate_data.py](src/01_generate_data.py) generates 1,200 customers, 150 SKUs, and 15,075 raw order line items spanning `2025-11-01` through `2026-10-31`, intentionally injecting exact duplicates (`310`), missing `CustomerID`s (`460` after deduplication), `'C'`-prefixed cancellations (`450`), and zero/negative `UnitPrice` rows (`120`).
2. **Refunds & Cancellations Handling:** Before removing cancelled invoices (`InvoiceNo` starting with `'C'` or `Quantity <= 0`), the pipeline audits and logs their totals (**450** distinct cancelled invoices, **-1,178** units, **-$27,188.21** refund value) and excludes them from gross purchase RFM scoring so returns do not produce negative Monetary totals or distort valid order counts.
3. **Single-Order Customers:** Exactly **216** customers (`18.0%`) placed only **1** valid order (`Frequency = 1`), creating a large tie cluster at the bottom of the Frequency distribution.
4. **Deterministic Tie-Breaking (`NTILE(5)`):** Both Python (`src/04_analysis_charts.py`) and SQL (`sql/queries.sql`) break exact ties in Recency, Frequency, and Monetary using `, CustomerID ASC` inside `NTILE(5)` partitioning, guaranteeing **0 mismatches** between Python, SQLite, and Oracle SQL.
5. **Snapshot Date:** Defined deterministically as `MAX(InvoiceDay) + 1 calendar day` (`2026-11-01`).

---

## 6. Key Documentation & Artifacts

- **Synopsis & Requirements:** [docs/01_Synopsis.md](docs/01_Synopsis.md) | [docs/02_SRS.md](docs/02_SRS.md)
- **Schema & Metadata:** [docs/Data_Dictionary.md](docs/Data_Dictionary.md) | [docs/Data_Dictionary.xlsx](docs/Data_Dictionary.xlsx) | [docs/er_diagram.md](docs/er_diagram.md)
- **Final Report & Viva Prep:** [docs/03_Report.md](docs/03_Report.md) | [docs/Viva_Prep.md](docs/Viva_Prep.md)
- **Power BI Guide:** [docs/PowerBI_Guide.md](docs/PowerBI_Guide.md)

---

## 7. AI Usage Disclosure

Generative AI coding assistance was used as a productivity co-pilot during project scaffolding, documentation structuring, boilerplate code generation, and test-case design. All synthetic data schemas, SQL/Python RFM algorithms, tie-breaking rules, chart outputs, and final numerical figures were independently executed, reconciled cross-engine (Python vs. SQLite), and verified via automated assertions in [tests/test_pipeline.py](tests/test_pipeline.py) and manual sampling in [reports/rfm_20_sample_check.csv](reports/rfm_20_sample_check.csv).
