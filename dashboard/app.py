"""
Telco Sales Dashboard (Jan-Jun 2026) - Streamlit

Run from the repository root:
    python src/pipeline.py          # builds data/warehouse.duckdb (first time only)
    streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "src"))
import pipeline  # noqa: E402
from viz_style import AQUA, BAD, BLUE, GOOD, GREY, INK_2, ORANGE, SEGMENT_COLORS  # noqa: E402

st.set_page_config(page_title="Telco Sales Dashboard", page_icon="📶", layout="wide")


@st.cache_data
def load_data() -> pd.DataFrame:
    if not pipeline.DB_PATH.exists():
        pipeline.run()
    with duckdb.connect(str(pipeline.DB_PATH), read_only=True) as con:
        df = con.sql("SELECT * FROM sales_enriched").df()
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    df["month"] = pd.to_datetime(df["month"])
    return df


def idr(v: float) -> str:
    return f"Rp {v/1e6:,.1f}M"


def pct(new: float, old: float) -> str | None:
    return None if not old else f"{(new / old - 1) * 100:+.1f}% vs Q1"


def style(fig: go.Figure, height: int = 320) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=70, b=10), plot_bgcolor="white",
                      font=dict(color=INK_2), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, title=None),
                      hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(gridcolor="#ececec", title=None, zeroline=False)
    return fig


df = load_data()

# ------------------------------------------------------------------ filters (one row, above the charts)
st.title("📶 Telco Sales Dashboard · Jan–Jun 2026")
st.caption("Regional internet provider, East Java · synthetic workshop data · source: `data/warehouse.duckdb`")

f1, f2, f3, f4 = st.columns([1.4, 1, 1, 1])
date_range = f1.date_input("Period", (df["transaction_date"].min().date(), df["transaction_date"].max().date()),
                           min_value=df["transaction_date"].min().date(), max_value=df["transaction_date"].max().date())
segments = f2.multiselect("Segment", ["Retail", "SME", "Corporate"], default=["Retail", "SME", "Corporate"])
cities = f3.multiselect("City", sorted(df["city"].unique()), default=sorted(df["city"].unique()))
categories = f4.multiselect("Category", sorted(df["category"].unique()), default=sorted(df["category"].unique()))

start, end = (date_range if isinstance(date_range, tuple) and len(date_range) == 2 else (date_range, date_range))
d = df[df["transaction_date"].between(pd.Timestamp(start), pd.Timestamp(end))
       & df["segment"].isin(segments) & df["city"].isin(cities) & df["category"].isin(categories)]

if d.empty:
    st.warning("No transactions match the selected filters.")
    st.stop()

# ------------------------------------------------------------------ KPI cards (Q2 vs Q1 delta)
q1, q2 = d[d["quarter"] == "Q1"], d[d["quarter"] == "Q2"]
k = st.columns(5)
k[0].metric("Revenue", idr(d["total_amount"].sum()), pct(q2["total_amount"].sum(), q1["total_amount"].sum()))
k[1].metric("Transactions", f"{len(d):,}", pct(len(q2), len(q1)))
k[2].metric("Active customers", d["customer_id"].nunique(), pct(q2["customer_id"].nunique(), q1["customer_id"].nunique()))
k[3].metric("Avg order value", f"Rp {d['total_amount'].mean()/1e3:,.0f}k",
            pct(q2["total_amount"].mean(), q1["total_amount"].mean()) if len(q1) and len(q2) else None)
tpc = lambda x: len(x) / x["customer_id"].nunique() if len(x) else 0  # noqa: E731
k[4].metric("Orders per customer", f"{tpc(d):.1f}", pct(tpc(q2), tpc(q1)) if len(q1) and len(q2) else None)
st.caption("Deltas compare Q2 with Q1 inside the current filter.")

# ------------------------------------------------------------------ trend + segment
c1, c2 = st.columns([1.6, 1])
monthly = d.groupby(["month", "segment"], as_index=False)["total_amount"].sum()
fig = px.bar(monthly, x="month", y="total_amount", color="segment", color_discrete_map=SEGMENT_COLORS,
             category_orders={"segment": ["Retail", "SME", "Corporate"]},
             labels={"total_amount": "Revenue", "month": "Month", "segment": "Segment"},
             title="Monthly revenue by segment")
fig.update_traces(marker_line_color="white", marker_line_width=1.5,
                  hovertemplate="%{x|%b %Y}<br>%{fullData.name}: Rp %{y:,.0f}<extra></extra>")
fig.update_xaxes(dtick="M1", tickformat="%b")
c1.plotly_chart(style(fig), width="stretch")

seg = d.groupby("segment").agg(revenue=("total_amount", "sum"), customers=("customer_id", "nunique")).reindex(
    [s for s in ["Retail", "SME", "Corporate"] if s in segments]).dropna()
seg["per_customer"] = seg["revenue"] / seg["customers"]
fig = go.Figure(go.Bar(x=seg.index, y=seg["per_customer"], marker_color=[SEGMENT_COLORS[s] for s in seg.index],
                       text=[idr(v) for v in seg["per_customer"]], textposition="outside",
                       customdata=seg[["revenue", "customers"]],
                       hovertemplate="%{x}<br>Revenue per customer: Rp %{y:,.0f}<br>Total: Rp %{customdata[0]:,.0f}"
                                     "<br>Customers: %{customdata[1]}<extra></extra>"))
fig.update_yaxes(showticklabels=False, range=[0, seg["per_customer"].max() * 1.25])
c2.plotly_chart(style(fig.update_layout(title="Revenue per customer by segment")), width="stretch")

# ------------------------------------------------------------------ comparative: city + product
c3, c4 = st.columns(2)


def qoq_bar(frame: pd.DataFrame, dim: str, title: str):
    t = frame.pivot_table(index=dim, columns="quarter", values="total_amount", aggfunc="sum").reindex(columns=["Q1", "Q2"]).fillna(0)
    t = t[t["Q1"] > 0]
    t["change"] = (t["Q2"] / t["Q1"] - 1) * 100
    t = t.sort_values("change")
    fig = go.Figure(go.Bar(y=t.index, x=t["change"], orientation="h",
                           marker_color=[GOOD if v > 0 else BAD for v in t["change"]],
                           text=[f"{v:+.0f}%" for v in t["change"]], textposition="outside",
                           customdata=t[["Q1", "Q2"]],
                           hovertemplate="%{y}<br>Q1: Rp %{customdata[0]:,.0f}<br>Q2: Rp %{customdata[1]:,.0f}"
                                         "<br>Change: %{x:+.1f}%<extra></extra>"))
    fig.add_vline(x=0, line_color=GREY)
    lim = max(abs(t["change"]).max() * 1.3, 10)
    fig.update_xaxes(range=[-lim, lim], ticksuffix="%")
    return style(fig.update_layout(title=title))


if d["quarter"].nunique() == 2:
    c3.plotly_chart(qoq_bar(d, "city", "Revenue change Q2 vs Q1 by city"), width="stretch")
    c4.plotly_chart(qoq_bar(d, "product_name", "Revenue change Q2 vs Q1 by product"), width="stretch")
else:
    c3.info("Select a period covering both quarters to compare Q2 with Q1.")

# ------------------------------------------------------------------ top customers + insights
c5, c6 = st.columns([1.3, 1])
top = (d.groupby(["customer_id", "customer_name", "segment"], as_index=False)
         .agg(revenue=("total_amount", "sum"), orders=("transaction_id", "count"))
         .sort_values("revenue", ascending=False).head(10))
top["share"] = top["revenue"] / d["total_amount"].sum() * 100
c5.subheader("Top 10 customers")
c5.dataframe(
    top, hide_index=True, width="stretch",
    column_config={
        "customer_id": "ID", "customer_name": "Customer", "segment": "Segment", "orders": "Orders",
        "revenue": st.column_config.NumberColumn("Revenue (Rp)", format="localized"),
        "share": st.column_config.NumberColumn("Share of revenue", format="%.1f%%"),
    },
)

c6.subheader("Key insights (full data)")
c6.markdown(
    """
- **Q2 revenue −12.1%** vs Q1, driven by **13% fewer orders**; average order value was flat.
- **April fell 48%** month-over-month; 1–3 April have no sales, so check data completeness.
- **No churn**: all 59 Q1 customers bought again, but **39 of 60 ordered less often**.
- **Malang +60%** and is now #1; Surabaya −27%, Batu −65%, Pasuruan −75%.
- **Devices −28%** (Router WiFi −43%), the weakest category.
- **SME** has the highest revenue per customer; **Corporate** the lowest.
"""
)

with st.expander("Data table (filtered)"):
    st.dataframe(d.drop(columns=["source_quarter"]), hide_index=True, width="stretch")
    st.download_button("Download CSV", d.to_csv(index=False).encode("utf-8"), "sales_filtered.csv", "text/csv")
