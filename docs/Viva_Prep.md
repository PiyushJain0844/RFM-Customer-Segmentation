# Viva & Code Walkthrough Guide — Customer Segmentation using RFM

This guide provides line-by-line plain-English explanations of our core cleaning script ([src/02_clean_data.py](../src/02_clean_data.py)) and analytical SQL suite ([sql/queries.sql](../sql/queries.sql)), followed by 10 likely B.Tech viva questions with concise model answers.

---

## Part 1: Line-by-Line Walkthrough of `src/02_clean_data.py`

| Line Range | Code Block / Symbol | Plain-English Explanation |
| :--- | :--- | :--- |
| **L1–L24** | Module docstring, imports & paths | Documents input/output CSVs; imports `Path` and `pandas`; resolves `PROJECT_ROOT` dynamically (`Path(__file__).resolve().parent.parent`) so `RAW_DIR` (`data/raw`) and `CLEAN_DIR` (`data/clean`) work from any current directory without hardcoded paths. |
| **L26–L53** | `build_dim_customer()` | Copies raw customers, records initial row count, drops duplicate `CustomerID`s (`keep='first'`), filters out missing IDs, casts `CustomerID` to `int64`, strips leading/trailing whitespace from text columns, lowercases `Email`, parses `SignupDate` with `pd.to_datetime(..., errors='coerce')`, formats dates as ISO `YYYY-MM-DD`, sorts by `CustomerID`, and returns the cleaned table plus dropped count. |
| **L56–L70** | `build_dim_product()` | Deduplicates products on `StockCode`, trims whitespace on `StockCode`, `Description`, and `Category`, converts `UnitPrice` to numeric rounded to 2 decimals, drops blank SKUs or non-positive prices (`UnitPrice <= 0`), sorts by `StockCode`, and returns the cleaned catalog. |
| **L73–L95** | `build_dim_date()` | Takes clean transaction timestamps, finds the earliest and latest calendar day (`normalize()`), generates every continuous date in between (`pd.date_range(..., freq='D')`), and derives `DateKey` (`YYYYMMDD`), `Year`, `Quarter`, `YearQuarter`, `Month`, `MonthName`, `YearMonth`, `Day`, `DayOfWeek` (1=Mon..7=Sun), `DayName`, and `IsWeekend` (`0`/`1`). |
| **L98–L118** | `clean_transactions()` — Step 1 (Duplicates) | Initializes an empty `quality_log` list and captures `raw_count`. Calls `drop_duplicates(keep='first')`, computes exact rows dropped (`310`), and appends an audit entry to `quality_log`. |
| **L120–L131** | Step 2 (Null `CustomerID`) | Creates a boolean mask for missing `CustomerID` (`460` rows after deduplication), logs the exact count, filters them out, and safely casts remaining `CustomerID`s to `int64`. |
| **L133–L153** | Step 3 (Cancellations & Refunds) | Trims `InvoiceNo`, flags rows starting with `'C'` or having `Quantity <= 0` (`450` rows), **calculates and logs refund totals before removal** (`450` invoices, `-1,178` units, `-$27,188.21`), then excludes them from valid sales. |
| **L155–L170** | Step 4 (`UnitPrice <= 0`) | Flags null or `<= 0` unit prices (`120` rows: `70` zero-price + `50` negative-price), logs the breakdown, and removes them. |
| **L172–L184** | Step 5 (Date Parsing) | Parses `InvoiceDate` with `errors='coerce'`, logs any unparseable timestamps (`0` rows), and retains valid timestamps aligned by index. |
| **L186–L212** | Step 6 (Foreign Key Validation) | Trims `StockCode` and `Country`, checks every `CustomerID` against `dim_customer["CustomerID"]` and every `StockCode` against `dim_product["StockCode"]`, logs orphan counts (`0` each), and drops any unmatched keys. |
| **L214–L247** | Derived Columns & `SalesKey` | Formats `DateKey` (`YYYYMMDD`), `InvoiceDate` (`YYYY-MM-DD HH:MM:SS`), and `InvoiceDay` (`YYYY-MM-DD`); casts `Quantity`/`UnitPrice`; computes `LineTotal = round(Quantity * UnitPrice, 2)`; sorts deterministically; inserts surrogate primary key `SalesKey` (`1..13,735`); and returns `fact_sales`, `quality_log`, and `refund_stats`. |
| **L250–L294** | `verify_clean_outputs()` | Runs defensive assertions: `0` nulls across all 4 tables; unique PKs (`CustomerID`, `StockCode`, `DateKey`); `UnitPrice > 0`, `Quantity > 0`, `LineTotal > 0`, no `'C'` invoices, no business duplicates; 100% FK integrity; and exact arithmetic reconciliation (`raw - dropped == clean`). |
| **L296–L365** | `main()` | Orchestrates reading raw CSVs, calling dimension/fact builders, building `dim_date`, running `verify_clean_outputs()`, exporting the 5 CSVs to `data/clean/`, and printing summary statistics. |

