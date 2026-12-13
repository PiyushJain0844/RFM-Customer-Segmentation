"""Compute RFM metrics, deterministic quintile scores, KPIs, 20-customer audit sample,
and 4 publication-quality charts from data/clean/ star-schema CSVs.

Analytical Assumptions (kept identical to sql/queries.sql):
1. SnapshotDay = MAX(InvoiceDay) + 1 calendar day ('2026-11-01'), so customers who
   purchased on the final day ('2026-10-31') have Recency = 1 day.
2. Frequency = COUNT(DISTINCT InvoiceNo) across cleaned, non-cancelled orders.
3. Monetary = SUM(LineTotal) rounded to 2 decimal places.
4. R/F/M quintile scoring (1-5, where 5 = best) uses exact NTILE(5) partitioning
   with deterministic secondary tie-breaker (CustomerID ASC) so ties split
   identically in Python, SQLite, and Oracle SQL.
5. Segmentation uses the exact 6-segment CASE hierarchy from sql/queries.sql.
"""

from __future__ import annotations

import json
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORTS_DIR = PROJECT_ROOT / "reports"

SEGMENT_ORDER = [
    "Champions",
    "Loyal Customers",
    "Potential Loyalists",
    "Needs Attention",
    "At Risk",
    "Hibernating / One-Time",
]

PALETTE = {
    "primary": "#1F4E78",
    "secondary": "#2E75B6",
    "accent": "#D95F02",
    "teal": "#1B9E77",
    "muted": "#6C757D",
    "light_bg": "#F8F9FA",
}


def assign_ntile(series: pd.Series, customer_ids: pd.Series, ascending: bool, n_tiles: int = 5) -> pd.Series:
    """Replicate SQL NTILE(5) OVER (ORDER BY metric [ASC|DESC], CustomerID ASC)."""
    helper = pd.DataFrame(
        {
            "metric": series.values,
            "CustomerID": customer_ids.values,
        },
        index=series.index,
    )
    ordered = helper.sort_values(
        by=["metric", "CustomerID"],
        ascending=[ascending, True],
        kind="mergesort",
    )
    chunks = np.array_split(ordered.index.to_numpy(), n_tiles)
    scores = pd.Series(0, index=series.index, dtype="int64")
    for bucket_idx, idx_chunk in enumerate(chunks, start=1):
        scores.loc[idx_chunk] = bucket_idx
    return scores.astype("int64")


def assign_segment(row: pd.Series) -> str:
    """Assign mutually exclusive RFM segment matching sql/queries.sql CASE WHEN."""
    r, f, m = int(row["R_Score"]), int(row["F_Score"]), int(row["M_Score"])
    if r >= 4 and f >= 4 and m >= 4:
        return "Champions"
    if r >= 3 and f >= 3:
        return "Loyal Customers"
    if r >= 4 and f <= 2:
        return "Potential Loyalists"
    if r == 3 and f <= 2:
        return "Needs Attention"
    if r <= 2 and f >= 3:
        return "At Risk"
    return "Hibernating / One-Time"


