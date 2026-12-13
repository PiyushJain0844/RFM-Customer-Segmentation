"""Read-only data integrity tests for cleaned RFM and sales datasets."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
RFM_PATH = CLEAN_DIR / "rfm_customers.csv"
SALES_PATH = CLEAN_DIR / "fact_sales.csv"


@pytest.fixture(scope="module")
def rfm_df() -> pd.DataFrame:
    return pd.read_csv(RFM_PATH)


@pytest.fixture(scope="module")
def sales_df() -> pd.DataFrame:
    return pd.read_csv(SALES_PATH)


def test_zero_duplicate_customer_ids(rfm_df: pd.DataFrame) -> None:
    """Verify zero duplicate CustomerID rows in rfm_customers.csv."""
    assert int(rfm_df["CustomerID"].duplicated().sum()) == 0


def test_rfm_scores_within_1_to_5(rfm_df: pd.DataFrame) -> None:
    """Verify R_Score, F_Score, and M_Score are strictly between 1 and 5."""
    for col in ("R_Score", "F_Score", "M_Score"):
        assert rfm_df[col].notna().all(), f"{col} contains missing values"
        assert rfm_df[col].between(1, 5).all(), f"{col} values outside [1, 5]"


def test_no_missing_segments(rfm_df: pd.DataFrame) -> None:
    """Verify Segment has zero missing/null or blank values."""
    assert rfm_df["Segment"].notna().all()
    assert (rfm_df["Segment"].astype(str).str.strip() != "").all()


def test_revenue_reconciliation(rfm_df: pd.DataFrame, sales_df: pd.DataFrame) -> None:
    """Verify total revenue in fact_sales.csv matches SUM(Monetary) in rfm_customers.csv."""
    fact_total = float(sales_df["LineTotal"].sum())
    rfm_total = float(rfm_df["Monetary"].sum())
    assert rfm_total == pytest.approx(fact_total, rel=1e-6, abs=0.01)
