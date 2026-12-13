"""Build SQLite database from sql/schema.sql, load clean CSVs, and run sql/queries.sql.

Outputs:
- reports/rfm_project.db
- reports/sql_q1.csv .. reports/sql_q7.csv
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"
DB_PATH = REPORTS_DIR / "rfm_project.db"


def parse_named_queries(sql_text: str) -> dict[str, str]:
    """Extract query blocks keyed by '-- [QUERY: Qn]' markers."""
    pattern = re.compile(r"--\s*\[QUERY:\s*(Q\d+)\]\s*\n(.*?)(?=--\s*\[QUERY:\s*Q\d+\]|\Z)", re.DOTALL)
    queries: dict[str, str] = {}
    for match in pattern.finditer(sql_text):
        q_name = match.group(1).strip()
        q_sql = match.group(2).strip().rstrip(";")
        queries[q_name] = q_sql
    return queries


def load_database(conn: sqlite3.Connection) -> None:
    """Apply DDL schema and load star-schema CSV tables in foreign-key order."""
    schema_sql = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
    conn.executescript(schema_sql)
    conn.execute("PRAGMA foreign_keys = ON;")

    load_order = [
        ("dim_customer", CLEAN_DIR / "dim_customer.csv"),
        ("dim_product", CLEAN_DIR / "dim_product.csv"),
        ("dim_date", CLEAN_DIR / "dim_date.csv"),
        ("fact_sales", CLEAN_DIR / "fact_sales.csv"),
    ]
    for table_name, csv_path in load_order:
        df = pd.read_csv(csv_path)
        df.to_sql(table_name, conn, if_exists="append", index=False)
        row_cnt = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        print(f"Loaded {table_name:<14}: {row_cnt:,} rows")


def main() -> None:
    """Create SQLite DB, execute Q1-Q7, export CSVs, and verify results."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    with sqlite3.connect(DB_PATH) as conn:
        load_database(conn)

        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        assert len(fk_violations) == 0, f"Foreign key violations detected: {fk_violations}"

        queries_text = (SQL_DIR / "queries.sql").read_text(encoding="utf-8")
        queries = parse_named_queries(queries_text)
        assert len(queries) == 7, f"Expected 7 queries, found {len(queries)}: {list(queries.keys())}"

        print("\n=== Executing SQL Queries Q1-Q7 ===")
        for idx in range(1, 8):
            q_key = f"Q{idx}"
            df_out = pd.read_sql_query(queries[q_key], conn)
            out_path = REPORTS_DIR / f"sql_q{idx}.csv"
            df_out.to_csv(out_path, index=False)
            print(f"{q_key} -> {out_path.name} ({len(df_out):,} rows x {len(df_out.columns)} cols)")

        # Key analytical sanity assertions on Q4 & Q5
        q4 = pd.read_csv(REPORTS_DIR / "sql_q4.csv")
        q5 = pd.read_csv(REPORTS_DIR / "sql_q5.csv")
        assert len(q4) == 1200, f"Expected 1,200 segmented customers, got {len(q4)}"
        assert q4["Segment"].isna().sum() == 0, "Null segment found in Q4!"
        assert len(q5) >= 5, f"Expected >= 5 segments in Q5, got {len(q5)}"
        assert round(float(q5["CustomerSharePct"].sum()), 1) == 100.0
        assert round(float(q5["RevenueSharePct"].sum()), 1) == 100.0

        print("\n--- Q5 Segment Distribution Summary ---")
        print(q5.to_string(index=False))


if __name__ == "__main__":
    main()
