"""Automated validation test suite for the RFM Customer Segmentation pipeline.

Can be executed via:
    pytest -v tests/test_pipeline.py
or directly:
    python tests/test_pipeline.py

Outputs PASS/FAIL per test case to stdout and writes reports/test_results.csv.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORTS_DIR = PROJECT_ROOT / "reports"
DB_PATH = REPORTS_DIR / "rfm_project.db"
TEST_RESULTS_PATH = REPORTS_DIR / "test_results.csv"


def _load_clean_tables() -> dict[str, pd.DataFrame]:
    return {
        "dim_customer": pd.read_csv(CLEAN_DIR / "dim_customer.csv"),
        "dim_product": pd.read_csv(CLEAN_DIR / "dim_product.csv"),
        "dim_date": pd.read_csv(CLEAN_DIR / "dim_date.csv"),
        "fact_sales": pd.read_csv(CLEAN_DIR / "fact_sales.csv"),
        "rfm_customers": pd.read_csv(CLEAN_DIR / "rfm_customers.csv", dtype={"RFM_Code": str}),
        "data_quality_log": pd.read_csv(CLEAN_DIR / "data_quality_log.csv"),
    }


def test_01_zero_duplicate_customer_ids() -> None:
    """Verify zero duplicate CustomerIDs in data/clean/rfm_customers.csv."""
    rfm = pd.read_csv(CLEAN_DIR / "rfm_customers.csv")
    dup_count = int(rfm["CustomerID"].duplicated().sum())
    assert dup_count == 0, f"Found {dup_count} duplicate CustomerID(s) in rfm_customers.csv"


def test_02_zero_missing_required_fields() -> None:
    """Verify zero missing/null values across all data/clean/ tables."""
    tables = _load_clean_tables()
    null_summary = {name: int(df.isna().sum().sum()) for name, df in tables.items()}
    bad = {k: v for k, v in null_summary.items() if v > 0}
    assert not bad, f"Missing/null values found in clean tables: {bad}"


def test_03_valid_value_ranges() -> None:
    """Verify valid RFM metric ranges, 1..5 scores, and positive fact_sales measures."""
    rfm = pd.read_csv(CLEAN_DIR / "rfm_customers.csv")
    fact = pd.read_csv(CLEAN_DIR / "fact_sales.csv")

    assert (rfm["Recency"] >= 0).all(), "Recency < 0 found!"
    assert (rfm["Frequency"] >= 1).all(), "Frequency < 1 found!"
    assert (rfm["Monetary"] > 0).all(), "Monetary <= 0 found!"
    for score_col in ["R_Score", "F_Score", "M_Score"]:
        assert rfm[score_col].between(1, 5).all(), f"{score_col} out of 1..5 range!"
        assert (rfm[score_col] % 1 == 0).all(), f"{score_col} contains non-integer values!"

    assert (fact["Quantity"] > 0).all(), "fact_sales Quantity <= 0 found!"
    assert (fact["UnitPrice"] > 0).all(), "fact_sales UnitPrice <= 0 found!"
    assert (fact["LineTotal"] > 0).all(), "fact_sales LineTotal <= 0 found!"
    assert (~fact["InvoiceNo"].astype(str).str.upper().str.startswith("C")).all(), (
        "Cancelled 'C' invoice found in fact_sales!"
    )


def test_04_python_vs_sql_total_revenue_parity() -> None:
    """Verify Python total revenue matches SQL total revenue within 0.1%."""
    rfm = pd.read_csv(CLEAN_DIR / "rfm_customers.csv")
    sql_q5 = pd.read_csv(REPORTS_DIR / "sql_q5.csv")

    py_total = float(rfm["Monetary"].sum())
    sql_csv_total = float(sql_q5["TotalRevenue"].sum())
    with sqlite3.connect(DB_PATH) as conn:
        sql_db_total = float(conn.execute("SELECT SUM(LineTotal) FROM fact_sales").fetchone()[0])

    rel_diff_csv = abs(py_total - sql_csv_total) / sql_csv_total
    rel_diff_db = abs(py_total - sql_db_total) / sql_db_total
    assert rel_diff_csv <= 0.001, f"Python vs sql_q5 diff {rel_diff_csv:.6f} exceeds 0.1%"
    assert rel_diff_db <= 0.001, f"Python vs SQLite DB diff {rel_diff_db:.6f} exceeds 0.1%"


def test_05_segment_coverage_and_count() -> None:
    """Verify every customer belongs to 1 of >= 4 non-empty RFM segments."""
    rfm = pd.read_csv(CLEAN_DIR / "rfm_customers.csv")
    dim_cust = pd.read_csv(CLEAN_DIR / "dim_customer.csv")

    assert len(rfm) == len(dim_cust), f"Expected {len(dim_cust)} segmented customers, got {len(rfm)}"
    assert rfm["Segment"].notna().all(), "Null Segment found!"
    assert (rfm["Segment"].astype(str).str.strip() != "").all(), "Blank Segment found!"

    seg_counts = rfm["Segment"].value_counts()
    assert len(seg_counts) >= 4, f"Expected >= 4 non-empty segments, got {len(seg_counts)}"
    assert (seg_counts > 0).all(), "Empty segment count detected!"


def test_06_referential_integrity() -> None:
    """Verify every fact_sales row has valid dim_customer, dim_product, and dim_date keys."""
    tables = _load_clean_tables()
    fact = tables["fact_sales"]
    dim_c = tables["dim_customer"]
    dim_p = tables["dim_product"]
    dim_d = tables["dim_date"]
    rfm = tables["rfm_customers"]

    missing_cust = int((~fact["CustomerID"].isin(dim_c["CustomerID"])).sum())
    missing_prod = int((~fact["StockCode"].isin(dim_p["StockCode"])).sum())
    missing_date = int((~fact["DateKey"].isin(dim_d["DateKey"])).sum())
    missing_rfm_cust = int((~rfm["CustomerID"].isin(dim_c["CustomerID"])).sum())

    assert missing_cust == 0, f"{missing_cust} orphan CustomerID FKs in fact_sales!"
    assert missing_prod == 0, f"{missing_prod} orphan StockCode FKs in fact_sales!"
    assert missing_date == 0, f"{missing_date} orphan DateKey FKs in fact_sales!"
    assert missing_rfm_cust == 0, f"{missing_rfm_cust} orphan CustomerIDs in rfm_customers!"


def test_07_20_sample_customers_match_sql() -> None:
    """Verify all 20 sample customers in rfm_20_sample_check.csv match SQL outputs."""
    sample_20 = pd.read_csv(REPORTS_DIR / "rfm_20_sample_check.csv", dtype={"RFM_Code": str})
    sql_q4 = pd.read_csv(REPORTS_DIR / "sql_q4.csv", dtype={"RFM_Code": str})

    assert len(sample_20) == 20, f"Expected 20 sample customers, found {len(sample_20)}"
    assert sample_20["CustomerID"].is_unique, "Duplicate CustomerID in rfm_20_sample_check.csv!"

    merged = sample_20.merge(sql_q4, on="CustomerID", suffixes=("_sample", "_sql"), how="left")
    assert len(merged) == 20, "Missing sample customer(s) in sql_q4.csv!"

    for col in ["Recency", "Frequency", "R_Score", "F_Score", "M_Score", "RFM_Code", "Segment"]:
        mismatches = int((merged[f"{col}_sample"] != merged[f"{col}_sql"]).sum())
        assert mismatches == 0, f"20-sample mismatch on {col}: {mismatches}"

    mon_diff = float((merged["Monetary_sample"] - merged["Monetary_sql"]).abs().max())
    assert mon_diff < 1e-6, f"20-sample Monetary diff {mon_diff} exceeded tolerance!"


TEST_CASES = [
    ("T01", "Zero duplicate CustomerIDs in rfm_customers.csv", test_01_zero_duplicate_customer_ids),
    ("T02", "Zero missing required fields across clean tables", test_02_zero_missing_required_fields),
    ("T03", "Valid RFM & fact_sales value ranges", test_03_valid_value_ranges),
    ("T04", "Python vs SQL total revenue parity (<= 0.1%)", test_04_python_vs_sql_total_revenue_parity),
    ("T05", "All customers assigned to 1 of >= 4 RFM segments", test_05_segment_coverage_and_count),
    ("T06", "Star-schema referential integrity", test_06_referential_integrity),
    ("T07", "20-customer manual audit sample matches SQL output", test_07_20_sample_customers_match_sql),
]


def run_and_report() -> int:
    """Execute all test cases, print PASS/FAIL per test, and save reports/test_results.csv."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    passed = 0
    run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    print("=== Running RFM Pipeline Validation Suite ===")
    for test_id, test_name, fn in TEST_CASES:
        try:
            fn()
            status = "PASS"
            details = "All assertions passed"
            passed += 1
        except AssertionError as exc:
            status = "FAIL"
            details = str(exc)
        except Exception as exc:  # noqa: BLE001
            status = "FAIL"
            details = f"{type(exc).__name__}: {exc}"

        print(f"[{status}] {test_id}: {test_name} -- {details}")
        results.append(
            {
                "test_id": test_id,
                "test_name": test_name,
                "status": status,
                "details": details,
                "executed_at": run_ts,
            }
        )

    results_df = pd.DataFrame(results)
    results_df.to_csv(TEST_RESULTS_PATH, index=False)
    total = len(TEST_CASES)
    print(f"\nSummary: {passed}/{total} PASSED | Saved results -> {TEST_RESULTS_PATH}")
    return 0 if passed == total else 1


# Pytest session hook so running `pytest` also prints PASS/FAIL summary & updates test_results.csv
_PYTEST_RESULTS: list[dict] = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):  # type: ignore[no-untyped-def]
    outcome = yield
    report = outcome.get_result()
    if report.when == "call":
        status = "PASS" if report.passed else "FAIL"
        details = "All assertions passed" if report.passed else str(report.longreprtext).splitlines()[-1]
        _PYTEST_RESULTS.append(
            {
                "test_id": item.name,
                "test_name": (item.obj.__doc__ or item.name).strip(),
                "status": status,
                "details": details,
                "executed_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            }
        )


def pytest_sessionfinish(session, exitstatus) -> None:  # type: ignore[no-untyped-def]
    if _PYTEST_RESULTS:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(_PYTEST_RESULTS).to_csv(TEST_RESULTS_PATH, index=False)


if __name__ == "__main__":
    sys.exit(run_and_report())
