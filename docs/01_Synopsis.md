# Project Synopsis: Customer Segmentation using RFM

**Program:** B.Tech (2nd Year) Minor / Domain Project  
**Title:** Customer Segmentation using RFM  
**Domain:** Retail and E-Commerce Analytics  
**Prepared By:** Senior Data Analyst (Project Lead)  

---

## 1. Problem Statement

Online retail businesses accumulate thousands of raw transactional records containing duplicates, missing customer identifiers, cancelled orders, and pricing anomalies that obscure true purchasing behavior. Without a structured customer valuation framework, marketing and retention teams treat high-value repeat buyers, occasional shoppers, and churn-risk customers identically, leading to wasted promotional spend and missed retention opportunities. This project implements a reproducible Recency, Frequency, and Monetary (RFM) segmentation pipeline using Python, SQLite, Oracle SQL, and Power BI to transform raw e-commerce transaction logs into actionable customer segments verified through quantitative auditing.

---

## 2. Measurable Objectives

1. **Automated Data Cleansing & Quality Remediation:** Build an end-to-end Python ETL pipeline that ingests ~15,000 raw transaction rows across 1,200 customers and eliminates 100% of duplicate records, null `CustomerID` entries, cancelled/refund invoices (`InvoiceNo` starting with `'C'`), and non-positive unit prices (`UnitPrice <= 0`) while logging exact row-drop audit counts.
2. **Deterministic RFM Scoring & Multi-Segment Classification:** Compute Recency (days since last purchase relative to a fixed snapshot date), Frequency (distinct valid invoices), and Monetary (total net spend) for 100% of valid transacting customers and assign each customer to exactly 1 of at least 4 mutually exclusive RFM segments (target: 6–8 actionable retail segments such as Champions, Loyal Customers, Potential Loyalists, At Risk, Hibernating, and Single-Order Buyers).
3. **Cross-Platform Analytical Parity & Manual Audit Verification:** Achieve 100% numerical and segment-label agreement across Python (`pandas`), SQLite, and Oracle SQL RFM implementations, verified by manually hand-checking 20 stratified sample customers (covering edge cases like single-order buyers, refund-adjusted customers, and exact score ties) with zero discrepancies.
4. **Executive BI Visualization & Revenue Concentration Insights:** Deliver an interactive Power BI dashboard tracking segment headcount, revenue share, average order value (AOV), and Pareto revenue concentration (identifying the top ~20% customer cohorts contributing the majority of net revenue) with refresh latency under 5 seconds on the cleaned model.

---

## 3. Core Business Questions

1. **R/F/M Scoring Mechanics & Tie Handling:** How should Recency, Frequency, and Monetary quintile/quartile thresholds (1–5 scale) be calibrated so that skewed retail distributions—especially exact score ties in Frequency (e.g., 1-order buyers) and Monetary values—produce deterministic, unbiased scores?
2. **Customer Segment Distribution:** What proportion of the 1,200-customer base falls into each RFM segment (e.g., Champions, Loyal Customers, Potential Loyalists, Needs Attention, At Risk, Hibernating), and how do acquisition channels and country footprints differ across segments?
3. **Revenue Concentration (Pareto Analysis):** Which top RFM segments drive the majority of total net e-commerce revenue, and does the customer base exhibit a Pareto-like concentration (e.g., top 20% of customers generating 60–80% of revenue)?
4. **Single-Order Customer Behavior:** What share of valid customers place only a single order during the observation window, how much revenue do they represent, and what recency profile distinguishes convertible recent one-time buyers from churned one-time buyers?
5. **Cancelled Orders & Refund Impact:** How prevalent are cancelled/refund invoices (`InvoiceNo` starting with `'C'` and negative quantities) across customers and product categories, and how significantly would failing to isolate or net refunds distort Monetary and Frequency rankings?
6. **Data Quality Distortion Assessment:** What percentage of raw transactional volume is unusable due to missing `CustomerID`s, duplicate rows, and zero/negative `UnitPrice` anomalies, and how do these issues affect downstream KPIs?
7. **20-Customer Manual RFM Verification:** For 20 representative customers selected across segments and edge cases (ties, single orders, refunds, high spenders), do hand-calculated R, F, M raw metrics, scores, and final segment labels match the Python pipeline, SQLite queries, and Oracle SQL scripts with 100% accuracy?

---

## 4. Project Scope

### In-Scope
- Synthetic generation of realistic multi-table online retail datasets (`customers.csv`, `products.csv`, `transactions.csv`, ~15,000 transaction line items across 1,200 customers) with controlled, documented data-quality defects (`seed=42`).
- Data profiling, cleaning, deduplication, anomaly filtering, and lineage reporting in Python.
- RFM metric calculation, 1–5 scoring (handling exact ties deterministically), and business segment assignment in Python (`src/`), SQLite (`sql/`), and Oracle SQL (`sql/`).
- Automated unit/integration testing (`tests/`) and manual 20-customer audit reconciliation.
- Data Dictionary documentation in Markdown and Excel (`.md` and `.xlsx`), project synopsis, SRS, and analytical findings report.
- Power BI data model design, DAX measures, and dashboard report (`powerbi/`) visualizing segment distribution, revenue concentration, and customer retention priorities.

