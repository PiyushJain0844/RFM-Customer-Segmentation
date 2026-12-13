-- ============================================================================
-- Customer Segmentation using RFM - Analytical Queries (SQLite 3)
-- Note: Each query block is delimited by a "-- [QUERY: Qn]" marker so
--       src/03_load_sql.py can parse and export reports/sql_q1.csv .. sql_q7.csv.
-- ============================================================================


-- [QUERY: Q1]
-- Q1: Monthly revenue and active customer trend
-- Joins fact_sales with dim_date to track monthly revenue, order count,
-- active buying customers, units sold, and Average Order Value (AOV).
-- Oracle SQL Note: Compatible directly; use TO_CHAR(InvoiceDate, 'YYYY-MM')
-- if querying without dim_date, and NVL/NULLIF identically.
SELECT
    d.YearMonth                                         AS YearMonth,
    d.Year                                              AS Year,
    d.Month                                             AS Month,
    d.MonthName                                         AS MonthName,
    COUNT(DISTINCT f.CustomerID)                        AS ActiveCustomers,
    COUNT(DISTINCT f.InvoiceNo)                         AS TotalOrders,
    SUM(f.Quantity)                                     AS TotalUnits,
    ROUND(SUM(f.LineTotal), 2)                          AS TotalRevenue,
    ROUND(SUM(f.LineTotal) / NULLIF(COUNT(DISTINCT f.InvoiceNo), 0), 2) AS AvgOrderValue
FROM fact_sales f
JOIN dim_date d
    ON f.DateKey = d.DateKey
GROUP BY
    d.YearMonth,
    d.Year,
    d.Month,
    d.MonthName
ORDER BY
    d.YearMonth ASC;


-- [QUERY: Q2]
-- Q2: Customer-level Recency, Frequency, and Monetary (RFM) base metrics
-- SnapshotDay is defined deterministically as MAX(InvoiceDay) + 1 calendar day.
-- Oracle SQL Note:
--   SQLite: DATE(MAX(InvoiceDay), '+1 day') and
--           CAST(ROUND(julianday(SnapshotDay) - julianday(MAX(InvoiceDay))) AS INTEGER)
--   Oracle: MAX(TRUNC(InvoiceDay)) + 1 and
--           TRUNC(s.SnapshotDay) - TRUNC(MAX(f.InvoiceDay))
WITH snapshot_ref AS (
    SELECT DATE(MAX(InvoiceDay), '+1 day') AS SnapshotDay
    FROM fact_sales
)
SELECT
    f.CustomerID                                        AS CustomerID,
    c.CustomerName                                      AS CustomerName,
    c.Country                                           AS Country,
    c.AcquisitionChannel                                AS AcquisitionChannel,
    MIN(f.InvoiceDay)                                   AS FirstPurchaseDate,
    MAX(f.InvoiceDay)                                   AS LastPurchaseDate,
    s.SnapshotDay                                       AS SnapshotDay,
    CAST(ROUND(julianday(s.SnapshotDay) - julianday(MAX(f.InvoiceDay))) AS INTEGER) AS Recency,
    COUNT(DISTINCT f.InvoiceNo)                         AS Frequency,
    ROUND(SUM(f.LineTotal), 2)                          AS Monetary
FROM fact_sales f
JOIN dim_customer c
    ON f.CustomerID = c.CustomerID
CROSS JOIN snapshot_ref s
GROUP BY
    f.CustomerID,
    c.CustomerName,
    c.Country,
    c.AcquisitionChannel,
    s.SnapshotDay
ORDER BY
    f.CustomerID ASC;