---

## Part 2: Line-by-Line Walkthrough of `sql/queries.sql`

| Line Range | Query Block | Plain-English Explanation |
| :--- | :--- | :--- |
| **L1–L6** | File Header | Explains SQLite 3 target dialect and the `-- [QUERY: Qn]` delimiter convention parsed by `src/03_load_sql.py`. |
| **L8–L33** | **Q1** (Monthly Trend) | Joins `fact_sales` (`f`) with `dim_date` (`d`) on `DateKey`, groups by `YearMonth`/`Year`/`Month`/`MonthName`, and computes `ActiveCustomers` (`COUNT(DISTINCT CustomerID)`), `TotalOrders` (`COUNT(DISTINCT InvoiceNo)`), `TotalUnits`, `TotalRevenue`, and `AvgOrderValue` (using `NULLIF` to guard against division by zero), ordered chronologically. |
| **L36–L70** | **Q2** (Base RFM Metrics) | Uses a CTE `snapshot_ref` to set `SnapshotDay = DATE(MAX(InvoiceDay), '+1 day')` (`2026-11-01`), joins `fact_sales` with `dim_customer`, and computes per-customer `FirstPurchaseDate`, `LastPurchaseDate`, `Recency` (`CAST(ROUND(julianday(SnapshotDay) - julianday(MAX(InvoiceDay))) AS INTEGER)`), `Frequency` (`COUNT(DISTINCT InvoiceNo)`), and `Monetary` (`ROUND(SUM(LineTotal), 2)`). |
| **L73–L135** | **Q3** (`NTILE(5)` Scoring) | Extends Q2 with a `rfm_scores` CTE applying `NTILE(5) OVER (ORDER BY metric, CustomerID ASC)` for `R_Score` (`Recency DESC` so fewer days = score 5), `F_Score` (`Frequency ASC`), and `M_Score` (`Monetary ASC`). Concatenates `RFM_Code` (`'111'`–`'555'`) and sums `RFM_Total` (`3`–`15`). Documents why `, CustomerID ASC` is critical for deterministic ties. |
| **L138–L210** | **Q4** (Segment Assignment) | Applies a mutually exclusive 6-branch `CASE WHEN` hierarchy over `(R_Score, F_Score, M_Score)` to classify all 1,200 customers into `Champions`, `Loyal Customers`, `Potential Loyalists`, `Needs Attention`, `At Risk`, or `Hibernating / One-Time`. |
| **L213–L269** | **Q5** (Segment Summary) | Aggregates Q4 by `Segment` and uses nested window aggregates (`SUM(COUNT(*)) OVER ()` and `SUM(SUM(Monetary)) OVER ()`) to compute `CustomerSharePct` and `RevenueSharePct` alongside average R, F, and M metrics. |
| **L272–L335** | **Q6** (Country $\times$ Segment) | Joins `fact_sales`, `dim_customer`, and the `segmented` CTE, groups by `(Country, Segment)`, and uses `SUM(SUM(f.LineTotal)) OVER (PARTITION BY c.Country)` to compute each segment's revenue share within every country. |
| **L338–L399** | **Q7** (`LAG()` Repeat Gaps) | First collapses `fact_sales` to `(CustomerID, InvoiceNo)` order grain (`customer_orders` CTE) so multi-item invoices don't create false 0-day item gaps; then `order_gaps` uses `LAG(OrderDay) OVER (PARTITION BY CustomerID ORDER BY OrderDay ASC, InvoiceNo ASC)` to look up the previous order date; filters `WHERE PrevOrderDay IS NOT NULL` (leaving `984` repeat buyers) and aggregates `AvgDaysBetweenOrders`, `MinGapDays`, and `MaxGapDays`. |

---

## Part 3: Top 10 B.Tech Viva Questions & Model Answers

1. **Q1: What is RFM analysis, and why is it preferred over simple total-spend ranking in retail?**  
   **Model Answer:** RFM evaluates customers on three independent behavioral dimensions: **Recency** (days since last purchase), **Frequency** (distinct order count), and **Monetary** (total net spend). Ranking by Monetary alone treats a dormant customer who spent $1,000 ten months ago the same as an active buyer who spent $1,000 last week. RFM separates active **Champions** (`Avg R = 21.8d`) from **At Risk** high spenders (`Avg R = 165.5d`), enabling targeted retention vs. VIP marketing.

2. **Q2: Why is `R_Score` sorted in descending order (`Recency DESC`) while `F_Score` and `M_Score` are sorted ascending?**  
   **Model Answer:** In RFM conventions, **5 always means best** and **1 means worst**. Because lower Recency days mean a more recent purchase (e.g., 2 days ago is better than 300 days ago), sorting `Recency DESC` puts the oldest buyers in bucket `1` and the most recent buyers in bucket `5`. Conversely, higher Frequency and Monetary are better, so `ASC` assigns `5` to the top quintile.

