# Final Project Report: Customer Segmentation using RFM

**Domain:** Retail & E-Commerce Analytics  
**Program:** B.Tech 2nd Year Project  
**Analysis Snapshot Date:** `2026-11-01`  

---

## 1. Abstract

This project implements an end-to-end Recency, Frequency, and Monetary (RFM) customer segmentation pipeline for a synthetic e-commerce dataset containing **15,075** raw line-item transactions across **1,200** customers and **150** SKUs (`seed=42`). Following rigorous data-quality remediation—which removed **1,340** defective rows (`310` exact duplicates, `460` null `CustomerID`s, `450` cancelled `'C'`-prefixed refund rows worth **-$27,188.21**, and `120` non-positive `UnitPrice` rows)—the remaining **13,735** clean transactions (**4,969** distinct orders totaling **$1,344,526.56** in net revenue) were modeled into a 4-table star schema and analyzed identically in Python (`pandas`), SQLite 3, and Oracle-compatible SQL. Deterministic `NTILE(5)` quintile scoring with `, CustomerID ASC` tie-breaking classified all **1,200** customers into **6** mutually exclusive segments. Results reveal severe Pareto concentration: **Champions** (`21.42%` of customers) generate **68.21%** (**$917,040.45**) of total net revenue, whereas **216** single-order buyers (`18.0%` of customers) generate just **1.57%** of revenue. All outputs achieved **0 mismatches** between Python and SQL, passed **7/7** automated tests, and reconciled across a 20-customer manual audit sample.

---

## 2. Problem Statement

Online retail businesses accumulate thousands of raw transactional records containing duplicates, missing customer identifiers, cancelled orders, and pricing anomalies that obscure true purchasing behavior. Without a structured customer valuation framework, marketing and retention teams treat high-value repeat buyers, occasional shoppers, and churn-risk customers identically, leading to wasted promotional spend and missed retention opportunities. This project implements a reproducible Recency, Frequency, and Monetary (RFM) segmentation pipeline using Python, SQLite, Oracle SQL, and Power BI to transform raw e-commerce transaction logs into actionable customer segments verified through quantitative auditing.

---

## 3. Data and Cleaning

### 3.1 Raw Dataset Overview
Three seeded datasets (`seed=42`) were generated into `data/raw/` via [src/01_generate_data.py](../src/01_generate_data.py):
- `customers.csv`: **1,200** customer master records across 10 countries and 5 acquisition channels.
- `products.csv`: **150** SKU records across 6 retail categories (`UnitPrice` range `$6.64`–`$58.16`).
- `transactions.csv`: **15,075** raw line-item rows (`2025-11-01 09:05:00` to `2026-10-31 20:21:00`).

### 3.2 Sequential Data-Quality Audit (`data/clean/data_quality_log.csv`)

Every cleaning rule executed in [src/02_clean_data.py](../src/02_clean_data.py) was logged without silent row drops:

| issue | rule_applied | rows_affected |
| :--- | :--- | ---: |
| Exact duplicate rows | Drop exact duplicate rows across all columns (`keep='first'`) | 310 |
| Null CustomerID | Drop rows where `CustomerID` is null/missing | 460 |
| Cancelled invoices (`'C'`) and `Quantity <= 0` | Exclude rows with `InvoiceNo` starting with `'C'` or `Quantity <= 0` *(Logged refunds: 450 invoices, -1,178 units, total value -27,188.21)* | 450 |
| Non-positive `UnitPrice` (`<= 0`) | Drop rows where `UnitPrice <= 0` or null *(70 zero-price, 50 negative-price)* | 120 |
| Invalid `InvoiceDate` | Parse `InvoiceDate` to `YYYY-MM-DD HH:MM:SS` and drop unparseable dates | 0 |
| Orphan `CustomerID` foreign key | Drop rows whose `CustomerID` is absent from `dim_customer.csv` | 0 |
| Orphan `StockCode` foreign key | Drop rows whose `StockCode` is absent from `dim_product.csv` | 0 |
| Dimension hygiene (`dim_customer` & `dim_product`) | Deduplicate PKs, standardize `SignupDate`/emails, enforce `UnitPrice > 0` | 0 |

