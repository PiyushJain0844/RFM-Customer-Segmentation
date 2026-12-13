# Power BI Desktop Implementation Guide
## Customer Segmentation using RFM

**Target Inputs:** `data/clean/*.csv` (`dim_customer.csv`, `dim_product.csv`, `dim_date.csv`, `fact_sales.csv`, `rfm_customers.csv`)  
**Benchmark Reconciliation Source:** [kpis.json](file:///c:/Users/HP/OneDrive/Desktop/RFM%20-%20Customer%20Segmentation/reports/kpis.json)  
**Design Standard:** 3-Page Star-Schema Report with Colorblind-Safe Palette (Okabe-Ito)

---

## Step 1: Import Cleaned CSV Datasets into Power BI Desktop

1. Launch **Power BI Desktop** and select **Blank report**.
2. On the **Home** ribbon, click **Get data → Text/CSV**.
3. Import each of the following 5 files from `data/clean/`:
   - `dim_customer.csv`
   - `dim_product.csv`
   - `dim_date.csv`
   - `fact_sales.csv`
   - `rfm_customers.csv`
4. In the CSV preview dialog for each file, verify **File Origin** = `65001: Unicode (UTF-8)` and **Delimiter** = `Comma`, then click **Transform Data** (instead of Load) to verify data types in Power Query Editor.
5. In **Power Query Editor**, verify for every table that **Use First Row as Headers** was applied and confirm column types:
   - `dim_customer`: `CustomerID` = Whole Number, `SignupDate` = Date, text fields = Text.
   - `dim_product`: `StockCode`, `Description`, `Category` = Text; `UnitPrice` = Decimal Number (or Fixed Decimal Number).
   - `dim_date`: `DateKey`, `Year`, `Quarter`, `Month`, `Day`, `DayOfWeek`, `IsWeekend` = Whole Number; `Date` = Date.
   - `fact_sales`: `SalesKey`, `DateKey`, `CustomerID`, `Quantity` = Whole Number; `InvoiceDate` = Date/Time; `InvoiceDay` = Date; `UnitPrice`, `LineTotal` = Decimal Number; `InvoiceNo`, `StockCode`, `Country` = Text.
   - `rfm_customers`: `CustomerID`, `Recency`, `Frequency`, `LineItems`, `TotalUnits`, `IsRepeatCustomer`, `R_Score`, `F_Score`, `M_Score`, `RFM_Total`, `SegmentOrder` = Whole Number; `RFM_Code` = **Text** (keep as Text so `"111"`–`"555"` never loses formatting); `Monetary`, `AvgOrderValue` = Decimal Number; `FirstPurchaseDate`, `LastPurchaseDate`, `SnapshotDay` = Date.
6. Click **Close & Apply** on the Power Query Home ribbon.

---

## Step 2: Configure Star-Schema Relationships (Model View)

1. Click the **Model view** icon on the left navigation rail.
2. Delete any auto-detected relationships that point directly between `fact_sales` and `rfm_customers` or use the wrong direction.
3. Drag and drop keys to create the following **4 clean relationships**:

| From Table (Dimension / Lookup) | Column | To Table (Fact / Bridge) | Column | Cardinality | Cross-Filter Direction |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `dim_customer` | `CustomerID` | `fact_sales` | `CustomerID` | `One to many (1:*)` | `Single` (`dim_customer` filters `fact_sales`) |
| `dim_product` | `StockCode` | `fact_sales` | `StockCode` | `One to many (1:*)` | `Single` (`dim_product` filters `fact_sales`) |
| `dim_date` | `DateKey` | `fact_sales` | `DateKey` | `One to many (1:*)` | `Single` (`dim_date` filters `fact_sales`) |
| `dim_customer` | `CustomerID` | `rfm_customers` | `CustomerID` | `One to one (1:1)` | `Both` (or `rfm_customers` → `dim_customer`) |

> **Why `1:1 (Both)` between `dim_customer` and `rfm_customers`?**  
> Setting `dim_customer` ↔ `rfm_customers` to `1:1` allows slicers on `rfm_customers[Segment]` or `rfm_customers[R_Score]` to filter `dim_customer` and flow cleanly down to `fact_sales` without introducing ambiguous paths. *(Tip: Right-click `fact_sales[DateKey]`, `fact_sales[CustomerID]`, `fact_sales[StockCode]`, and `fact_sales[SalesKey]` → **Hide in report view** so report authors always slice using dimensions.)*

---

## Step 3: Mark `dim_date` as a Date Table & Set Chronological Sorting

1. Switch to **Table view** (left rail) and select `dim_date`.
2. On the **Table tools** ribbon, click **Mark as date table → Mark as date table**.
3. In the dialog, choose **Date column:** `Date` (`YYYY-MM-DD`) and click **OK**.
4. Configure chronological sort order (so months don't sort alphabetically A–Z):
   - Select column `dim_date[MonthName]` → **Column tools → Sort by column → `Month`**.
   - Select column `dim_date[DayName]` → **Column tools → Sort by column → `DayOfWeek`**.
   - Select `rfm_customers[Segment]` in `rfm_customers` → **Column tools → Sort by column → `SegmentOrder`**.

---

## Step 4: Create Dedicated `_Measures` Table & DAX Measures

1. On the **Home** ribbon, click **Enter data**, name the table `_Measures`, and click **Load**.
2. Right-click `_Measures` → **New measure** for each of the 7 core measures below (then hide `Column1` in `_Measures` so Power BI promotes `_Measures` as a pure Measure Group):

| Measure Name | DAX Formula | Format | 1-Line Explanation |
| :--- | :--- | :--- | :--- |
| **Total Revenue** | `Total Revenue = SUM(fact_sales[LineTotal])` | Currency (`$#,##0.00`) | Sums net positive transaction line totals across the active filter context. |
| **Total Customers** | `Total Customers = DISTINCTCOUNT(fact_sales[CustomerID])` | Whole Number (`#,##0`) | Counts unique transacting customers present in the current filtered sales view. |
| **Total Orders** | `Total Orders = DISTINCTCOUNT(fact_sales[InvoiceNo])` | Whole Number (`#,##0`) | Counts distinct non-cancelled invoice numbers in the current filter context. |
| **AOV** | `AOV = DIVIDE([Total Revenue], [Total Orders], 0)` | Currency (`$#,##0.00`) | Calculates Average Order Value safely by dividing total revenue by distinct orders. |
| **Avg Recency** | `Avg Recency = AVERAGE(rfm_customers[Recency])` | Decimal (`#,##0.00`) | Computes the mean days since last purchase across customers in the selected segment or region. |
| **Segment Revenue Share %** | `Segment Revenue Share % = DIVIDE([Total Revenue], CALCULATE([Total Revenue], ALL(rfm_customers[Segment])), 0)` | Percentage (`0.00%`) | Divides a segment's revenue by all-segment revenue (preserving date/country slicers) to highlight Pareto share. |
| **Repeat Customer Rate %** | `Repeat Customer Rate % = DIVIDE(CALCULATE(COUNTROWS(rfm_customers), rfm_customers[Frequency] >= 2), COUNTROWS(rfm_customers), 0)` | Percentage (`0.00%`) | Measures the share of customers in scope who have placed 2 or more distinct orders. |

### Baseline Reconciliation Check (Unfiltered All-Data Totals)
Verify your KPI cards match [kpis.json](file:///c:/Users/HP/OneDrive/Desktop/RFM%20-%20Customer%20Segmentation/reports/kpis.json) exactly before styling visuals:
- `Total Revenue` = **$1,344,526.56**
- `Total Customers` = **1,200**
- `Total Orders` = **4,969**
- `AOV` = **$270.58**
- `Avg Recency` = **100.99 days**
- `Repeat Customer Rate %` = **82.00%**
- Champions `Segment Revenue Share %` = **68.21%**

---

## Step 5: Build the 3-Page Colorblind-Safe Dashboard

### Colorblind-Safe Palette (Okabe-Ito Standard)
Avoid Red/Green combinations. Configure **View → Themes → Customize current theme** with these hex codes:
- **Champions:** `#0072B2` (Deep Blue)
- **Loyal Customers:** `#56B4E9` (Sky Blue)
- **Potential Loyalists:** `#009E73` (Bluish Green / Teal)
- **Needs Attention:** `#E69F00` (Amber / Orange)
- **At Risk:** `#D55E00` (Vermilion)
- **Hibernating / One-Time:** `#7F7F7F` (Neutral Slate Gray)
- **Accent Highlight:** `#CC79A7` (Muted Purple)

---

### Page 1: Executive Overview
**Purpose:** C-level snapshot of revenue scale, temporal trajectory, and segment mix.
1. **Top KPI Strip (6 Multi-Row / New Card visuals):**
   - `[Total Revenue]`, `[Total Customers]`, `[Total Orders]`, `[AOV]`, `[Avg Recency]`, `[Repeat Customer Rate %]`.
2. **Left Slicer Pane (Vertical Slicers):**
   - `dim_date[YearQuarter]` (Dropdown / Tile)
   - `dim_customer[Country]` (Dropdown with Search enabled)
   - `dim_customer[AcquisitionChannel]` (Dropdown)
3. **Center-Left Visual — Line and Clustered Column Chart:**
   - **X-axis:** `dim_date[YearMonth]` (sorted ascending)
   - **Column Y-axis:** `[Total Revenue]` (`#0072B2`)
   - **Line Y-axis:** `[Total Orders]` (`#D55E00`)
   - **Title:** `Monthly Net Revenue & Order Volume Trend`
4. **Center-Right Visual — Clustered Bar Chart:**
   - **Y-axis:** `rfm_customers[Segment]` (sorted by `SegmentOrder` or `[Total Revenue]` descending)
   - **X-axis:** `[Segment Revenue Share %]` and Customer Share % (create helper `Segment Customer Share % = DIVIDE(COUNTROWS(rfm_customers), CALCULATE(COUNTROWS(rfm_customers), ALL(rfm_customers[Segment])), 0)`)
   - **Title:** `Customer Share % vs. Revenue Share % by RFM Segment`
5. **Bottom Visual — Clustered Column Chart:**
   - **X-axis:** `dim_product[Category]`
   - **Y-axis:** `[Total Revenue]`

---

### Page 2: Segment Pareto & Geography
**Purpose:** Expose revenue concentration (Pareto effect) and regional performance across segments.
1. **Top-Left Visual — Treemap:**
   - **Category:** `rfm_customers[Segment]`
   - **Values:** `[Total Revenue]`
   - **Tooltips:** `[Total Customers]`, `[Segment Revenue Share %]`, `[Avg Recency]`
   - **Data Labels:** On (Category + Data Value + % of total)
2. **Top-Right Visual — Scatter Chart (Behavioral RFM Map):**
   - **Details / Legend:** `rfm_customers[Segment]`
   - **X-axis:** `Average of rfm_customers[Recency]` (invert or note lower = better)
   - **Y-axis:** `Average of rfm_customers[Frequency]`
   - **Size:** `[Total Revenue]`
   - **Title:** `Segment Behavioral Map: Recency vs. Frequency (Sized by Revenue)`
3. **Bottom-Left Visual — 100% Stacked Bar Chart (or Clustered Bar):**
   - **Y-axis:** `dim_customer[Country]` (Top 10 filter by `[Total Revenue]`)
   - **X-axis:** `[Total Revenue]`
   - **Legend:** `rfm_customers[Segment]`
   - **Title:** `Geographic Revenue Breakdown by RFM Segment`
4. **Bottom-Right Visual — Matrix:**
   - **Rows:** `rfm_customers[Segment]`
   - **Values:** `[Total Customers]`, `[Total Revenue]`, `[Segment Revenue Share %]`, `[Avg Recency]`, `Average of rfm_customers[Frequency]`, `[AOV]`

---

### Page 3: Customer Drill-Through & Retention Playbook
**Purpose:** Actionable CRM target list enabling marketers to drill into any segment or single-order cohort.
1. **Configure Drill-Through:**
   - On Page 3 **Visualizations pane → Drill through**, drag `rfm_customers[Segment]` and `dim_customer[Country]` into the **Add drill-through fields here** well. Power BI automatically inserts a **Back** button at the top-left.
2. **Top Slicers:**
   - `rfm_customers[Segment]` (Horizontal tile slicer)
   - `rfm_customers[IsRepeatCustomer]` (Rename display or use `IF(rfm_customers[Frequency]=1, "Single-Order (F=1)", "Repeat (F>=2)")` calculated column)
   - `rfm_customers[Recency]` (Between slider, e.g., isolate `<= 90` days convertible one-time buyers)
3. **Left Visual — Single-Order vs. Repeat Buyer Donut/Bar Comparison:**
   - **Legend / Axis:** `Buyer Type` (`Single-Order` vs. `Repeat`)
   - **Values:** `[Total Customers]` and `[Total Revenue]`
4. **Main Visual — Customer Action Table (Exportable to CRM):**
   - **Columns:** `rfm_customers[CustomerID]`, `dim_customer[CustomerName]`, `dim_customer[Email]`, `dim_customer[Country]`, `rfm_customers[LastPurchaseDate]`, `rfm_customers[Recency]`, `rfm_customers[Frequency]`, `rfm_customers[Monetary]`, `rfm_customers[RFM_Code]`, `rfm_customers[Segment]`, plus a calculated column `RetentionPlay`:
     ```dax
     RetentionPlay =
     SWITCH(
         rfm_customers[Segment],
         "Champions", "VIP Early Access & Referral Rewards",
         "Loyal Customers", "Category Cross-Sell & Bundle Upsell",
         "Potential Loyalists", "2nd-Order Onboarding Offer (21-Day Trigger)",
         "Needs Attention", "Targeted Reminder + Limited-Time Incentive",
         "At Risk", "Urgent Win-Back Campaign (15% Comeback Code)",
         "Hibernating / One-Time", "Low-Cost Automated Re-Engagement / Suppress Paid Ads"
     )
     ```
5. **Conditional Formatting on Action Table:**
   - Select `rfm_customers[Monetary]` → **Cell elements → Data bars** (`#0072B2`).
   - Select `rfm_customers[Recency]` → **Cell elements → Background color** (Gradient: `#EBF5FB` low days → `#FADBD8` high days).

---

## Step 6: Save & Publish Checklist
- Save workbook as `powerbi/RFM_Customer_Segmentation.pbix`.
- Confirm all 3 pages filter cleanly via cross-highlighting and drill-through from Page 1/2 → Page 3.
- Verify **Model view** shows zero active many-to-many or circular relationships and all measures reconcile to `reports/kpis.json`.
