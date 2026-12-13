from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# ---------------------------------------------------------
# RFM CUSTOMER SEGMENTATION - STREAMLIT DASHBOARD
# Keep this file in the project root, beside data/ and reports/
# ---------------------------------------------------------

st.set_page_config(
    page_title="RFM Customer Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Detect the theme selected in Streamlit's menu.
try:
    selected_theme = st.context.theme
    is_dark = selected_theme.get("base", "light") == "dark"
except Exception:
    is_dark = False

# Match Plotly charts to the selected Streamlit theme.
px.defaults.template = "plotly_dark" if is_dark else "plotly_white"

ROOT = Path(__file__).resolve().parent
RFM_PATH = ROOT / "data" / "clean" / "rfm_customers.csv"
SALES_PATH = ROOT / "data" / "clean" / "fact_sales.csv"

PLOTLY_CONFIG = {"displayModeBar": False}

# Unified color palette across Overview and Customer Segments charts
SEGMENT_COLOR_MAP = {
    "Champions": "#2563EB",
    "Loyal Customers": "#0D9488",
    "Potential Loyalists": "#38BDF8",
    "Needs Attention": "#F59E0B",
    "At Risk": "#EA580C",
    "Hibernating / One-Time": "#64748B",
}

# ---------- Styling ----------
st.markdown("""
<style>
    :root {
        color-scheme: light dark;
    }

    @keyframes fadeSlideIn {
        from {
            opacity: 0;
            transform: translateY(6px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }

    /* Hide floating Streamlit Deploy button */
    [data-testid="stAppDeployButton"],
    .stDeployButton {
        display: none !important;
    }

    /* Main page follows the theme selected in Streamlit settings. */
    .stApp,
    [data-testid="stAppViewContainer"] {
        background: var(--background-color);
        color: var(--text-color);
    }

    [data-testid="stHeader"] {
        background: var(--background-color);
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1500px;
        animation: fadeSlideIn 0.28s ease-out;
    }

    /* Keep a consistent navy sidebar in both modes. */
    section[data-testid="stSidebar"] {
        background: #142238;
        border-right: 1px solid #24364f;
    }

    section[data-testid="stSidebar"] * {
        color: #eef4ff !important;
    }

    /* Muted slate/blue multiselect tags for compact readability */
    section[data-testid="stSidebar"] [data-baseweb="tag"] {
        background: #334155 !important;
        border: 1px solid #475569 !important;
        border-radius: 6px !important;
        transition: all 0.22s ease;
    }

    section[data-testid="stSidebar"] [data-baseweb="tag"]:hover {
        background: #2563EB !important;
        border-color: #3B82F6 !important;
    }

    section[data-testid="stSidebar"] [data-testid="stExpander"] details summary {
        background: #24364f !important;
        color: #ffffff !important;
        transition: all 0.22s ease;
    }

    section[data-testid="stSidebar"] [data-testid="stExpander"] details summary p {
        color: #ffffff !important;
    }

    section[data-testid="stSidebar"] [data-baseweb="select"] > div,
    section[data-testid="stSidebar"] [data-baseweb="input"] > div {
        background: #24364f !important;
        border-color: #405574 !important;
        transition: all 0.22s ease;
    }

    .main-title {
        font-size: 2.25rem;
        font-weight: 800;
        color: var(--text-color);
        letter-spacing: -0.7px;
        margin: 0 0 0.2rem 0;
    }

    .subtitle {
        color: var(--text-color);
        opacity: 0.72;
        font-size: 1rem;
        margin: 0 0 1.5rem 0;
    }

    h2, h3, h4,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3 {
        color: var(--text-color) !important;
        font-weight: 700 !important;
    }

    p, label, [data-testid="stCaptionContainer"] {
        color: var(--text-color);
    }

    /* KPI cards adapt to light and dark backgrounds with subtle hover elevation. */
    div[data-testid="stMetric"] {
        background: var(--secondary-background-color);
        color: var(--text-color);
        border: 1px solid var(--border-color, rgba(128, 128, 128, 0.25));
        padding: 18px 20px;
        border-radius: 15px;
        box-shadow: 0 4px 14px rgba(24, 46, 78, 0.06);
        transition: all 0.22s ease;
    }

    div[data-testid="stMetric"]:hover {
        transform: translateY(-3px);
        box-shadow: 0 10px 24px rgba(15, 23, 42, 0.12);
        border-color: rgba(37, 99, 235, 0.4);
    }

    div[data-testid="stMetricLabel"],
    div[data-testid="stMetricLabel"] * {
        color: var(--text-color) !important;
        opacity: 0.75;
        font-weight: 600 !important;
    }

    div[data-testid="stMetricValue"],
    div[data-testid="stMetricValue"] * {
        color: var(--text-color) !important;
        font-weight: 750 !important;
    }

    /* Chart container follows the selected theme with subtle hover elevation. */
    [data-testid="stPlotlyChart"] {
        background: var(--secondary-background-color);
        border: 1px solid var(--border-color, rgba(128, 128, 128, 0.25));
        border-radius: 14px;
        padding: 8px;
        box-shadow: 0 3px 12px rgba(24, 46, 78, 0.04);
        transition: all 0.22s ease;
    }

    [data-testid="stPlotlyChart"]:hover {
        transform: translateY(-3px);
        box-shadow: 0 10px 24px rgba(15, 23, 42, 0.10);
    }

    [data-testid="stDataFrame"] {
        background: var(--secondary-background-color);
        border: 1px solid var(--border-color, rgba(128, 128, 128, 0.25));
        border-radius: 12px;
        transition: all 0.22s ease;
    }

    /* Polished button hover states */
    .stButton > button,
    .stDownloadButton > button {
        border-radius: 10px !important;
        border: 1px solid rgba(37, 99, 235, 0.45) !important;
        font-weight: 600 !important;
        transition: all 0.22s ease !important;
    }

    .stButton > button:hover,
    .stDownloadButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 16px rgba(37, 99, 235, 0.18);
        border-color: #2563EB !important;
    }

    hr {
        border-color: var(--border-color, rgba(128, 128, 128, 0.25));
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_data():
    if not RFM_PATH.exists():
        raise FileNotFoundError(
            f"Could not find {RFM_PATH}. Make sure app.py is in the main project folder."
        )
    rfm = pd.read_csv(RFM_PATH)
    sales = pd.read_csv(SALES_PATH) if SALES_PATH.exists() else pd.DataFrame()
    if "InvoiceDate" in sales.columns:
        sales["InvoiceDate"] = pd.to_datetime(sales["InvoiceDate"], errors="coerce")
    for col in ["Monetary", "Recency", "Frequency", "AvgOrderValue"]:
        if col in rfm.columns:
            rfm[col] = pd.to_numeric(rfm[col], errors="coerce")
    return rfm, sales


try:
    rfm, sales = load_data()
except Exception as exc:
    st.error(f"Unable to load project data: {exc}")
    st.info("Check that data/clean/rfm_customers.csv exists and that app.py is saved in the project root.")
    st.stop()

required = {"CustomerID", "Monetary", "Frequency", "Recency", "Segment"}
missing = required - set(rfm.columns)
if missing:
    st.error(f"Your RFM file is missing required columns: {', '.join(sorted(missing))}")
    st.stop()

# ---------- Sidebar ----------
st.sidebar.markdown("## 📊 RFM Analytics")
st.sidebar.caption("Customer Segmentation Platform")
page = st.sidebar.radio(
    "NAVIGATION",
    ["Overview", "Customer Segments", "Customer Explorer", "Business Insights"],
)
st.sidebar.divider()
st.sidebar.caption(f"Records loaded: {len(rfm):,}")
if "SnapshotDay" in rfm.columns and not rfm.empty:
    st.sidebar.caption(f"Snapshot date: {rfm['SnapshotDay'].iloc[0]}")

# ---------- Header ----------
st.markdown('<div class="main-title">RFM Customer Segmentation</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="subtitle">Understand customer value, purchasing behaviour and retention opportunities.</div>',
    unsafe_allow_html=True,
)

# Filters apply throughout the dashboard
countries = sorted(rfm["Country"].dropna().astype(str).unique()) if "Country" in rfm else []
segments = sorted(rfm["Segment"].dropna().astype(str).unique())
with st.sidebar.expander("FILTER DATA", expanded=True):
    st.caption("Leave empty to include all")
    chosen_countries = st.multiselect("Country", countries, default=[])
    chosen_segments = st.multiselect("Customer segment", segments, default=[])

filtered = rfm.copy()
if "Country" in filtered.columns and chosen_countries:
    filtered = filtered[filtered["Country"].astype(str).isin(chosen_countries)]
if chosen_segments:
    filtered = filtered[filtered["Segment"].astype(str).isin(chosen_segments)]

if filtered.empty:
    st.warning("No customers match the selected filters. Change the filters in the sidebar.")
    st.stop()

total_customers = len(filtered)
total_revenue = filtered["Monetary"].sum()
avg_frequency = filtered["Frequency"].mean()
avg_recency = filtered["Recency"].mean()
repeat_count = int((filtered["Frequency"] > 1).sum())
repeat_rate = repeat_count / total_customers * 100 if total_customers else 0
avg_order_value = (
    filtered["AvgOrderValue"].mean()
    if "AvgOrderValue" in filtered.columns
    else (total_revenue / filtered["Frequency"].sum() if filtered["Frequency"].sum() else 0)
)

# ---------- Pages ----------
if page == "Overview":
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Customers", f"{total_customers:,}")
    c2.metric("Customer Revenue", f"₹{total_revenue / 100000:.2f} L")
    c3.metric("Avg. Order Value", f"₹{avg_order_value:,.2f}")
    c4.metric("Repeat Customer Rate", f"{repeat_rate:.1f}%")
    c5.metric("Avg. Recency", f"{avg_recency:.0f} days")

    st.markdown("### Customer and revenue overview")
    left, right = st.columns(2)
    with left:
        segment_counts = filtered["Segment"].value_counts().rename_axis("Segment").reset_index(name="Customers")
        fig = px.pie(
            segment_counts,
            names="Segment",
            values="Customers",
            color="Segment",
            color_discrete_map=SEGMENT_COLOR_MAP,
            hole=0.58,
            title="Customer distribution by segment",
        )
        fig.update_layout(legend_title_text="", margin=dict(t=55, b=10, l=10, r=10), height=380)
        st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG)
    with right:
        if not sales.empty and {"InvoiceDate", "LineTotal"}.issubset(sales.columns):
            monthly = sales.dropna(subset=["InvoiceDate"]).copy()
            monthly["Month"] = monthly["InvoiceDate"].dt.to_period("M").astype(str)
            monthly = monthly.groupby("Month", as_index=False)["LineTotal"].sum()
            fig = px.line(
                monthly,
                x="Month",
                y="LineTotal",
                markers=True,
                title="Monthly revenue trend",
                labels={"LineTotal": "Revenue (₹)"},
            )
            fig.update_traces(line_width=3, line_color="#2563EB")
            fig.update_layout(margin=dict(t=55, b=10, l=10, r=10), xaxis_title="", height=380)
            st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG)
        else:
            st.info("Monthly sales chart is unavailable because fact_sales.csv or its required columns are missing.")

    st.markdown("### Pareto (80/20) revenue concentration")
    pareto_df = (
        filtered[["CustomerID", "Monetary"]]
        .dropna(subset=["Monetary"])
        .sort_values("Monetary", ascending=False)
        .reset_index(drop=True)
    )
    if not pareto_df.empty and pareto_df["Monetary"].sum() > 0:
        pareto_df["CumCustomersPct"] = (pareto_df.index + 1) / len(pareto_df) * 100.0
        pareto_df["CumRevenuePct"] = pareto_df["Monetary"].cumsum() / pareto_df["Monetary"].sum() * 100.0
        top20_rows = pareto_df[pareto_df["CumCustomersPct"] <= 20.0]
        top20_rev_pct = float(top20_rows["CumRevenuePct"].iloc[-1]) if not top20_rows.empty else float(pareto_df["CumRevenuePct"].iloc[0])

        pareto_fig = go.Figure()
        pareto_fig.add_trace(
            go.Scatter(
                x=pareto_df["CumCustomersPct"],
                y=pareto_df["CumRevenuePct"],
                mode="lines",
                name="Cumulative Revenue %",
                line=dict(color="#2563EB", width=3),
                fill="tozeroy",
                fillcolor="rgba(37, 99, 235, 0.12)",
                hovertemplate="Top %{x:.1f}% customers<br>Cumulative Revenue: %{y:.1f}%<extra></extra>",
            )
        )
        pareto_fig.add_vline(
            x=20,
            line_dash="dash",
            line_color="#0D9488",
            annotation_text=f"Top 20% customers → {top20_rev_pct:.1f}% revenue",
            annotation_position="top right",
        )
        pareto_fig.add_hline(
            y=80,
            line_dash="dot",
            line_color="#64748B",
            annotation_text="80% Revenue Benchmark",
            annotation_position="bottom right",
        )
        pareto_fig.update_layout(
            title="Pareto curve: Cumulative revenue % vs. cumulative customer %",
            xaxis_title="Cumulative Customers (% sorted by Monetary descending)",
            yaxis_title="Cumulative Revenue (%)",
            xaxis=dict(range=[0, 100]),
            yaxis=dict(range=[0, 105]),
            margin=dict(t=55, b=20, l=20, r=20),
            showlegend=False,
        )
        st.plotly_chart(pareto_fig, width="stretch", theme=None, config=PLOTLY_CONFIG)

    st.markdown("### RFM metric distributions")
    a, b, c = st.columns(3)
    with a:
        fig = px.histogram(filtered, x="Recency", nbins=25, title="Recency distribution (days)")
        fig.update_traces(marker_color="#2563EB")
        fig.update_yaxes(title_text="Customer Count")
        fig.update_layout(height=320, margin=dict(t=50, b=20, l=20, r=20))
        st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG)
    with b:
        fig = px.histogram(filtered, x="Frequency", nbins=25, title="Purchase frequency")
        fig.update_traces(marker_color="#0D9488")
        fig.update_yaxes(title_text="Customer Count")
        fig.update_layout(height=320, margin=dict(t=50, b=20, l=20, r=20))
        st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG)
    with c:
        fig = px.histogram(filtered, x="Monetary", nbins=25, title="Customer monetary value (₹)")
        fig.update_traces(marker_color="#334155")
        fig.update_yaxes(title_text="Customer Count")
        fig.update_layout(height=320, margin=dict(t=50, b=20, l=20, r=20))
        st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG)

elif page == "Customer Segments":
    st.markdown("### Segment performance")
    summary = filtered.groupby("Segment", as_index=False).agg(
        Customers=("CustomerID", "count"),
        Revenue=("Monetary", "sum"),
        Avg_Frequency=("Frequency", "mean"),
        Avg_Recency=("Recency", "mean"),
    ).sort_values("Revenue", ascending=False)
    summary["Revenue"] = summary["Revenue"].round(2)
    summary["Avg_Frequency"] = summary["Avg_Frequency"].round(2)
    summary["Avg_Recency"] = summary["Avg_Recency"].round(1)

    left, right = st.columns(2)
    with left:
        fig = px.bar(
            summary.sort_values("Customers", ascending=False),
            x="Segment",
            y="Customers",
            color="Segment",
            color_discrete_map=SEGMENT_COLOR_MAP,
            title="Number of customers by segment",
            labels={"Customers": "Customer Count"},
            text_auto=True,
        )
        fig.update_layout(xaxis_title="", yaxis_title="Customer Count", xaxis_tickangle=-25, showlegend=False)
        st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG)
    with right:
        fig = px.bar(
            summary,
            x="Segment",
            y="Revenue",
            color="Segment",
            color_discrete_map=SEGMENT_COLOR_MAP,
            title="Revenue by segment",
            labels={"Revenue": "Revenue (₹)"},
            text_auto=".2s",
        )
        fig.update_layout(xaxis_title="", yaxis_title="Revenue (₹)", xaxis_tickangle=-25, showlegend=False)
        st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG)

    st.dataframe(
        summary,
        width="stretch",
        hide_index=True,
        column_config={
            "Customers": st.column_config.NumberColumn("Customer Count", format="%d"),
            "Revenue": st.column_config.NumberColumn("Revenue", format="₹%.2f"),
            "Avg_Frequency": st.column_config.NumberColumn("Avg Frequency", format="%.2f"),
            "Avg_Recency": st.column_config.NumberColumn("Avg Recency (days)", format="%.1f"),
        },
    )

elif page == "Customer Explorer":
    st.markdown("### Search and explore customers")
    search = st.text_input("Search by customer name, ID or email")
    view = filtered.copy()
    if search:
        mask = view["CustomerID"].astype(str).str.contains(search, case=False, na=False)
        if "CustomerName" in view:
            mask |= view["CustomerName"].astype(str).str.contains(search, case=False, na=False)
        if "Email" in view:
            mask |= view["Email"].astype(str).str.contains(search, case=False, na=False)
        view = view[mask]

    min_recency = int(view["Recency"].min()) if not view.empty else 0
    max_recency = int(view["Recency"].max()) if not view.empty else 0
    if max_recency > min_recency:
        recency_range = st.slider("Recency range (days)", min_recency, max_recency, (min_recency, max_recency))
        view = view[view["Recency"].between(*recency_range)]

    display_cols = [c for c in [
        "CustomerID", "CustomerName", "Email", "Country", "Segment",
        "Recency", "Frequency", "Monetary", "RFM_Code"
    ] if c in view.columns]
    sorted_view = view[display_cols].sort_values("Monetary", ascending=False)

    # One-click campaign CSV export directly above the filtered customer table
    info_col, export_col = st.columns([3, 1])
    with info_col:
        st.caption(f"{len(sorted_view):,} customer(s) found")
    with export_col:
        campaign_csv = sorted_view.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇ Export Campaign CSV",
            campaign_csv,
            "filtered_campaign_customers.csv",
            "text/csv",
            width="stretch",
        )

    st.dataframe(
        sorted_view,
        width="stretch",
        hide_index=True,
        column_config={
            "Monetary": st.column_config.NumberColumn("Monetary", format="₹%.2f"),
        },
    )

elif page == "Business Insights":
    st.markdown("### Actionable customer insights")
    segment_summary = filtered.groupby("Segment").agg(
        Customers=("CustomerID", "count"), Revenue=("Monetary", "sum")
    ).sort_values("Revenue", ascending=False)
    top_segment = segment_summary.index[0]
    top_row = segment_summary.iloc[0]
    at_risk_names = [s for s in segments if "risk" in s.lower() or "hibernat" in s.lower()]
    at_risk = filtered[filtered["Segment"].isin(at_risk_names)]
    champions = filtered[filtered["Segment"].str.contains("champion", case=False, na=False)]

    x, y = st.columns(2)
    x.metric("Highest revenue segment", str(top_segment))
    y.metric("Revenue from that segment", f"₹{top_row['Revenue']:,.0f}")

    st.markdown("#### Suggested actions")
    st.info(
        f"**Protect your {top_segment} segment.** It contributes ₹{top_row['Revenue']:,.0f} "
        f"from {int(top_row['Customers']):,} customers. Consider loyalty rewards and early access offers."
    )
    if not at_risk.empty:
        st.warning(
            f"**Retention opportunity:** {len(at_risk):,} customers are in segments labelled At Risk "
            "or Hibernating. Consider win-back emails, personalised offers and feedback campaigns."
        )
    if not champions.empty:
        st.success(
            f"**Reward high-value customers:** {len(champions):,} Champions are present in the filtered data. "
            "Consider VIP benefits, referral rewards and exclusive launches."
        )
    if "IsRepeatCustomer" in filtered.columns:
        one_time = int((filtered["Frequency"] <= 1).sum())
        st.info(
            f"**Increase repeat purchases:** {one_time:,} customers have made only one purchase. "
            "Use follow-up campaigns, product recommendations and second-purchase incentives."
        )

    st.markdown("#### Interactive Win-Back ROI Simulator")
    sim_left, sim_right = st.columns(2)
    with sim_left:
        conversion_rate_pct = st.slider(
            "Estimated Win-Back Conversion Rate (%)",
            min_value=1,
            max_value=50,
            value=10,
            step=1,
        )
    with sim_right:
        avg_discount_pct = st.slider(
            "Average Discount Offered (%)",
            min_value=0,
            max_value=50,
            value=15,
            step=1,
        )

    target_pool_count = len(at_risk)
    target_pool_revenue = float(at_risk["Monetary"].sum()) if target_pool_count else 0.0
    projected_recovered_customers = int(round(target_pool_count * (conversion_rate_pct / 100.0)))
    gross_recovered_revenue = target_pool_revenue * (conversion_rate_pct / 100.0)
    net_recovered_revenue = gross_recovered_revenue * (1.0 - avg_discount_pct / 100.0)

    r1, r2, r3 = st.columns(3)
    r1.metric("Target Pool (At Risk + Hibernating)", f"{target_pool_count:,}")
    r2.metric("Projected Recovered Customers", f"{projected_recovered_customers:,}")
    r3.metric("Net Recovered Revenue", f"₹{net_recovered_revenue:,.2f}")
    st.caption(
        f"Based on ₹{target_pool_revenue:,.2f} historical spend across At Risk and Hibernating / One-Time "
        f"customers at {conversion_rate_pct}% conversion less {avg_discount_pct}% average discount."
    )

    st.markdown("#### Segment revenue contribution")
    contribution = segment_summary.reset_index()
    contribution["Revenue Share (%)"] = contribution["Revenue"] / contribution["Revenue"].sum() * 100
    fig = px.bar(
        contribution,
        x="Segment",
        y="Revenue Share (%)",
        color="Segment",
        color_discrete_map=SEGMENT_COLOR_MAP,
        title="Share of revenue by customer segment",
        text_auto=".1f",
    )
    fig.update_layout(xaxis_title="", xaxis_tickangle=-25, showlegend=False)
    st.plotly_chart(fig, width="stretch", theme=None, config=PLOTLY_CONFIG)

st.divider()
st.caption("RFM Customer Segmentation | Data source: project CSV outputs | Built with Streamlit and Plotly")