-- [QUERY: Q3]
-- Q3: R, F, M quintile scoring using NTILE(5) OVER (...) with deterministic tie-breaking
-- Higher score (5) is better:
--   * R_Score: Recency DESC (fewer days since last purchase -> score 5)
--   * F_Score: Frequency ASC (more distinct orders -> score 5)
--   * M_Score: Monetary ASC (higher total net spend -> score 5)
-- Oracle SQL Note on NTILE Tie Behavior:
--   When exact ties exist (e.g., 216 single-order customers with Frequency = 1),
--   NTILE(5) without a secondary key breaks ties arbitrarily by internal sort order,
--   which can differ between SQLite and Oracle SQL. Appending ", CustomerID ASC"
--   forces a 100% deterministic ordering across both engines.
WITH snapshot_ref AS (
    SELECT DATE(MAX(InvoiceDay), '+1 day') AS SnapshotDay
    FROM fact_sales
),
rfm_base AS (
    SELECT
        f.CustomerID                                    AS CustomerID,
        c.CustomerName                                  AS CustomerName,
        c.Country                                       AS Country,
        CAST(ROUND(julianday(s.SnapshotDay) - julianday(MAX(f.InvoiceDay))) AS INTEGER) AS Recency,
        COUNT(DISTINCT f.InvoiceNo)                     AS Frequency,
        ROUND(SUM(f.LineTotal), 2)                      AS Monetary
    FROM fact_sales f
    JOIN dim_customer c
        ON f.CustomerID = c.CustomerID
    CROSS JOIN snapshot_ref s
    GROUP BY
        f.CustomerID,
        c.CustomerName,
        c.Country,
        s.SnapshotDay
),
rfm_scores AS (
    SELECT
        CustomerID,
        CustomerName,
        Country,
        Recency,
        Frequency,
        Monetary,
        NTILE(5) OVER (ORDER BY Recency DESC, CustomerID ASC)  AS R_Score,
        NTILE(5) OVER (ORDER BY Frequency ASC, CustomerID ASC) AS F_Score,
        NTILE(5) OVER (ORDER BY Monetary ASC, CustomerID ASC)  AS M_Score
    FROM rfm_base
)
SELECT
    CustomerID,
    CustomerName,
    Country,
    Recency,
    Frequency,
    Monetary,
    R_Score,
    F_Score,
    M_Score,
    (CAST(R_Score AS TEXT) || CAST(F_Score AS TEXT) || CAST(M_Score AS TEXT)) AS RFM_Code,
    (R_Score + F_Score + M_Score)                       AS RFM_Total
FROM rfm_scores
ORDER BY
    RFM_Total DESC,
    Monetary DESC,
    CustomerID ASC;


-- [QUERY: Q4]
-- Q4: RFM Segment assignment using CASE WHEN (6 mutually exclusive segments)
-- Every customer maps to exactly 1 of:
--   1. Champions
--   2. Loyal Customers
--   3. Potential Loyalists
--   4. Needs Attention
--   5. At Risk
--   6. Hibernating / One-Time
-- Oracle SQL Note: Use TO_CHAR(R_Score) || TO_CHAR(F_Score) || TO_CHAR(M_Score)
--   instead of CAST(... AS TEXT) for string concatenation.
WITH snapshot_ref AS (
    SELECT DATE(MAX(InvoiceDay), '+1 day') AS SnapshotDay
    FROM fact_sales
),
rfm_base AS (
    SELECT
        f.CustomerID                                    AS CustomerID,
        c.CustomerName                                  AS CustomerName,
        c.Country                                       AS Country,
        c.AcquisitionChannel                            AS AcquisitionChannel,
        CAST(ROUND(julianday(s.SnapshotDay) - julianday(MAX(f.InvoiceDay))) AS INTEGER) AS Recency,
        COUNT(DISTINCT f.InvoiceNo)                     AS Frequency,
        ROUND(SUM(f.LineTotal), 2)                      AS Monetary
    FROM fact_sales f
    JOIN dim_customer c
        ON f.CustomerID = c.CustomerID
    CROSS JOIN snapshot_ref s
    GROUP BY
        f.CustomerID,
        c.CustomerName,
        c.Country,
        c.AcquisitionChannel,
        s.SnapshotDay
),
rfm_scores AS (
    SELECT
        CustomerID,
        CustomerName,
        Country,
        AcquisitionChannel,
        Recency,
        Frequency,
        Monetary,
        NTILE(5) OVER (ORDER BY Recency DESC, CustomerID ASC)  AS R_Score,
        NTILE(5) OVER (ORDER BY Frequency ASC, CustomerID ASC) AS F_Score,
        NTILE(5) OVER (ORDER BY Monetary ASC, CustomerID ASC)  AS M_Score
    FROM rfm_base
)
SELECT
    CustomerID,
    CustomerName,
    Country,
    AcquisitionChannel,
    Recency,
    Frequency,
    Monetary,
    R_Score,
    F_Score,
    M_Score,
    (CAST(R_Score AS TEXT) || CAST(F_Score AS TEXT) || CAST(M_Score AS TEXT)) AS RFM_Code,
    (R_Score + F_Score + M_Score)                       AS RFM_Total,
    CASE
        WHEN R_Score >= 4 AND F_Score >= 4 AND M_Score >= 4 THEN 'Champions'
        WHEN R_Score >= 3 AND F_Score >= 3                  THEN 'Loyal Customers'
        WHEN R_Score >= 4 AND F_Score <= 2                  THEN 'Potential Loyalists'
        WHEN R_Score = 3  AND F_Score <= 2                  THEN 'Needs Attention'
        WHEN R_Score <= 2 AND F_Score >= 3                  THEN 'At Risk'
        ELSE 'Hibernating / One-Time'
    END AS Segment