def compute_rfm(dim_customer: pd.DataFrame, fact_sales: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Compute customer-level RFM metrics, 1-5 scores, and segment labels."""
    fact = fact_sales.copy()
    fact["InvoiceDay_dt"] = pd.to_datetime(fact["InvoiceDay"])
    snapshot_dt = fact["InvoiceDay_dt"].max() + pd.Timedelta(days=1)
    snapshot_str = snapshot_dt.strftime("%Y-%m-%d")

    agg = (
        fact.groupby("CustomerID", as_index=False)
        .agg(
            FirstPurchaseDate=("InvoiceDay", "min"),
            LastPurchaseDate=("InvoiceDay", "max"),
            LastPurchase_dt=("InvoiceDay_dt", "max"),
            Frequency=("InvoiceNo", "nunique"),
            LineItems=("SalesKey", "count"),
            TotalUnits=("Quantity", "sum"),
            Monetary=("LineTotal", "sum"),
        )
    )
    agg["SnapshotDay"] = snapshot_str
    agg["Recency"] = (snapshot_dt - agg["LastPurchase_dt"]).dt.days.astype("int64")
    agg["Monetary"] = agg["Monetary"].round(2)
    agg["AvgOrderValue"] = (agg["Monetary"] / agg["Frequency"]).round(2)
    agg["IsRepeatCustomer"] = (agg["Frequency"] >= 2).astype("int64")
    agg = agg.drop(columns=["LastPurchase_dt"])

    rfm = dim_customer.merge(agg, on="CustomerID", how="inner")

    # Deterministic NTILE(5) scoring with CustomerID ASC tie-breaker
    rfm["R_Score"] = assign_ntile(rfm["Recency"], rfm["CustomerID"], ascending=False)
    rfm["F_Score"] = assign_ntile(rfm["Frequency"], rfm["CustomerID"], ascending=True)
    rfm["M_Score"] = assign_ntile(rfm["Monetary"], rfm["CustomerID"], ascending=True)

    rfm["RFM_Code"] = (
        rfm["R_Score"].astype(str) + rfm["F_Score"].astype(str) + rfm["M_Score"].astype(str)
    )
    rfm["RFM_Total"] = rfm["R_Score"] + rfm["F_Score"] + rfm["M_Score"]
    rfm["Segment"] = rfm.apply(assign_segment, axis=1)

    order_map = {seg: idx + 1 for idx, seg in enumerate(SEGMENT_ORDER)}
    rfm["SegmentOrder"] = rfm["Segment"].map(order_map).astype("int64")
    rfm = rfm.sort_values("CustomerID").reset_index(drop=True)
    return rfm, snapshot_str


def build_20_sample_check(rfm: pd.DataFrame, fact_sales: pd.DataFrame) -> pd.DataFrame:
    """Select 20 diverse customers (ties, single-order, all 6 segments) for manual audit."""
    chosen: list[tuple[int, str]] = []
    seen: set[int] = set()

    def add_customer(cid: int, reason: str) -> None:
        if cid not in seen and len(chosen) < 20:
            seen.add(cid)
            chosen.append((int(cid), reason))

    # 1. Exact (Recency, Frequency, Monetary) tie group - pick 2 pairs (4 customers)
    tie_groups = rfm[rfm.duplicated(subset=["Recency", "Frequency", "Monetary"], keep=False)].sort_values(
        ["Recency", "Monetary", "CustomerID"]
    )
    for (_, _, _), grp in tie_groups.groupby(["Recency", "Frequency", "Monetary"]):
        if len(grp) >= 2:
            for cid in grp["CustomerID"].head(2):
                add_customer(int(cid), "Exact (R, F, M) tie-breaker pair (Single-order)")
            if len(chosen) >= 4:
                break

    # 2. Additional single-order customers across different Recency bands (4 customers)
    single_recent = rfm[(rfm["Frequency"] == 1) & (rfm["R_Score"] >= 4)].sort_values("Recency")
    for cid in single_recent["CustomerID"].head(2):
        add_customer(int(cid), "Single-order customer (Recent)")

    single_stale = rfm[(rfm["Frequency"] == 1) & (rfm["R_Score"] <= 2)].sort_values("Recency", ascending=False)
    for cid in single_stale["CustomerID"].head(2):
        add_customer(int(cid), "Single-order customer (Stale)")

    # 3. Ensure coverage across all 6 segments (2 each from Champions, Loyal, Potential, Needs Attention, At Risk, Hibernating)
    segment_targets = [
        ("Champions", "Top-tier Champion"),
        ("Loyal Customers", "Loyal repeat buyer"),
        ("Potential Loyalists", "Recent Potential Loyalist"),
        ("Needs Attention", "Mid-recency Needs Attention"),
        ("At Risk", "High-frequency At Risk buyer"),
        ("Hibernating / One-Time", "Dormant Hibernating / One-Time"),
    ]
    for seg, label in segment_targets:
        sub = rfm[rfm["Segment"] == seg].sort_values(["Monetary", "CustomerID"], ascending=[False, True])
        added = 0
        for cid in sub["CustomerID"]:
            if int(cid) not in seen:
                add_customer(int(cid), label)
                added += 1
                if added == 2:
                    break

    sample_ids = [cid for cid, _ in chosen]
    reason_map = dict(chosen)

    inv_lists = (
        fact_sales[fact_sales["CustomerID"].isin(sample_ids)]
        .groupby("CustomerID")["InvoiceNo"]
        .apply(lambda s: ",".join(sorted(s.astype(str).unique())))
        .rename("DistinctInvoices")
    )

    sample_df = (
        rfm[rfm["CustomerID"].isin(sample_ids)]
        .merge(inv_lists, on="CustomerID", how="left")
        .copy()
    )
    sample_df["SampleReason"] = sample_df["CustomerID"].map(reason_map)
    cols = [
        "CustomerID",
        "CustomerName",
        "Country",
        "FirstPurchaseDate",
        "LastPurchaseDate",
        "SnapshotDay",
        "Recency",
        "Frequency",
        "LineItems",
        "TotalUnits",
        "Monetary",
        "R_Score",
        "F_Score",
        "M_Score",
        "RFM_Code",
        "RFM_Total",
        "Segment",
        "SampleReason",
        "DistinctInvoices",
    ]
    return sample_df[cols].sort_values(["Segment", "CustomerID"]).reset_index(drop=True)


def compute_kpis(rfm: pd.DataFrame, fact_sales: pd.DataFrame, snapshot_str: str) -> dict:
    """Compute core KPI summary dictionary saved to reports/kpis.json."""
    total_customers = int(len(rfm))
    total_revenue = round(float(rfm["Monetary"].sum()), 2)
    total_orders = int(fact_sales["InvoiceNo"].nunique())
    avg_order_value = round(total_revenue / total_orders, 2)
    avg_recency_days = round(float(rfm["Recency"].mean()), 2)
    avg_frequency = round(float(rfm["Frequency"].mean()), 2)
    repeat_customers = int((rfm["Frequency"] >= 2).sum())
    single_order_customers = int((rfm["Frequency"] == 1).sum())
    repeat_customer_rate_pct = round(100.0 * repeat_customers / total_customers, 2)
    champ_rev = float(rfm.loc[rfm["Segment"] == "Champions", "Monetary"].sum())
    champion_revenue_share_pct = round(100.0 * champ_rev / total_revenue, 2)

    return {
        "snapshot_date": snapshot_str,
        "total_customers": total_customers,
        "total_orders": total_orders,
        "total_line_items": int(len(fact_sales)),
        "total_revenue": total_revenue,
        "avg_order_value": avg_order_value,
        "avg_recency_days": avg_recency_days,
        "avg_frequency": avg_frequency,
        "single_order_customers": single_order_customers,
        "repeat_customers": repeat_customers,
        "repeat_customer_rate_pct": repeat_customer_rate_pct,
        "champion_revenue_share_pct": champion_revenue_share_pct,
    }


def setup_plot_style() -> None:
    """Configure consistent publication-quality matplotlib/seaborn styling."""
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "axes.edgecolor": "#CCCCCC",
            "axes.linewidth": 0.8,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "font.sans-serif": ["DejaVu Sans", "Arial", "Segoe UI"],
        }
    )


def chart1_monthly_trend(fact_sales: pd.DataFrame, dim_date: pd.DataFrame) -> None:
    """Chart 1: Monthly revenue bars with distinct order count overlay."""
    monthly = (
        fact_sales.merge(dim_date[["DateKey", "YearMonth"]], on="DateKey", how="left")
        .groupby("YearMonth", as_index=False)
        .agg(
            TotalRevenue=("LineTotal", "sum"),
            TotalOrders=("InvoiceNo", "nunique"),
            ActiveCustomers=("CustomerID", "nunique"),
        )
        .sort_values("YearMonth")
    )

    fig, ax1 = plt.subplots(figsize=(11.5, 5.8))
    x = np.arange(len(monthly))
    bars = ax1.bar(
        x,
        monthly["TotalRevenue"],
        width=0.62,
        color=PALETTE["secondary"],
        alpha=0.88,
        label="Monthly Revenue",
        zorder=2,
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels(monthly["YearMonth"], rotation=30, ha="right")
    ax1.set_ylabel("Net Revenue ($)", color=PALETTE["primary"], fontweight="bold")
    ax1.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
    ax1.set_ylim(0, monthly["TotalRevenue"].max() * 1.25)
    ax1.grid(axis="x", visible=False)

    for bar, val in zip(bars, monthly["TotalRevenue"]):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            val * 0.48,
            f"${val / 1000:.1f}k",
            ha="center",
            va="center",
            fontsize=8.3,
            color="white",
            fontweight="bold",
            zorder=3,
        )

    ax2 = ax1.twinx()
    ax2.plot(
        x,
        monthly["TotalOrders"],
        color=PALETTE["accent"],
        marker="o",
        linewidth=2.4,
        markersize=6.5,
        label="Distinct Orders",
        zorder=4,
    )
    ax2.set_ylabel("Distinct Orders", color=PALETTE["accent"], fontweight="bold")
    ax2.set_ylim(0, monthly["TotalOrders"].max() * 1.24)
    ax2.grid(False)

    for xi, ord_cnt in zip(x, monthly["TotalOrders"]):
        ax2.annotate(
            f"{ord_cnt}",
            (xi, ord_cnt),
            textcoords="offset points",
            xytext=(0, 9),
            ha="center",
            fontsize=8.4,
            color=PALETTE["accent"],
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.85),
        )

    fig.suptitle(
        "Monthly Net Revenue & Order Volume Trend (Nov 2025 – Oct 2026)",
        fontsize=13.5,
        fontweight="bold",
        y=0.97,
    )
    fig.text(
        0.5,
        0.915,
        "Cleaned valid transactions (n = 13,735 line items; excludes cancellations, null IDs, and duplicates)",
        ha="center",
        fontsize=9.3,
        color="#555555",
        parse_math=False,
    )

    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, facecolor="white")

    fig.tight_layout(rect=[0, 0, 1, 0.89])
    fig.savefig(REPORTS_DIR / "chart1_monthly_trend.png")
    plt.close(fig)


def chart2_rfm_segments(rfm: pd.DataFrame) -> None:
    """Chart 2: Customer Share % vs. Revenue Share % across RFM segments."""
    seg_df = (
        rfm.groupby("Segment", as_index=False)
        .agg(
            Customers=("CustomerID", "count"),
            Revenue=("Monetary", "sum"),
        )
    )
    seg_df["CustomerPct"] = 100.0 * seg_df["Customers"] / seg_df["Customers"].sum()
    seg_df["RevenuePct"] = 100.0 * seg_df["Revenue"] / seg_df["Revenue"].sum()
    seg_df = seg_df.sort_values("RevenuePct", ascending=True).reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(11.2, 6.0))
    y = np.arange(len(seg_df))
    h = 0.36

    b_cust = ax.barh(
        y - h / 2,
        seg_df["CustomerPct"],
        height=h,
        color="#7FA8D1",
        label="Customer Share (%)",
    )
    b_rev = ax.barh(
        y + h / 2,
        seg_df["RevenuePct"],
        height=h,
        color=PALETTE["primary"],
        label="Revenue Share (%)",
    )

    ax.set_yticks(y)
    ax.set_yticklabels(seg_df["Segment"], fontweight="bold")
    ax.set_xlabel("Share of Total (%)")
    ax.set_xlim(0, max(seg_df["RevenuePct"].max(), seg_df["CustomerPct"].max()) * 1.24)
    ax.grid(axis="y", visible=False)

    for bar, pct, cnt in zip(b_cust, seg_df["CustomerPct"], seg_df["Customers"]):
        ax.text(
            pct + 0.8,
            bar.get_y() + bar.get_height() / 2,
            f"{pct:.1f}% ({cnt})",
            va="center",
            fontsize=8.8,
            color="#3B5B7A",
        )

    for bar, pct, rev in zip(b_rev, seg_df["RevenuePct"], seg_df["Revenue"]):
        ax.text(
            pct + 0.8,
            bar.get_y() + bar.get_height() / 2,
            f"{pct:.1f}% (${rev:,.0f})",
            va="center",
            fontsize=8.8,
            color=PALETTE["primary"],
            fontweight="bold",
        )

    champ_row = seg_df.loc[seg_df["Segment"] == "Champions"].iloc[0]
    total_rev_all = seg_df["Revenue"].sum()
    fig.suptitle(
        "RFM Segment Distribution: Customer Share vs. Revenue Share",
        fontsize=13.5,
        fontweight="bold",
        y=0.97,
    )
    fig.text(
        0.5,
        0.915,
        f"Champions ({champ_row['CustomerPct']:.1f}% of customers) generate "
        f"{champ_row['RevenuePct']:.1f}% of total net revenue "
        f"(${champ_row['Revenue'] / 1000:.0f}k of ${total_rev_all / 1e6:.2f}M)",
        ha="center",
        fontsize=9.3,
        color="#555555",
        parse_math=False,
    )
    ax.legend(loc="lower right", frameon=True, facecolor="white")

    fig.tight_layout(rect=[0, 0, 1, 0.89])
    fig.savefig(REPORTS_DIR / "chart2_rfm_segments.png")
    plt.close(fig)


def chart3_by_region(rfm: pd.DataFrame) -> None:
    """Chart 3: Top 10 countries/regions by net revenue."""
    reg_df = (
        rfm.groupby("Country", as_index=False)
        .agg(
            TotalRevenue=("Monetary", "sum"),
            Customers=("CustomerID", "count"),
        )
        .sort_values("TotalRevenue", ascending=False)
        .head(10)
        .sort_values("TotalRevenue", ascending=True)
        .reset_index(drop=True)
    )
    total_rev = rfm["Monetary"].sum()
    reg_df["SharePct"] = 100.0 * reg_df["TotalRevenue"] / total_rev

    fig, ax = plt.subplots(figsize=(11.0, 5.8))
    colors = [
        PALETTE["primary"] if i >= len(reg_df) - 3 else PALETTE["secondary"]
        for i in range(len(reg_df))
    ]
    bars = ax.barh(reg_df["Country"], reg_df["TotalRevenue"], color=colors, height=0.62)
    ax.xaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
    ax.set_xlim(0, reg_df["TotalRevenue"].max() * 1.28)
    ax.set_xlabel("Total Net Revenue ($)")
    ax.grid(axis="y", visible=False)

    for bar, rev, pct, cust in zip(
        bars, reg_df["TotalRevenue"], reg_df["SharePct"], reg_df["Customers"]
    ):
        ax.text(
            rev + reg_df["TotalRevenue"].max() * 0.012,
            bar.get_y() + bar.get_height() / 2,
            f"${rev:,.0f} ({pct:.1f}% | {cust} cust.)",
            va="center",
            fontsize=8.8,
            color="#222222",
            fontweight="bold" if pct >= 15 else "normal",
        )

    top2_share = float(reg_df.tail(2)["SharePct"].sum())
    top2_names = " and ".join(reg_df.tail(2)["Country"].tolist()[::-1])
    fig.suptitle(
        "Top 10 Countries / Regions by Net Revenue",
        fontsize=13.5,
        fontweight="bold",
        y=0.97,
    )
    fig.text(
        0.5,
        0.915,
        f"{top2_names} together generate {top2_share:.1f}% of total e-commerce net revenue",
        ha="center",
        fontsize=9.3,
        color="#555555",
        parse_math=False,
    )

    fig.tight_layout(rect=[0, 0, 1, 0.89])
    fig.savefig(REPORTS_DIR / "chart3_by_region.png")
    plt.close(fig)


def chart4_one_time_vs_repeat(rfm: pd.DataFrame) -> None:
    """Chart 4: Single-order (F = 1) vs. Repeat (F >= 2) customer impact analysis."""
    df = rfm.copy()
    df["BuyerType"] = np.where(
        df["Frequency"] == 1, "Single-Order (F = 1)", "Repeat Buyers (F >= 2)"
    )
    summary = (
        df.groupby("BuyerType", as_index=False)
        .agg(
            Customers=("CustomerID", "count"),
            TotalRevenue=("Monetary", "sum"),
            AvgSpend=("Monetary", "mean"),
            AvgRecency=("Recency", "mean"),
        )
    )
    # Order consistently: Single-Order first, Repeat Buyers second
    order = ["Single-Order (F = 1)", "Repeat Buyers (F >= 2)"]
    summary["BuyerType"] = pd.Categorical(summary["BuyerType"], categories=order, ordered=True)
    summary = summary.sort_values("BuyerType").reset_index(drop=True)
    summary["CustomerSharePct"] = 100.0 * summary["Customers"] / summary["Customers"].sum()
    summary["RevenueSharePct"] = 100.0 * summary["TotalRevenue"] / summary["TotalRevenue"].sum()

    fig, (ax_left, ax_right) = plt.subplots(1, 2, figsize=(12.2, 5.5))

    # Left subplot: Share of Customers vs Share of Revenue
    x = np.arange(len(summary))
    w = 0.34
    b1 = ax_left.bar(
        x - w / 2,
        summary["CustomerSharePct"],
        width=w,
        color="#7FA8D1",
        label="Customer Share (%)",
    )
    b2 = ax_left.bar(
        x + w / 2,
        summary["RevenueSharePct"],
        width=w,
        color=PALETTE["primary"],
        label="Revenue Share (%)",
    )
    ax_left.set_xticks(x)
    ax_left.set_xticklabels(summary["BuyerType"], fontweight="bold")
    ax_left.set_ylabel("Share of Total (%)")
    ax_left.set_ylim(0, 114)
    ax_left.grid(axis="x", visible=False)
    ax_left.set_title("Customer Count vs. Revenue Contribution")
    ax_left.legend(loc="upper left", frameon=True, facecolor="white")

    for bar, pct, raw_val in zip(b1, summary["CustomerSharePct"], summary["Customers"]):
        ax_left.text(
            bar.get_x() + bar.get_width() / 2,
            pct + 1.8,
            f"{pct:.1f}%\n({raw_val})",
            ha="center",
            va="bottom",
            fontsize=9.0,
            color="#3B5B7A",
        )
    for bar, pct, rev in zip(b2, summary["RevenueSharePct"], summary["TotalRevenue"]):
        ax_left.text(
            bar.get_x() + bar.get_width() / 2,
            pct + 1.8,
            f"{pct:.1f}%\n(${rev:,.0f})",
            ha="center",
            va="bottom",
            fontsize=9.0,
            color=PALETTE["primary"],
            fontweight="bold",
        )

    # Right subplot: Average Lifetime Spend & Single-Order Recency Window split
    recent_single = int(((df["Frequency"] == 1) & (df["Recency"] <= 90)).sum())
    stale_single = int(((df["Frequency"] == 1) & (df["Recency"] > 90)).sum())
    avg_bars = ax_right.bar(
        summary["BuyerType"],
        summary["AvgSpend"],
        width=0.48,
        color=[PALETTE["accent"], PALETTE["teal"]],
    )
    ax_right.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
    ax_right.set_ylim(0, summary["AvgSpend"].max() * 1.28)
    ax_right.set_ylabel("Average Customer Spend ($)")
    ax_right.grid(axis="x", visible=False)
    ax_right.set_title("Average Spend per Customer (LTV Gap)")

    for bar, val, rec in zip(avg_bars, summary["AvgSpend"], summary["AvgRecency"]):
        ax_right.text(
            bar.get_x() + bar.get_width() / 2,
            val + summary["AvgSpend"].max() * 0.02,
            f"${val:,.2f}\n(Avg Recency: {rec:.0f}d)",
            ha="center",
            va="bottom",
            fontsize=9.2,
            fontweight="bold",
            color="#222222",
        )

    ax_right.annotate(
        f"Convertible Window:\n{recent_single} of {recent_single + stale_single} one-time buyers\npurchased <= 90 days ago",
        xy=(0.24, summary.loc[0, "AvgSpend"] * 0.65),
        xytext=(0.05, summary.loc[1, "AvgSpend"] * 0.56),
        fontsize=8.8,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#FFF4E5", edgecolor=PALETTE["accent"]),
        arrowprops=dict(arrowstyle="->", color=PALETTE["accent"], lw=1.3, connectionstyle="arc3,rad=-0.18"),
    )

    single_cust_pct = float(summary.loc[0, "CustomerSharePct"])
    single_rev_pct = float(summary.loc[0, "RevenueSharePct"])
    ltv_ratio = float(summary.loc[1, "AvgSpend"] / summary.loc[0, "AvgSpend"])
    fig.suptitle(
        "Single-Order vs. Repeat Buyer Problem Analysis",
        fontsize=13.5,
        fontweight="bold",
        y=0.98,
    )
    fig.text(
        0.5,
        0.915,
        f"{single_cust_pct:.1f}% of customers placed only 1 order ({single_rev_pct:.1f}% of revenue); "
        f"repeat buyers spend {ltv_ratio:.1f}x more on average",
        ha="center",
        fontsize=9.3,
        color="#555555",
    )

    fig.tight_layout(rect=[0, 0, 1, 0.89])
    fig.savefig(REPORTS_DIR / "chart4_one_time_vs_repeat.png")
    plt.close(fig)


def verify_sql_parity(rfm: pd.DataFrame) -> None:
    """Compare Python RFM scores and segments row-for-row against reports/sql_q4.csv if present."""
    sql_q4_path = REPORTS_DIR / "sql_q4.csv"
    if not sql_q4_path.exists():
        print("Note: reports/sql_q4.csv not found; skipping SQL parity check.")
        return

    sql_df = pd.read_csv(sql_q4_path, dtype={"RFM_Code": str}).sort_values("CustomerID").reset_index(drop=True)
    py_df = rfm.sort_values("CustomerID").reset_index(drop=True)
    py_df["RFM_Code"] = py_df["RFM_Code"].astype(str)
    sql_df["RFM_Code"] = sql_df["RFM_Code"].astype(str)

    compare_cols = ["CustomerID", "Recency", "Frequency", "Monetary", "R_Score", "F_Score", "M_Score", "RFM_Code", "Segment"]
    merged = py_df[compare_cols].merge(
        sql_df[compare_cols], on="CustomerID", suffixes=("_py", "_sql")
    )
    assert len(merged) == len(py_df) == 1200, "Customer count mismatch vs sql_q4.csv!"
    for col in ["Recency", "Frequency", "R_Score", "F_Score", "M_Score", "RFM_Code", "Segment"]:
        mismatches = int((merged[f"{col}_py"] != merged[f"{col}_sql"]).sum())
        assert mismatches == 0, f"Mismatch in {col} between Python and SQL: {mismatches}"
    mon_diff = float((merged["Monetary_py"] - merged["Monetary_sql"]).abs().max())
    assert mon_diff < 1e-6, f"Monetary diff exceeded tolerance: {mon_diff}"
    print("SQL Parity Check (Python vs reports/sql_q4.csv): 0 mismatches across 1,200 customers!")


def main() -> None:
    """Run Python RFM analysis, export datasets/KPIs/20-sample audit, and save 4 charts."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    setup_plot_style()

    dim_customer = pd.read_csv(CLEAN_DIR / "dim_customer.csv")
    dim_date = pd.read_csv(CLEAN_DIR / "dim_date.csv")
    fact_sales = pd.read_csv(CLEAN_DIR / "fact_sales.csv")

    rfm, snapshot_str = compute_rfm(dim_customer, fact_sales)
    verify_sql_parity(rfm)

    # Save Power BI ready RFM table
    rfm_out_path = CLEAN_DIR / "rfm_customers.csv"
    rfm.to_csv(rfm_out_path, index=False)

    # Save KPIs JSON
    kpis = compute_kpis(rfm, fact_sales, snapshot_str)
    kpis_path = REPORTS_DIR / "kpis.json"
    kpis_path.write_text(json.dumps(kpis, indent=2), encoding="utf-8")

    # Save 20-customer manual verification sample
    sample_20 = build_20_sample_check(rfm, fact_sales)
    sample_path = REPORTS_DIR / "rfm_20_sample_check.csv"
    sample_20.to_csv(sample_path, index=False)

    # Generate 4 PNG charts
    chart1_monthly_trend(fact_sales, dim_date)
    chart2_rfm_segments(rfm)
    chart3_by_region(rfm)
    chart4_one_time_vs_repeat(rfm)

    print("\n=== Python RFM Analysis & Charts Complete ===")
    print(f"Saved RFM table      : {rfm_out_path} ({len(rfm):,} rows)")
    print(f"Saved KPIs           : {kpis_path}")
    print(f"Saved 20-cust check  : {sample_path} ({len(sample_20)} rows)")
    print("Generated charts     : chart1_monthly_trend.png, chart2_rfm_segments.png, "
          "chart3_by_region.png, chart4_one_time_vs_repeat.png")
    print("\n--- Overall KPIs (reports/kpis.json) ---")
    for k, v in kpis.items():
        print(f"  {k:<28}: {v}")


if __name__ == "__main__":
    main()