**Mathematical Reconciliation:** `15,075 raw rows - 1,340 removed rows = 13,735 clean fact_sales rows` (with **0** null values across all clean tables).

---

## 4. Design (Star Schema & RFM Scoring Rules)

### 4.1 Star Schema Architecture
Cleaned outputs form a 4-table star schema documented in [er_diagram.md](er_diagram.md) and enforced via DDL constraints in [schema.sql](../sql/schema.sql):
- **`dim_customer`** (`1,200` rows, PK: `CustomerID`)
- **`dim_product`** (`150` rows, PK: `StockCode`)
- **`dim_date`** (`365` daily calendar rows `2025-11-01` to `2026-10-31`, PK: `DateKey`)
- **`fact_sales`** (`13,735` rows, PK: `SalesKey`, FKs: `CustomerID`, `StockCode`, `DateKey`, `LineTotal = Quantity * UnitPrice`)

### 4.2 RFM Metric & Scoring Rules
- **Recency (`R`):** Calendar days from customer's `MAX(InvoiceDay)` to `SnapshotDay` (`2026-11-01`). Lower is better (`R_Score = 5` for most recent).
- **Frequency (`F`):** `COUNT(DISTINCT InvoiceNo)` across valid orders. Higher is better (`F_Score = 5` for highest order counts).
- **Monetary (`M`):** `SUM(LineTotal)` rounded to 2 decimal places. Higher is better (`M_Score = 5` for highest spend).
- **Deterministic Tie-Breaking:** `NTILE(5) OVER (ORDER BY metric [DESC|ASC], CustomerID ASC)` resolves exact ties (e.g., 216 single-order buyers with `Frequency = 1`) identically in Python, SQLite, and Oracle SQL.

### 4.3 Mutually Exclusive 6-Segment Mapping
1. **Champions:** `R_Score >= 4 AND F_Score >= 4 AND M_Score >= 4`
2. **Loyal Customers:** `R_Score >= 3 AND F_Score >= 3` (excluding Champions)
3. **Potential Loyalists:** `R_Score >= 4 AND F_Score <= 2`
4. **Needs Attention:** `R_Score = 3 AND F_Score <= 2`
5. **At Risk:** `R_Score <= 2 AND F_Score >= 3`
6. **Hibernating / One-Time:** `ELSE` (`R_Score <= 2 AND F_Score <= 2`)

---

## 5. Implementation

- **ETL & Star Schema (`src/02_clean_data.py`):** Cleaned raw CSVs, standardized ISO dates, computed `LineTotal`, built `dim_date`, and exported `data/clean/*.csv`.
- **Relational Database & SQL Analytics (`sql/schema.sql`, `sql/queries.sql`, `src/03_load_sql.py`):** Created `reports/rfm_project.db` with `PRAGMA foreign_keys = ON`, executed 7 analytical SQL queries (`Q1`–`Q7`, including `NTILE(5)` scoring, `CASE WHEN` segmentation, country joins, and `LAG()` repeat-gap analysis), and exported `reports/sql_q1.csv`–`reports/sql_q7.csv`. Oracle SQL syntax differences are documented inline.
- **Python RFM Scoring, Charts & Notebook (`src/04_analysis_charts.py`, `notebooks/Analysis.ipynb`):** Replicated SQL `NTILE(5)` scoring in `pandas`, verified 0 mismatches across all 1,200 customers, exported `data/clean/rfm_customers.csv`, `reports/kpis.json`, `reports/rfm_20_sample_check.csv`, and generated 4 PNG charts in `reports/`.
- **BI Reporting Blueprint (`docs/PowerBI_Guide.md`):** Defined Power BI Desktop import, `1:*` / `1:1` relationships, `dim_date` Date Table setup, 7 DAX measures, and a 3-page colorblind-safe Okabe-Ito dashboard layout.