### Out-of-Scope
- Real-time streaming ingestion (e.g., Kafka) or live production ERP/POS database integration.
- Unsupervised ML clustering hyperparameter tuning in production deployment (e.g., deploying K-Means/DBSCAN REST APIs; though optional exploratory comparison may be noted, core deliverables focus on rule-based/quantile RFM).
- Automated outbound CRM campaign execution (email/SMS dispatch) or payment gateway integration.
- Handling Personally Identifiable Information (PII) compliance for real human subjects (all data is synthetic).

---

## 5. Tools & Technology Stack

| Layer | Tools & Technologies | Purpose |
| :--- | :--- | :--- |
| **Programming & ETL** | Python 3.x (`pandas`, `numpy`, `openpyxl`, `pytest`) | Synthetic data generation, data cleaning, RFM scoring, automated testing, Excel documentation |
| **Relational Databases & SQL** | SQLite 3 (embedded execution) & Oracle SQL (19c/21c compatible DDL/DML/Window functions) | Cross-engine SQL validation (`NTILE`, `DENSE_RANK`, CTEs, `CASE` segmentation) and query parity |
| **Business Intelligence** | Microsoft Power BI Desktop | Star-schema data modeling, DAX KPI measures, interactive RFM treemap, scatter, and Pareto visuals |
| **Documentation & Version Control** | Markdown, Microsoft Excel (`.xlsx`), Git | Synopsis, SRS, Data Dictionary, audit logs, and source control |

---

## 6. Deliverables

1. **Documentation (`docs/`):** `01_Synopsis.md`, `02_SRS.md`, `Data_Dictionary.md`, `Data_Dictionary.xlsx`, and 20-customer manual verification worksheet.
2. **Raw & Clean Datasets (`data/raw/`, `data/clean/`):** `customers.csv`, `products.csv`, `transactions.csv`, cleaned transaction ledger, and final `rfm_segments.csv`.
3. **Python Pipeline & Tests (`src/`, `tests/`):** Reproducible scripts for data generation (`01_generate_data.py`), cleaning, RFM calculation, audit sampling, and `pytest` verification suite.
4. **SQL Implementation (`sql/`):** Complete SQLite and Oracle SQL scripts for schema creation, cleaning views, RFM scoring, and segment aggregation.
5. **Exploratory Notebooks & Reports (`notebooks/`, `reports/`):** EDA notebook, data quality summary, and executive insights report.
6. **Power BI Dashboard (`powerbi/`):** `.pbix` / PBIP dashboard specification, DAX measure definitions, and exported visual snapshots.

---

## 7. Six-Week Execution Plan

| Week | Phase | Key Activities | Primary Deliverables |
| :--- | :--- | :--- | :--- |
| **Week 1** | Initiation & Requirements | Finalize problem statement, business questions, SRS, workspace setup, and schema design | `docs/01_Synopsis.md`, `docs/02_SRS.md`, workspace folders |
| **Week 2** | Synthetic Data & Profiling | Build seeded data generator (`seed=42`) with realistic retail anomalies; inspect schemas and document metadata | `src/01_generate_data.py`, `data/raw/*.csv`, `docs/Data_Dictionary.md/.xlsx` |
| **Week 3** | Data Cleaning & Validation | Implement Python cleaning rules (nulls, duplicates, `'C'` invoices, `UnitPrice <= 0`); log drop audit metrics | Cleaned datasets in `data/clean/`, cleaning audit report |
| **Week 4** | RFM Modeling (Python & SQL) | Implement R/F/M metrics, deterministic tie-aware scoring, and segmentation in Python, SQLite, and Oracle SQL | RFM Python module, `sql/sqlite_*.sql`, `sql/oracle_*.sql` |
| **Week 5** | Verification & Testing | Perform 20-customer manual spreadsheet verification vs. Python/SQLite/Oracle outputs; write `pytest` suite | `tests/`, 20-customer verification audit table |
| **Week 6** | BI Dashboard & Final Report | Build Power BI star schema, DAX measures, segment/revenue visuals, and compile final analytical report | `powerbi/` dashboard, `reports/` executive summary |

---

## 8. Expected Outcome

Upon completion, the project will deliver a fully audited, end-to-end Retail & E-Commerce RFM analytics solution demonstrating how disciplined data engineering and cross-platform SQL/Python validation eliminate silent reporting distortions. Business stakeholders will gain an immediately interpretable view of customer value tiers—quantifying the revenue concentration of top Champions, surfacing high-potential recent buyers for cross-sell, flagging At-Risk and single-order segments for targeted win-back campaigns, and providing a 100% verified blueprint ready for academic presentation and enterprise BI adoption.
