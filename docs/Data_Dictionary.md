# Data Dictionary — Customer Segmentation using RFM

**Domain:** Retail & E-Commerce  
**Source Directory:** `data/raw/`  
**Generation Seed:** `42` (`src/01_generate_data.py`)  

---

## 1. Inspected Dataset Overview

| Table (`CSV`) | Rows | Columns | Primary / Natural Key | Description |
| :--- | ---: | ---: | :--- | :--- |
| `customers.csv` | 1,200 | 6 | `CustomerID` | Master customer profile and acquisition metadata |
| `products.csv` | 150 | 4 | `StockCode` | Retail SKU product catalog and base catalog price |
| `transactions.csv` | 15,075 | 8 | None (line-item log; contains duplicates) | Raw order & refund line items with injected data-quality issues |

### Injected Data-Quality Summary (`transactions.csv`)
- **Exact duplicate rows:** 310
- **Null `CustomerID` rows:** 472
- **Cancelled/refund invoices (`InvoiceNo` starting with `'C'`):** 458 (all with negative `Quantity`)
- **Zero or negative `UnitPrice` rows (`UnitPrice <= 0`):** 125
- **Valid unique customers:** 1,200 (100% of `customers.csv`)
- **Single-order valid customers:** 216
- **Observation window (`InvoiceDate`):** `2025-11-01 09:05:00` to `2026-10-31 20:21:00`

---

## 2. Schema & Column Dictionary

| table | column | type | description | example/rule |
| :--- | :--- | :--- | :--- | :--- |
| customers | CustomerID | int64 (INTEGER) | Unique numeric identifier assigned to each registered customer | `10001`; unique non-null integer in range `10001`–`11200` |
| customers | CustomerName | string (VARCHAR) | Full name of the customer (synthetic) | `Arjun Clark`; non-null `"First Last"` text string |
| customers | Email | string (VARCHAR) | Customer contact email address derived from name and ID | `arjun.clark.10001@example.com`; lowercase, unique per customer |
| customers | Country | string (VARCHAR) | Primary billing/shipping country of the customer | `India`, `United Kingdom`, `Germany`; one of 10 supported markets |
| customers | SignupDate | date (`YYYY-MM-DD`) | Calendar date when the customer registered an account | `2024-03-26`; range `2024-01-03` to `2026-09-14` |
| customers | AcquisitionChannel | string (VARCHAR) | Marketing attribution channel through which the customer joined | `Referral`, `Paid Social`, `Organic Search`, `Email Marketing`, `Direct` |
| products | StockCode | string (VARCHAR) | Unique Stock Keeping Unit (SKU) identifier for each product | `SKU1001`; pattern `SKU1001`–`SKU1150` |
| products | Description | string (VARCHAR) | Human-readable product title | `Ceramic Coffee Mug Set`; non-null catalog item name |
| products | Category | string (VARCHAR) | Top-level retail merchandise category | `Home & Kitchen`; 6 categories (25 SKUs each) |
| products | UnitPrice | float64 (DECIMAL(10,2)) | Standard catalog selling price per unit in base currency | `17.27`; strictly positive (`6.64` to `58.16`), rounded to 2 decimals |
| transactions | InvoiceNo | string (VARCHAR) | Order or credit-memo invoice number; `'C'` prefix indicates cancellation/refund | `501937` (sale), `C505260` (refund); exclude `'C*'` rows from valid gross purchase RFM |
| transactions | StockCode | string (VARCHAR) | Product SKU identifier referencing `products.StockCode` | `SKU1119`; non-null `SKU1xxx` foreign key to `products.csv` |
| transactions | Description | string (VARCHAR) | Product name recorded on the transaction line item | `Argan Hair Repair Mask`; matches `products.Description` |
| transactions | Quantity | int64 (INTEGER) | Number of units purchased (positive) or returned/cancelled (negative) | `3` (valid), `-5` (refund); range `-10` to `10`; clean rule: `Quantity > 0` |
| transactions | InvoiceDate | datetime (`YYYY-MM-DD HH:MM:SS`) | Timestamp when the invoice/line item was recorded | `2025-12-13 13:22:00`; range `2025-11-01 09:05:00` to `2026-10-31 20:21:00` |
| transactions | UnitPrice | float64 (DECIMAL(10,2)) | Unit price captured on the transaction line item; includes injected `<= 0` errors | `31.44`, `0.00`, `-30.68`; range `-34.63` to `58.16`; clean rule: `UnitPrice > 0` |
| transactions | CustomerID | Int64 (nullable INTEGER) | Customer identifier referencing `customers.CustomerID`; nullable in raw logs | `10796` or blank/NULL (`472` nulls); clean rule: `CustomerID IS NOT NULL` |
| transactions | Country | string (VARCHAR) | Country recorded at order checkout | `United Kingdom`, `India`; 10 supported retail countries |

---

## 3. Sample 5 Rows Inspected per CSV

### `customers.csv` (1,200 × 6)
| CustomerID | CustomerName | Email | Country | SignupDate | AcquisitionChannel |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 10001 | Arjun Clark | arjun.clark.10001@example.com | India | 2024-03-26 | Referral |
| 10002 | Charlotte Kapoor | charlotte.kapoor.10002@example.com | Singapore | 2024-04-03 | Referral |
| 10003 | Amelia Clark | amelia.clark.10003@example.com | United Kingdom | 2025-05-09 | Paid Social |
| 10004 | Meera Gupta | meera.gupta.10004@example.com | France | 2026-07-05 | Referral |
| 10005 | Logan Miller | logan.miller.10005@example.com | United Kingdom | 2026-05-28 | Paid Social |

### `products.csv` (150 × 4)
| StockCode | Description | Category | UnitPrice |
| :--- | :--- | :--- | ---: |
| SKU1001 | Ceramic Coffee Mug Set | Home & Kitchen | 17.27 |
| SKU1002 | Stainless Steel Water Bottle | Home & Kitchen | 28.90 |
| SKU1003 | Bamboo Cutting Board | Home & Kitchen | 20.25 |
| SKU1004 | Glass Spice Jar Pack | Home & Kitchen | 20.60 |
| SKU1005 | Non-Stick Frying Pan | Home & Kitchen | 55.12 |

### `transactions.csv` (15,075 × 8)
| InvoiceNo | StockCode | Description | Quantity | InvoiceDate | UnitPrice | CustomerID | Country |
| :--- | :--- | :--- | ---: | :--- | ---: | ---: | :--- |
| 501937 | SKU1119 | Argan Hair Repair Mask | 3 | 2025-12-13 13:22:00 | 31.44 | 10796 | United Kingdom |
| 500942 | SKU1035 | Mechanical Keycap Puller Kit | 3 | 2026-10-21 19:49:00 | 9.67 | 10789 | India |
| 501899 | SKU1034 | Webcam Privacy Cover Pack | 1 | 2026-06-20 08:10:00 | 9.75 | 10574 | United Kingdom |
| 502357 | SKU1012 | Insulated Lunch Box | 3 | 2025-12-08 12:02:00 | 24.10 | 10821 | India |
| 501623 | SKU1006 | Cotton Kitchen Towel Set | 7 | 2026-10-12 14:57:00 | 19.26 | 11136 | United Kingdom |
