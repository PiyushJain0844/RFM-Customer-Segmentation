"""Clean raw retail CSVs and export star-schema tables to data/clean/.

Reads:
- data/raw/customers.csv
- data/raw/products.csv
- data/raw/transactions.csv

Outputs:
- data/clean/dim_customer.csv
- data/clean/dim_product.csv
- data/clean/dim_date.csv
- data/clean/fact_sales.csv
- data/clean/data_quality_log.csv
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"


def build_dim_customer(customers_raw: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Standardize and validate the customer dimension table."""
    df = customers_raw.copy()
    initial_rows = len(df)

    df = df.drop_duplicates(subset=["CustomerID"], keep="first")
    df = df[df["CustomerID"].notna()].copy()
    df["CustomerID"] = df["CustomerID"].astype("int64")

    for col in ["CustomerName", "Email", "Country", "AcquisitionChannel"]:
        df[col] = df[col].astype(str).str.strip()
    df["Email"] = df["Email"].str.lower()

    parsed_signup = pd.to_datetime(df["SignupDate"], errors="coerce")
    df = df[parsed_signup.notna()].copy()
    df["SignupDate"] = parsed_signup.loc[df.index].dt.strftime("%Y-%m-%d")

    df = df.sort_values("CustomerID").reset_index(drop=True)
    cols = [
        "CustomerID",
        "CustomerName",
        "Email",
        "Country",
        "SignupDate",
        "AcquisitionChannel",
    ]
    rows_removed = initial_rows - len(df)
    return df[cols], rows_removed