FROM rfm_scores
ORDER BY
    CustomerID ASC;


-- [QUERY: Q5]
-- Q5: Segment size, customer share %, total revenue, and revenue share %
-- Oracle SQL Note: Window aggregates SUM(...) OVER () are standard ANSI SQL
--   supported identically in SQLite 3.25+ and Oracle 9i+.
WITH snapshot_ref AS (
    SELECT DATE(MAX(InvoiceDay), '+1 day') AS SnapshotDay
    FROM fact_sales
),
rfm_base AS (
    SELECT
        f.CustomerID                                    AS CustomerID,
        CAST(ROUND(julianday(s.SnapshotDay) - julianday(MAX(f.InvoiceDay))) AS INTEGER) AS Recency,
        COUNT(DISTINCT f.InvoiceNo)                     AS Frequency,
        ROUND(SUM(f.LineTotal), 2)                      AS Monetary
    FROM fact_sales f
    CROSS JOIN snapshot_ref s
    GROUP BY f.CustomerID, s.SnapshotDay
),
rfm_scores AS (
    SELECT
        CustomerID,
        Recency,
        Frequency,
        Monetary,
        NTILE(5) OVER (ORDER BY Recency DESC, CustomerID ASC)  AS R_Score,
        NTILE(5) OVER (ORDER BY Frequency ASC, CustomerID ASC) AS F_Score,
        NTILE(5) OVER (ORDER BY Monetary ASC, CustomerID ASC)  AS M_Score
    FROM rfm_base
),
segmented AS (
    SELECT
        CustomerID,
        Recency,
        Frequency,
        Monetary,
        CASE
            WHEN R_Score >= 4 AND F_Score >= 4 AND M_Score >= 4 THEN 'Champions'
            WHEN R_Score >= 3 AND F_Score >= 3                  THEN 'Loyal Customers'
            WHEN R_Score >= 4 AND F_Score <= 2                  THEN 'Potential Loyalists'
            WHEN R_Score = 3  AND F_Score <= 2                  THEN 'Needs Attention'
            WHEN R_Score <= 2 AND F_Score >= 3                  THEN 'At Risk'
            ELSE 'Hibernating / One-Time'
        END AS Segment
    FROM rfm_scores
)
SELECT
    Segment,
    COUNT(*)                                            AS CustomerCount,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)  AS CustomerSharePct,
    ROUND(SUM(Monetary), 2)                             AS TotalRevenue,
    ROUND(100.0 * SUM(Monetary) / SUM(SUM(Monetary)) OVER (), 2) AS RevenueSharePct,
    ROUND(AVG(Recency), 1)                              AS AvgRecencyDays,
    ROUND(AVG(Frequency), 2)                            AS AvgFrequency,
    ROUND(AVG(Monetary), 2)                             AS AvgMonetary
FROM segmented
GROUP BY Segment
ORDER BY TotalRevenue DESC;