---

## 6. Results

### 6.1 Overall Headline KPIs (`reports/kpis.json`)
- **Total Customers:** `1,200` (`984` repeat buyers [`82.0%`], `216` single-order buyers [`18.0%`])
- **Total Orders:** `4,969` (`13,735` line items)
- **Total Net Revenue:** `$1,344,526.56`
- **Average Order Value (AOV):** `$270.58`
- **Average Recency / Frequency:** `100.99 days` / `4.14 orders`

### 6.2 RFM Segment Performance Table (`reports/sql_q5.csv`)

| Segment | CustomerCount | CustomerSharePct | TotalRevenue | RevenueSharePct | AvgRecencyDays | AvgFrequency | AvgMonetary |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Champions** | 257 | 21.42% | $917,040.45 | 68.21% | 21.8 | 8.51 | $3,568.25 |
| **Loyal Customers** | 236 | 19.67% | $198,413.54 | 14.76% | 44.6 | 4.36 | $840.74 |
| **At Risk** | 227 | 18.92% | $159,692.09 | 11.88% | 165.5 | 4.39 | $703.49 |
| **Hibernating / One-Time** | 253 | 21.08% | $31,417.71 | 2.34% | 234.5 | 1.57 | $124.18 |
| **Potential Loyalists** | 133 | 11.08% | $24,031.70 | 1.79% | 22.2 | 1.71 | $180.69 |
| **Needs Attention** | 94 | 7.83% | $13,931.07 | 1.04% | 55.3 | 1.43 | $148.20 |
| **Total** | **1,200** | **100.00%** | **$1,344,526.56** | **100.00%** | — | — | — |

### 6.3 Visual Highlights
- **Monthly Trend:** ![Monthly Revenue & Order Trend](../reports/chart1_monthly_trend.png)
- **Segment Share vs. Revenue:** ![RFM Segment Distribution](../reports/chart2_rfm_segments.png)
- **Geographic Distribution:** ![Top 10 Countries by Revenue](../reports/chart3_by_region.png)
- **Single-Order vs. Repeat Buyers:** ![Single-Order vs Repeat Analysis](../reports/chart4_one_time_vs_repeat.png)

### 6.4 20-Customer Manual Verification Summary (`reports/rfm_20_sample_check.csv`)
A stratified audit sample of **20** customers—spanning all **6** RFM segments, **9** single-order buyers (`Frequency = 1`), and **2** exact `(Recency, Frequency, Monetary)` tie-breaker pairs (`CustomerID` `10139` & `10186` at `52d / 1 / $33.58`; `10103` & `10142` at `16d / 1 / $17.27`)—was reconciled against invoice lists (`DistinctInvoices`), raw dates, and `sql_q4.csv`. Every metric, score, `RFM_Code`, and `Segment` matched with **0** discrepancies.

---

## 7. Insights and Recommendations

1. **Champions (257 customers | 68.21% of revenue | $3,568.25 avg spend):** Protect core revenue through VIP early access, priority customer support, and referral bonuses—avoid margin-eroding blanket coupons.
2. **Loyal Customers (236 customers | 14.76% of revenue | Avg F = 4.36):** Grow basket depth via curated category cross-sells and loyalty-tier milestones designed to graduate them into Champions.
3. **At Risk (227 customers | 11.88% of revenue | Avg Recency = 165.5 days):** High urgency win-back target holding **$159,692.09** in historical value; deploy personalized replenishment emails and time-limited 15% comeback incentives.
4. **Potential Loyalists (133 customers | Avg Recency = 22.2 days | Avg F = 1.71):** Convert recent buyers—especially the **111** single-order customers who purchased within the last 90 days—via automated 21-day second-order onboarding offers.
5. **Needs Attention (94 customers | Avg Recency = 55.3 days):** Prevent drift into dormancy with curated product recommendations and free-shipping threshold nudges.
6. **Hibernating / One-Time (253 customers | 2.34% of revenue | Avg Recency = 234.5 days):** Cap paid acquisition/retargeting spend; run low-cost automated seasonal re-engagement campaigns and archive non-responders.