def build_dim_product(products_raw: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Standardize and validate the product dimension table."""
    df = products_raw.copy()
    initial_rows = len(df)

    df = df.drop_duplicates(subset=["StockCode"], keep="first")
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df["Description"] = df["Description"].astype(str).str.strip()
    df["Category"] = df["Category"].astype(str).str.strip()
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce").round(2)

    df = df[df["StockCode"].ne("") & df["UnitPrice"].notna() & (df["UnitPrice"] > 0)].copy()
    df = df.sort_values("StockCode").reset_index(drop=True)
    rows_removed = initial_rows - len(df)
    return df[["StockCode", "Description", "Category", "UnitPrice"]], rows_removed


def build_dim_date(fact_dates: pd.Series) -> pd.DataFrame:
    """Build a continuous daily calendar dimension covering all sales dates."""
    min_day = fact_dates.min().normalize()
    max_day = fact_dates.max().normalize()
    all_days = pd.date_range(start=min_day, end=max_day, freq="D")

    dim_date = pd.DataFrame({"_dt": all_days})
    dim_date["DateKey"] = dim_date["_dt"].dt.strftime("%Y%m%d").astype("int64")
    dim_date["Date"] = dim_date["_dt"].dt.strftime("%Y-%m-%d")
    dim_date["Year"] = dim_date["_dt"].dt.year.astype("int64")
    dim_date["Quarter"] = dim_date["_dt"].dt.quarter.astype("int64")
    dim_date["YearQuarter"] = (
        dim_date["Year"].astype(str) + "-Q" + dim_date["Quarter"].astype(str)
    )
    dim_date["Month"] = dim_date["_dt"].dt.month.astype("int64")
    dim_date["MonthName"] = dim_date["_dt"].dt.month_name()
    dim_date["YearMonth"] = dim_date["_dt"].dt.strftime("%Y-%m")
    dim_date["Day"] = dim_date["_dt"].dt.day.astype("int64")
    dim_date["DayOfWeek"] = (dim_date["_dt"].dt.dayofweek + 1).astype("int64")
    dim_date["DayName"] = dim_date["_dt"].dt.day_name()
    dim_date["IsWeekend"] = dim_date["_dt"].dt.dayofweek.isin([5, 6]).astype("int64")

    return dim_date.drop(columns=["_dt"]).reset_index(drop=True)


def clean_transactions(
    tx_raw: pd.DataFrame,
    dim_customer: pd.DataFrame,
    dim_product: pd.DataFrame,
) -> tuple[pd.DataFrame, list[dict], dict]:
    """Apply sequential cleaning rules to raw transactions with full audit logging."""
    quality_log: list[dict] = []
    df = tx_raw.copy()
    raw_count = len(df)

    # 1. Exact duplicate rows
    df_dedup = df.drop_duplicates(keep="first").copy()
    n_dups = len(df) - len(df_dedup)
    quality_log.append(
        {
            "issue": "Exact duplicate rows",
            "rule_applied": "Drop exact duplicate rows across all columns (keep='first')",
            "rows_affected": int(n_dups),
        }
    )
    df = df_dedup

    # 2. Null CustomerID rows
    null_cust_mask = df["CustomerID"].isna()
    n_null_cust = int(null_cust_mask.sum())
    quality_log.append(
        {
            "issue": "Null CustomerID",
            "rule_applied": "Drop rows where CustomerID is null/missing",
            "rows_affected": n_null_cust,
        }
    )
    df = df[~null_cust_mask].copy()
    df["CustomerID"] = df["CustomerID"].astype("int64")

    # 3. Cancelled invoices ('C' prefix) and Quantity <= 0 (log refund totals first)
    df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
    cancel_mask = df["InvoiceNo"].str.upper().str.startswith("C") | (df["Quantity"] <= 0)
    refunds_df = df[cancel_mask].copy()
    refund_invoices = int(refunds_df["InvoiceNo"].nunique())
    refund_units = int(refunds_df["Quantity"].sum())
    refund_amount = round(float((refunds_df["Quantity"] * refunds_df["UnitPrice"]).sum()), 2)

    n_cancels = int(cancel_mask.sum())
    quality_log.append(
        {
            "issue": "Cancelled invoices ('C') and Quantity <= 0",
            "rule_applied": (
                "Exclude rows with InvoiceNo starting with 'C' or Quantity <= 0 "
                f"(Logged refunds: {refund_invoices} invoices, {refund_units} units, "
                f"total value {refund_amount:.2f})"
            ),
            "rows_affected": n_cancels,
        }
    )
    df = df[~cancel_mask].copy()

    # 4. UnitPrice <= 0 anomalies
    bad_price_mask = df["UnitPrice"].isna() | (df["UnitPrice"] <= 0)
    n_zero_price = int((df["UnitPrice"] == 0).sum())
    n_neg_price = int((df["UnitPrice"] < 0).sum())
    n_bad_price = int(bad_price_mask.sum())
    quality_log.append(
        {
            "issue": "Non-positive UnitPrice (<= 0)",
            "rule_applied": (
                f"Drop rows where UnitPrice <= 0 or null "
                f"({n_zero_price} zero-price, {n_neg_price} negative-price)"
            ),
            "rows_affected": n_bad_price,
        }
    )
    df = df[~bad_price_mask].copy()

    # 5. Date standardization
    parsed_dt = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    bad_date_mask = parsed_dt.isna()
    n_bad_dates = int(bad_date_mask.sum())
    quality_log.append(
        {
            "issue": "Invalid InvoiceDate",
            "rule_applied": "Parse InvoiceDate to YYYY-MM-DD HH:MM:SS and drop unparseable dates",
            "rows_affected": n_bad_dates,
        }
    )
    df = df[~bad_date_mask].copy()
    parsed_dt = parsed_dt.loc[df.index]

    # 6. Foreign key validation against dim_customer & dim_product
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    df["Country"] = df["Country"].astype(str).str.strip()

    bad_cust_fk = ~df["CustomerID"].isin(dim_customer["CustomerID"])
    n_bad_cust_fk = int(bad_cust_fk.sum())
    quality_log.append(
        {
            "issue": "Orphan CustomerID foreign key",
            "rule_applied": "Drop rows whose CustomerID is absent from dim_customer.csv",
            "rows_affected": n_bad_cust_fk,
        }
    )
    df = df[~bad_cust_fk].copy()
    parsed_dt = parsed_dt.loc[df.index]

    bad_prod_fk = ~df["StockCode"].isin(dim_product["StockCode"])
    n_bad_prod_fk = int(bad_prod_fk.sum())
    quality_log.append(
        {
            "issue": "Orphan StockCode foreign key",
            "rule_applied": "Drop rows whose StockCode is absent from dim_product.csv",
            "rows_affected": n_bad_prod_fk,
        }
    )
    df = df[~bad_prod_fk].copy()
    parsed_dt = parsed_dt.loc[df.index]

    # Standardize columns and compute LineTotal
    df["DateKey"] = parsed_dt.dt.strftime("%Y%m%d").astype("int64")
    df["InvoiceDate"] = parsed_dt.dt.strftime("%Y-%m-%d %H:%M:%S")
    df["InvoiceDay"] = parsed_dt.dt.strftime("%Y-%m-%d")
    df["Quantity"] = df["Quantity"].astype("int64")
    df["UnitPrice"] = df["UnitPrice"].astype("float64").round(2)
    df["LineTotal"] = (df["Quantity"] * df["UnitPrice"]).round(2)

    df = df.sort_values(["InvoiceDate", "InvoiceNo", "StockCode"]).reset_index(drop=True)
    df.insert(0, "SalesKey", range(1, len(df) + 1))

    fact_cols = [
        "SalesKey",
        "InvoiceNo",
        "DateKey",
        "InvoiceDate",
        "InvoiceDay",
        "CustomerID",
        "StockCode",
        "Country",
        "Quantity",
        "UnitPrice",
        "LineTotal",
    ]

    refund_stats = {
        "raw_rows": raw_count,
        "clean_rows": len(df),
        "refund_rows": n_cancels,
        "refund_invoices": refund_invoices,
        "refund_units": refund_units,
        "refund_amount": refund_amount,
    }
    return df[fact_cols], quality_log, refund_stats


def verify_clean_outputs(
    dim_customer: pd.DataFrame,
    dim_product: pd.DataFrame,
    dim_date: pd.DataFrame,
    fact_sales: pd.DataFrame,
    quality_log_df: pd.DataFrame,
    raw_tx_count: int,
) -> None:
    """Assert zero nulls, valid ranges, FK integrity, and exact row reconciliation."""
    tables = {
        "dim_customer": dim_customer,
        "dim_product": dim_product,
        "dim_date": dim_date,
        "fact_sales": fact_sales,
    }
    for name, table in tables.items():
        null_cnt = int(table.isna().sum().sum())
        assert null_cnt == 0, f"{name} contains {null_cnt} null values!"

    assert dim_customer["CustomerID"].is_unique, "dim_customer CustomerID not unique!"
    assert dim_product["StockCode"].is_unique, "dim_product StockCode not unique!"
    assert dim_date["DateKey"].is_unique, "dim_date DateKey not unique!"

    assert (dim_product["UnitPrice"] > 0).all(), "dim_product has UnitPrice <= 0!"
    assert (~fact_sales["InvoiceNo"].str.upper().str.startswith("C")).all(), "Cancelled invoice leaked!"
    assert (fact_sales["Quantity"] > 0).all(), "fact_sales has Quantity <= 0!"
    assert (fact_sales["UnitPrice"] > 0).all(), "fact_sales has UnitPrice <= 0!"
    assert (fact_sales["LineTotal"] > 0).all(), "fact_sales has LineTotal <= 0!"

    fact_biz_cols = ["InvoiceNo", "StockCode", "Quantity", "InvoiceDate", "UnitPrice", "CustomerID", "Country"]
    assert int(fact_sales.duplicated(subset=fact_biz_cols).sum()) == 0, "Duplicate rows remain in fact_sales!"

    assert fact_sales["CustomerID"].isin(dim_customer["CustomerID"]).all(), "CustomerID FK violation!"
    assert fact_sales["StockCode"].isin(dim_product["StockCode"]).all(), "StockCode FK violation!"
    assert fact_sales["DateKey"].isin(dim_date["DateKey"]).all(), "DateKey FK violation!"

    tx_dropped = int(
        quality_log_df.loc[
            ~quality_log_df["issue"].str.startswith("Dimension"), "rows_affected"
        ].sum()
    )
    assert raw_tx_count - tx_dropped == len(fact_sales), (
        f"Row reconciliation mismatch: {raw_tx_count} - {tx_dropped} != {len(fact_sales)}"
    )


def main() -> None:
    """Run the full data cleaning pipeline and verify star-schema outputs."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    customers_raw = pd.read_csv(RAW_DIR / "customers.csv", dtype={"CustomerID": "Int64"})
    products_raw = pd.read_csv(RAW_DIR / "products.csv")
    transactions_raw = pd.read_csv(RAW_DIR / "transactions.csv", dtype={"CustomerID": "Int64"})

    dim_customer, cust_dropped = build_dim_customer(customers_raw)
    dim_product, prod_dropped = build_dim_product(products_raw)

    fact_sales, quality_log, refund_stats = clean_transactions(
        transactions_raw, dim_customer, dim_product
    )
    quality_log.append(
        {
            "issue": "Dimension hygiene (dim_customer & dim_product)",
            "rule_applied": "Deduplicate PKs, standardize SignupDate/emails, enforce UnitPrice > 0",
            "rows_affected": int(cust_dropped + prod_dropped),
        }
    )

    dim_date = build_dim_date(pd.to_datetime(fact_sales["InvoiceDate"]))
    quality_log_df = pd.DataFrame(quality_log, columns=["issue", "rule_applied", "rows_affected"])

    verify_clean_outputs(
        dim_customer=dim_customer,
        dim_product=dim_product,
        dim_date=dim_date,
        fact_sales=fact_sales,
        quality_log_df=quality_log_df,
        raw_tx_count=len(transactions_raw),
    )

    dim_customer.to_csv(CLEAN_DIR / "dim_customer.csv", index=False)
    dim_product.to_csv(CLEAN_DIR / "dim_product.csv", index=False)
    dim_date.to_csv(CLEAN_DIR / "dim_date.csv", index=False)
    fact_sales.to_csv(CLEAN_DIR / "fact_sales.csv", index=False)
    quality_log_df.to_csv(CLEAN_DIR / "data_quality_log.csv", index=False)

    print("=== Data Cleaning & Star Schema Export Complete ===")
    print(f"Raw customers.csv    : {len(customers_raw):,} -> dim_customer.csv : {len(dim_customer):,}")
    print(f"Raw products.csv     : {len(products_raw):,} -> dim_product.csv  : {len(dim_product):,}")
    print(f"Raw transactions.csv : {len(transactions_raw):,} -> fact_sales.csv   : {len(fact_sales):,}")
    print(f"Generated calendar   : dim_date.csv     : {len(dim_date):,} days")
    print("\n--- Logged Refund Totals (Prior to Removal) ---")
    print(
        f"Cancelled/return rows: {refund_stats['refund_rows']:,} | "
        f"Distinct invoices: {refund_stats['refund_invoices']:,} | "
        f"Returned units: {refund_stats['refund_units']:,} | "
        f"Total refund value: {refund_stats['refund_amount']:,.2f}"
    )
    print("\n--- Data Quality Log (data/clean/data_quality_log.csv) ---")
    print(quality_log_df.to_string(index=False))
    print("\n--- Post-Clean Integrity Verification ---")
    print(
        f"Null values across all 4 clean tables : 0\n"
        f"Fact sales Quantity range             : {fact_sales['Quantity'].min()} to {fact_sales['Quantity'].max()}\n"
        f"Fact sales UnitPrice range            : {fact_sales['UnitPrice'].min():.2f} to {fact_sales['UnitPrice'].max():.2f}\n"
        f"Fact sales LineTotal range            : {fact_sales['LineTotal'].min():.2f} to {fact_sales['LineTotal'].max():.2f}\n"
        f"Fact sales Date range                 : {fact_sales['InvoiceDate'].min()} to {fact_sales['InvoiceDate'].max()}\n"
        f"Valid distinct customers in fact      : {fact_sales['CustomerID'].nunique():,} / {len(dim_customer):,}\n"
        f"Total clean net revenue               : {fact_sales['LineTotal'].sum():,.2f}\n"
        f"Reconciliation check                  : PASSED ({len(transactions_raw):,} - "
        f"{len(transactions_raw) - len(fact_sales):,} = {len(fact_sales):,})"
    )


if __name__ == "__main__":
    main()