3. **Q3: How does `NTILE(5)` behave when many customers share identical values (like 216 single-order buyers with `Frequency = 1`), and how did you solve non-determinism?**  
   **Model Answer:** `NTILE(5)` divides sorted rows into 5 equal-sized buckets (`1,200 / 5 = 240` customers each). When more than 240 customers tie on `Frequency = 1` or `2`, rows on the bucket boundary would be split arbitrarily depending on physical disk/memory order unless a deterministic tie-breaker is provided. By writing `NTILE(5) OVER (ORDER BY Frequency ASC, CustomerID ASC)` in SQL and matching `sort_values(['metric', 'CustomerID'])` in Python, both engines break ties identically with `0` mismatches.

4. **Q4: Why did you exclude cancelled `'C'` invoices and `Quantity <= 0` rows instead of simply summing positive and negative rows?**  
   **Model Answer:** First, our audit showed **450** cancelled invoices totaling **-$27,188.21**; some refunds occur in a window after an earlier purchase or correspond to noisy guest/error rows. Second, `COUNT(DISTINCT InvoiceNo)` would erroneously count a cancellation invoice as an *extra* purchase order (`Frequency + 1`) if not separated! Logging refund totals in `data_quality_log.csv` and excluding `'C'` invoices ensures Frequency reflects actual completed orders and Monetary reflects valid purchase spend.

5. **Q5: Why did you choose a Star Schema (`dim_customer`, `dim_product`, `dim_date`, `fact_sales`) instead of a single flat CSV?**  
   **Model Answer:** A star schema separates descriptive attributes (dimensions) from measurable events (`fact_sales`), eliminating redundant storage of customer emails/product categories across 13,735 transaction rows, enforcing referential integrity via Foreign Keys, enabling clean `1:*` filtering in Power BI without circular relationships, and supporting continuous time-intelligence via a dedicated `dim_date` table.

6. **Q6: Why did you define `SnapshotDay` as `MAX(InvoiceDay) + 1 day` (`2026-11-01`) instead of `TODAY()`?**  
   **Model Answer:** Using `TODAY()` makes `Recency` drift every day the script is re-run, breaking reproducibility (`NFR1`) and invalidating historical comparisons. Anchoring `SnapshotDay = MAX(InvoiceDay) + 1` ensures `Recency >= 1` for all purchases and produces identical outputs across runs and across Python/SQLite/Oracle.

7. **Q7: Explain the key syntax and data-type differences between your SQLite DDL (`sql/schema.sql`) and Oracle SQL.**  
   **Model Answer:** SQLite uses dynamic typing (`INTEGER`, `REAL`, `TEXT`) and stores ISO-8601 dates as strings, whereas Oracle requires fixed-precision `NUMBER(p, s)` (e.g., `NUMBER(12, 2)` for currency), bounded `VARCHAR2(n)`, and binary `DATE` / `TIMESTAMP(0)`. Additionally, Oracle treats `Date` as a reserved word (requiring `CalendarDate` in `dim_date`), uses `GENERATED BY DEFAULT ON NULL AS IDENTITY` (or `SEQUENCE`) instead of SQLite's `INTEGER PRIMARY KEY` rowid alias, and uses `TRUNC(d1) - TRUNC(d2)` for exact day subtraction instead of SQLite's `julianday()`.

8. **Q8: In `Q7` (`LAG()` repeat-purchase gap analysis), why did you first group `fact_sales` by `(CustomerID, InvoiceNo)` in a CTE before calling `LAG()`?**  
   **Model Answer:** `fact_sales` is at **order line-item grain** (multiple products per invoice). Running `LAG(OrderDay)` directly on `fact_sales` would compare items within the *same* invoice, generating artificial `0`-day gaps and inflating transition counts. Aggregating to `(CustomerID, InvoiceNo)` first collapses each basket to a single order before measuring true inter-order cadence.

9. **Q9: How did you verify that your Python calculations and SQL queries agree?**  
   **Model Answer:** Three independent layers of verification: (1) `src/04_analysis_charts.py` performs a row-by-row inner join across all `1,200` customers comparing Python outputs vs. `reports/sql_q4.csv` (`0` mismatches); (2) `reports/rfm_20_sample_check.csv` extracts 20 diverse customers (including single-order ties and all 6 segments) with raw invoice lists for hand verification; and (3) `tests/test_pipeline.py` enforces 7 automated `pytest` assertions (`7/7 PASS`).

10. **Q10: What is your single most actionable business finding from the final numbers?**  
    **Model Answer:** **Champions** (`21.42%` of customers = `257` people) drive **68.21%** (`$917,040.45`) of net revenue, while **227 At Risk** repeat buyers (`Avg F = 4.39`, `$159,692.09` historical revenue) haven't purchased for an average of **165.5 days**. Simultaneously, repeat buyers spend **13.7x** more on average (`$1,344.90`) than single-order buyers (`$97.89`). The highest-ROI marketing actions are VIP retention for Champions, immediate win-back campaigns for At Risk buyers, and 21-day second-order conversion triggers for the `111` recent single-order buyers.
