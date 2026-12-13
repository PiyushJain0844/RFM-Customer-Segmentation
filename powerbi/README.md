# Power BI Workspace Folder

Follow the complete click-by-click setup, star-schema relationship configuration, Okabe-Ito colorblind-safe theme, and 3-page dashboard build steps in [../docs/PowerBI_Guide.md](../docs/PowerBI_Guide.md).

Save the finished Power BI Desktop workbook here as `RFM_Customer_Segmentation.pbix`.

## Quick Reference: Core DAX Measures (`_Measures` Table)
```dax
Total Revenue = SUM(fact_sales[LineTotal])
Total Customers = DISTINCTCOUNT(fact_sales[CustomerID])
Total Orders = DISTINCTCOUNT(fact_sales[InvoiceNo])
AOV = DIVIDE([Total Revenue], [Total Orders], 0)
Avg Recency = AVERAGE(rfm_customers[Recency])
Segment Revenue Share % = DIVIDE([Total Revenue], CALCULATE([Total Revenue], ALL(rfm_customers[Segment])), 0)
Repeat Customer Rate % = DIVIDE(CALCULATE(COUNTROWS(rfm_customers), rfm_customers[Frequency] >= 2), COUNTROWS(rfm_customers), 0)
```