-- [QUERY: Q6]
-- Q6: Country/region revenue and segment breakdown using JOIN and GROUP BY
-- Joins segmented customers with dim_customer and fact_sales to analyze
-- geographic revenue concentration across RFM segments.
-- Oracle SQL Note: PARTITION BY Country window sum works identically in Oracle.
WITH snapshot_ref AS (
    SELECT DATE(MAX(InvoiceDay), '+1 day') AS SnapshotDay
    FROM fact_sales
),
rfm_base AS (
    SELECT
        f.CustomerID                                    AS CustomerID,
        CAST(ROUND(julianday(s.SnapshotDay) - julianday(MAX(f.InvoiceDay))) AS INTEGER) AS Recency,
        COUNT(DISTINCT f.InvoiceNo)                     AS Frequency,
        ROUND(SUM(f.LineTotal), 2)                      AS Monetary
    FROM fact_sales f
    CROSS JOIN snapshot_ref s
    GROUP BY f.CustomerID, s.SnapshotDay
),
rfm_scores AS (
    SELECT
        CustomerID,
        Recency,
        Frequency,
        Monetary,
        NTILE(5) OVER (ORDER BY Recency DESC, CustomerID ASC)  AS R_Score,
        NTILE(5) OVER (ORDER BY Frequency ASC, CustomerID ASC) AS F_Score,
        NTILE(5) OVER (ORDER BY Monetary ASC, CustomerID ASC)  AS M_Score
    FROM rfm_base
),
segmented AS (
    SELECT
        CustomerID,
        CASE
            WHEN R_Score >= 4 AND F_Score >= 4 AND M_Score >= 4 THEN 'Champions'
            WHEN R_Score >= 3 AND F_Score >= 3                  THEN 'Loyal Customers'
            WHEN R_Score >= 4 AND F_Score <= 2                  THEN 'Potential Loyalists'
            WHEN R_Score = 3  AND F_Score <= 2                  THEN 'Needs Attention'
            WHEN R_Score <= 2 AND F_Score >= 3                  THEN 'At Risk'
            ELSE 'Hibernating / One-Time'
        END AS Segment
    FROM rfm_scores
)
SELECT
    c.Country                                           AS Country,
    seg.Segment                                         AS Segment,
    COUNT(DISTINCT c.CustomerID)                        AS CustomerCount,
    COUNT(DISTINCT f.InvoiceNo)                         AS TotalOrders,
    ROUND(SUM(f.LineTotal), 2)                          AS TotalRevenue,
    ROUND(
        100.0 * SUM(f.LineTotal) / SUM(SUM(f.LineTotal)) OVER (PARTITION BY c.Country),
        2
    )                                                   AS CountryRevenueSharePct
FROM fact_sales f
JOIN dim_customer c
    ON f.CustomerID = c.CustomerID
JOIN segmented seg
    ON c.CustomerID = seg.CustomerID
GROUP BY
    c.Country,
    seg.Segment
ORDER BY
    c.Country ASC,
    TotalRevenue DESC;


-- [QUERY: Q7]
-- Q7: Repeat-purchase days gap analysis using the LAG() window function
-- Deduplicates fact_sales to invoice grain first, then uses LAG() to compute
-- days elapsed between consecutive purchases per repeat customer.
-- Oracle SQL Note:
--   SQLite: CAST(ROUND(julianday(InvoiceDay) - julianday(PrevOrderDay)) AS INTEGER)
--   Oracle: TRUNC(InvoiceDay) - TRUNC(PrevOrderDay)
WITH customer_orders AS (
    SELECT
        CustomerID,
        InvoiceNo,
        MIN(InvoiceDay)                                 AS OrderDay,
        ROUND(SUM(LineTotal), 2)                        AS OrderValue
    FROM fact_sales
    GROUP BY
        CustomerID,
        InvoiceNo
),
order_gaps AS (
    SELECT
        CustomerID,
        InvoiceNo,
        OrderDay,
        OrderValue,
        LAG(OrderDay) OVER (
            PARTITION BY CustomerID
            ORDER BY OrderDay ASC, InvoiceNo ASC
        )                                               AS PrevOrderDay,
        COUNT(*) OVER (PARTITION BY CustomerID)         AS TotalOrders
    FROM customer_orders
),
gap_metrics AS (
    SELECT
        CustomerID,
        TotalOrders,
        OrderDay,
        PrevOrderDay,
        CAST(ROUND(julianday(OrderDay) - julianday(PrevOrderDay)) AS INTEGER) AS DaysBetweenOrders
    FROM order_gaps
    WHERE PrevOrderDay IS NOT NULL
)
SELECT
    g.CustomerID                                        AS CustomerID,
    c.Country                                           AS Country,
    g.TotalOrders                                       AS TotalOrders,
    COUNT(*)                                            AS RepeatTransitions,
    MIN(g.PrevOrderDay)                                 AS FirstOrderDate,
    MAX(g.OrderDay)                                     AS LastOrderDate,
    ROUND(AVG(g.DaysBetweenOrders), 2)                  AS AvgDaysBetweenOrders,
    MIN(g.DaysBetweenOrders)                            AS MinGapDays,
    MAX(g.DaysBetweenOrders)                            AS MaxGapDays
FROM gap_metrics g
JOIN dim_customer c
    ON g.CustomerID = c.CustomerID
GROUP BY
    g.CustomerID,
    c.Country,
    g.TotalOrders
ORDER BY
    g.TotalOrders DESC,
    AvgDaysBetweenOrders ASC,
    g.CustomerID ASC;