---

## 8. Testing (`reports/test_results.csv`)

Automated validation executed via [tests/test_pipeline.py](../tests/test_pipeline.py) and `pytest` (`7 passed in 8.64s`):

| test_id | test_name | status | details | executed_at |
| :--- | :--- | :--- | :--- | :--- |
| T01 | Zero duplicate CustomerIDs in rfm_customers.csv | PASS | All assertions passed | 2026-11-26 10:30:09 UTC |
| T02 | Zero missing required fields across clean tables | PASS | All assertions passed | 2026-11-26 10:30:09 UTC |
| T03 | Valid RFM & fact_sales value ranges | PASS | All assertions passed | 2026-11-26 10:30:09 UTC |
| T04 | Python vs SQL total revenue parity (<= 0.1%) | PASS | All assertions passed | 2026-11-26 10:30:09 UTC |
| T05 | All customers assigned to 1 of >= 4 RFM segments | PASS | All assertions passed | 2026-11-26 10:30:09 UTC |
| T06 | Star-schema referential integrity | PASS | All assertions passed | 2026-11-26 10:30:09 UTC |
| T07 | 20-customer manual audit sample matches SQL output | PASS | All assertions passed | 2026-11-26 10:30:09 UTC |

---

## 9. Limitations

- **Synthetic Dataset:** Behavioral archetypes and order frequencies are simulated (`seed=42`) rather than drawn from live production ERP/POS logs.
- **Gross Purchase RFM Scope:** Cancelled `'C'` invoices (**450** invoices, **-$27,188.21**) were logged and excluded from valid purchase scoring rather than subtracted as net return-adjusted customer spend; extreme returners are therefore tracked separately.
- **Equal-Sized `NTILE(5)` Buckets:** Quintile boundaries shift if the customer base changes, and tie-breaking by `CustomerID ASC` assigns identical-metric customers at bucket edges to adjacent integer quintiles (`1` vs `2`).
- **Offline SQLite Execution:** Oracle SQL compatibility was authored and documented in `sql/schema.sql` and `sql/queries.sql` comments but executed locally against SQLite 3 rather than a live Oracle Database instance.

---

## 10. Conclusion

The RFM Customer Segmentation system successfully converted noisy raw e-commerce transaction data (`15,075` rows) into a fully reconciled star-schema warehouse (`13,735` clean fact rows across `1,200` customers and `$1,344,526.56` in revenue). Through deterministic `NTILE(5)` scoring, cross-engine Python/SQLite parity, 20-customer manual verification, and a 3-page Power BI reporting blueprint, the project equips retail marketing teams to protect their top `21.42%` Champion cohort (`68.21%` of revenue), rescue `227` At Risk repeat buyers, and convert recent single-order shoppers.

---

## 11. References

1. Hughes, A. M. (1994). *Strategic Database Marketing*. Probus Publishing (Foundational RFM methodology).
2. Kimball, R., & Ross, M. (2013). *The Data Warehouse Toolkit* (3rd ed.). Wiley (Star-schema dimensional modeling).
3. SQLite Window Functions Documentation — `NTILE()` and `LAG()`: https://www.sqlite.org/windowfunctions.html
4. Oracle Database SQL Language Reference (19c/21c) — Analytic Functions & Data Types: https://docs.oracle.com/en/database/oracle/oracle-database/
5. Microsoft Power BI DAX & Star Schema Guidance: https://learn.microsoft.com/en-us/power-bi/guidance/star-schema
