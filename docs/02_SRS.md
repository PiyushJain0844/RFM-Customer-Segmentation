# Software Requirements Specification (SRS)
## Customer Segmentation using RFM

**Version:** 1.0  
**Project Level:** B.Tech 2nd Year — Retail & E-Commerce Analytics  
**Status:** Baseline Approved  

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the functional, non-functional, data, and acceptance requirements for the **Customer Segmentation using RFM** analytics system. It serves as the authoritative technical contract guiding data generation, ETL cleansing, Python and SQL (SQLite & Oracle SQL) RFM computation, automated testing, manual audit verification, and Power BI dashboard reporting.

### 1.2 Scope
The system processes synthetic online retail datasets (`customers.csv`, `products.csv`, `transactions.csv` containing ~15,000 raw line items across 1,200 customers), remediates embedded data-quality defects, computes deterministic Recency, Frequency, and Monetary (RFM) scores on a 1–5 scale, maps every eligible customer to one of at least four business segments, cross-validates outputs across Python, SQLite, and Oracle SQL, and surfaces segment size and revenue insights in Power BI.

### 1.3 Definitions, Acronyms, and Abbreviations
| Term | Definition |
| :--- | :--- |
| **RFM** | Recency, Frequency, Monetary — a behavioral customer valuation model |
| **Recency (R)** | Number of calendar days elapsed between a customer's most recent valid purchase date and the fixed analysis snapshot date (`SnapshotDate`) |
| **Frequency (F)** | Count of distinct valid purchase `InvoiceNo` values per customer within the analysis window |
| **Monetary (M)** | Total net revenue ($\sum \text{Quantity} \times \text{UnitPrice}$) across valid purchase line items per customer |
| **Cancelled Invoice** | Any transaction row whose `InvoiceNo` begins with `'C'` (typically paired with negative `Quantity`) |
| **AOV** | Average Order Value ($\text{Monetary} / \text{Frequency}$) |
| **ETL** | Extract, Transform, Load |
| **SRS** | Software Requirements Specification |

### 1.4 References
- [01_Synopsis.md](file:///c:/Users/HP/OneDrive/Desktop/RFM%20-%20Customer%20Segmentation/docs/01_Synopsis.md) — Project Synopsis, Objectives, Business Questions, and 6-Week Plan.
- [Data_Dictionary.md](file:///c:/Users/HP/OneDrive/Desktop/RFM%20-%20Customer%20Segmentation/docs/Data_Dictionary.md) — Raw and Clean Schema Definitions (generated post-data creation).

### 1.5 Overview
Section 2 describes the system context, user personas, and constraints. Section 3 specifies Functional Requirements (`FR1`–`FR10`), Section 4 details Non-Functional Requirements (`NFR1`–`NFR7`) with objective measurement methods, Section 5 defines Data Requirements, and Section 6 establishes binding Acceptance Criteria.

---

## 2. Overall Description

### 2.1 Product Perspective
The system is a standalone, modular batch-analytics pipeline rather than a real-time web application. It follows a layered data architecture:
1. **Raw Ingestion Layer (`data/raw/`):** Seeded CSV tables (`customers.csv`, `products.csv`, `transactions.csv`).
2. **Transformation & Scoring Layer (`src/`, `sql/`):** Python (`pandas`/`numpy`), SQLite 3, and Oracle SQL scripts executing identical cleaning and RFM logic.
3. **Curated Output Layer (`data/clean/`, `reports/`):** Cleaned transactions, customer RFM scores/segments, and audit reconciliation reports.
4. **Presentation Layer (`powerbi/`):** Power BI semantic model and interactive dashboards.

### 2.2 Product Functions
- Deterministic synthetic retail dataset generation (`seed=42`) with controlled data anomalies.
- Automated data profiling, deduplication, null removal, cancellation/refund separation, and invalid-price filtering.
- Snapshot-based R, F, M metric aggregation and deterministic 1–5 scoring with explicit tie-handling rules.
- Rule-based customer segment mapping (>= 4 mutually exclusive segments).
- Cross-engine verification comparing Python, SQLite, Oracle SQL, and 20 hand-checked customer calculations.
- BI-ready CSV/table exports for Power BI visualization of segment headcounts and revenue.

### 2.3 User Characteristics
| Persona | Technical Proficiency | Primary Needs |
| :--- | :--- | :--- |
| **Data Analyst / Student Developer** | Intermediate Python, SQL, Power BI | Reproducible scripts, clean schemas, automated tests, and SQL parity |
| **Marketing / Retention Manager** | Non-technical / BI consumer | Clear segment definitions, customer counts, revenue share, and actionable retention targets |
| **Academic Evaluator / Auditor** | Technical reviewer | Transparent documentation, deterministic seed, and verifiable 20-customer manual audit |

### 2.4 Constraints
- **Reproducibility:** Random data generation must use a fixed seed (`42`) so all runs produce byte-identical raw files.
- **SQL Dialect Dual-Support:** SQL scripts must include an executable local SQLite 3 implementation and a syntactically valid Oracle SQL (19c/21c) equivalent using standard Oracle idioms (`TO_DATE`, `VARCHAR2`, `NUMBER`, `NTILE` / `PERCENT_RANK`, `CTE`).
- **Offline Execution:** Pipeline execution must not depend on external cloud APIs or paid services.

### 2.5 Assumptions and Dependencies
- Python 3.10+ environment with `pandas`, `numpy`, `openpyxl`, `sqlite3`, and `pytest` installed.
- Power BI Desktop available on Windows for opening and refreshing `.pbix` dashboards.
- Analysis `SnapshotDate` is deterministically defined as `MAX(InvoiceDate) + 1 day` over valid transactions.

---

## 3. Functional Requirements

| ID | Requirement Name | Description | Priority | Source / Verification |
| :--- | :--- | :--- | :--- | :--- |
| **FR1** | **Deterministic Synthetic Data Generation** | The system shall generate `customers.csv` (1,200 rows), `products.csv`, and `transactions.csv` (~15,000 rows) into `data/raw/` using `seed=42`, intentionally injecting duplicates, null `CustomerID`s, `'C'`-prefixed cancelled invoices with negative quantities, zero/negative unit prices, single-order customers, and exact R/F/M value ties. | Must Have | `src/01_generate_data.py` execution & row inspection |
| **FR2** | **Schema & Data Dictionary Generation** | The system shall document every table, column, data type, description, and example/business rule in both Markdown (`docs/Data_Dictionary.md`) and Excel (`docs/Data_Dictionary.xlsx`). | Must Have | File existence & schema match check |
| **FR3** | **Duplicate & Null Remediation** | The cleaning pipeline shall remove exact duplicate transaction rows (retaining the first occurrence) and exclude rows where `CustomerID` is null/empty, logging exact dropped counts. | Must Have | Cleaning audit log & `pytest` |
| **FR4** | **Cancellation & Anomaly Filtering** | The pipeline shall separate/exclude cancelled/refund invoices (`InvoiceNo` starting with `'C'`, or `Quantity <= 0`) and invalid pricing rows (`UnitPrice <= 0`) from net RFM purchase scoring while summarizing refund metrics separately for business question #5. | Must Have | Cleaning summary & refund audit |
| **FR5** | **RFM Metric Computation** | For every customer with $\ge 1$ valid transaction, the system shall compute `Recency` (days from customer's max valid `InvoiceDate` to `SnapshotDate`), `Frequency` (count of distinct valid `InvoiceNo`), and `Monetary` ($\sum(\text{Quantity} \times \text{UnitPrice})$ rounded to 2 decimals). | Must Have | Python, SQLite, Oracle SQL parity |
| **FR6** | **Deterministic Tie-Aware R/F/M Scoring** | The system shall assign integer scores `R_Score`, `F_Score`, and `M_Score` from `1` to `5` (5 = best: lowest Recency, highest Frequency, highest Monetary) using deterministic rank-based quantile bucketing (`rank(method='first')` or `NTILE(5) OVER (ORDER BY metric, CustomerID)`) so exact ties never cause non-deterministic splits across runs. | Must Have | Tie-breaker unit test & 20-customer audit |
| **FR7** | **Customer Segment Assignment** | The system shall assign every scored customer to exactly 1 of $\ge 4$ mutually exclusive RFM segments (e.g., `Champions`, `Loyal Customers`, `Potential Loyalists`, `At Risk`, `Hibernating`, `Single-Order / Needs Attention`) based on a documented `R_Score`/`F_Score`/`M_Score` rule matrix. | Must Have | Null/cardinality assertion (`segment_count >= 4`, 0 unassigned) |
| **FR8** | **Dual SQL Engine Implementation** | The system shall provide SQL scripts in `sql/` for both **SQLite 3** (executed and verified against Python outputs) and **Oracle SQL** (syntax-compliant DDL + analytical query script). | Must Have | SQLite execution test & Oracle SQL review |
| **FR9** | **20-Customer Manual Verification** | The system shall export a stratified audit sample of 20 customers (including Champions, single-order buyers, refund-affected buyers, and exact-tie cases) and verify 100% match between manual calculation, Python output, and SQL output. | Must Have | `reports/` verification table & `pytest` |
| **FR10** | **Power BI Reporting Dataset & Dashboard** | The system shall output clean star-schema CSVs (`data/clean/`) and a Power BI report (`powerbi/`) displaying total customers, total revenue, segment size (count & %), segment revenue (amount & %), and Pareto revenue concentration. | Must Have | Power BI model & visual checklist |

---

## 4. Non-Functional Requirements

| ID | Category | Requirement Description | Target Metric | Measurement Method |
| :--- | :--- | :--- | :--- | :--- |
| **NFR1** | **Reproducibility** | Repeated runs of data generation and ETL scripts on the same inputs must yield identical outputs. | 100% deterministic output | Compute SHA-256 checksums of `data/raw/*.csv` and `data/clean/*.csv` across two consecutive runs and assert hash equality. |
| **NFR2** | **Performance (ETL)** | Full end-to-end Python ETL (ingestion, cleaning, RFM calculation, export) on ~15,000 rows must execute rapidly on standard student hardware. | Execution time $< 10$ seconds | Measure wall-clock runtime using Python `time.perf_counter()` across 3 runs. |
| **NFR3** | **Cross-Platform Accuracy** | RFM metrics (`Recency`, `Frequency`, `Monetary`), scores, and segments computed in Python and SQLite must match identically. | 0 mismatches across all valid customers | Automated `pytest` inner-join diff comparing Python `rfm_segments.csv` vs. SQLite query results (`assert diff_rows == 0`). |
| **NFR4** | **Auditability & Traceability** | Every row removed during cleaning must be categorized by reason (duplicate, null ID, cancellation, invalid price) so row counts reconcile exactly. | $\text{Raw Rows} - \sum \text{Dropped} = \text{Clean Rows}$ (0 unaccounted rows) | Arithmetic reconciliation check in cleaning report and automated test assertion. |
| **NFR5** | **Code Quality & Modularity** | Source code must follow PEP 8 conventions, modular function design, docstrings, and zero hardcoded absolute local paths. | 100% relative paths from project root; clean `pytest` pass | Static inspection and running `pytest` from repository root on a clean shell. |
| **NFR6** | **SQL Dialect Portability** | SQL scripts must clearly separate SQLite-specific functions (`julianday`, `strftime`) from Oracle SQL functions (`TRUNC`, `TO_DATE`, `NUMBER`, `VARCHAR2`). | Zero cross-dialect syntax contamination | Execute SQLite scripts via Python `sqlite3`; inspect Oracle scripts against Oracle 19c+ grammar rules. |
| **NFR7** | **BI Usability** | Power BI dashboard visuals must render cleanly with clear labels, currency formatting, and interactive cross-filtering across segments. | $< 5$ seconds visual refresh; 100% labeled axes/KPIs | Manual Power BI Desktop interaction & filter-click timing check. |

---

## 5. Data Requirements

### 5.1 Raw Input Tables (`data/raw/`)
1. **`customers.csv` (1,200 rows):** Master customer dimension (`CustomerID`, `CustomerName`, `Email`, `Country`, `SignupDate`, `AcquisitionChannel`).
2. **`products.csv` (~150–250 rows):** Product catalog (`StockCode`, `Description`, `Category`, `UnitPrice`).
3. **`transactions.csv` (~15,000 rows):** Line-item retail order events (`InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`, `Country`), intentionally containing:
   - Exact duplicate rows (~1.5–2.5% of rows).
   - Missing/null `CustomerID` values (~3–5% of rows).
   - Cancelled/refund invoices (`InvoiceNo` prefixed with `'C'`, negative `Quantity`, ~3–4% of rows).
   - Zero or negative `UnitPrice` anomalies (~0.5–1% of rows).
   - Single-order customers (~15–20% of customers).
   - Deliberate exact ties in Recency, Frequency, and Monetary metrics across selected customers.

### 5.2 Clean & Output Datasets (`data/clean/`)
1. **`transactions_clean.csv`:** Validated, deduplicated positive-revenue line items (`CustomerID` non-null, `InvoiceNo` not starting with `'C'`, `Quantity > 0`, `UnitPrice > 0`) plus computed `LineTotal = Quantity * UnitPrice`.
2. **`transactions_refunds.csv`:** Isolated cancelled/refund records for separate refund behavior analysis.
3. **`rfm_customers.csv`:** One row per valid customer containing `CustomerID`, `Recency`, `Frequency`, `Monetary`, `R_Score`, `F_Score`, `M_Score`, `RFM_Code`, `RFM_Total`, and `Segment`.

---

## 6. Acceptance Criteria

The project shall be considered complete and accepted only when **all** of the following criteria are verified and passed:

1. **AC1 — Complete Customer Segment Coverage:** Every valid transacting customer in the cleaned dataset is assigned to **exactly 1** RFM segment, with **at least 4 distinct RFM segments** populated (target 6+ segments) and zero `NULL` or `"Unassigned"` segment labels.
2. **AC2 — 20-Customer Manual Audit Parity:** A stratified sample of **20 hand-checked customers** (explicitly covering tie-breakers, single-order customers, and customers with prior cancellations) shows **100% exact match** on `Recency`, `Frequency`, `Monetary`, `R_Score`, `F_Score`, `M_Score`, and `Segment` across manual calculation, Python output, and SQL outputs.
3. **AC3 — Data Quality Remediation Verification:** Running the ETL pipeline removes 100% of injected duplicates, null `CustomerID`s, `'C'`-prefixed cancellations, and `UnitPrice <= 0` rows from `transactions_clean.csv`, with all dropped counts reconciling mathematically to `transactions.csv`.
4. **AC4 — Cross-Engine SQL Reconciliation:** SQLite execution produces row-for-row identical RFM scores and segment assignments compared to Python (`0` discrepancies), and the Oracle SQL script implements the identical business logic using valid Oracle syntax.
5. **AC5 — Power BI Dashboard Completeness:** The Power BI dashboard (`powerbi/`) visibly displays **segment size** (customer count and % share) and **segment revenue** (total Monetary revenue and % share), supports interactive filtering by segment/country/channel, and reconciles totals to `rfm_customers.csv`.
6. **AC6 — Automated Test Suite:** All unit and integration tests in `tests/` execute cleanly via `pytest` with a 100% pass rate and zero skipped assertions.
