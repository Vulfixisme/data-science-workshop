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
from viz_style import BAD, GOOD, GREY, INK_2, SEGMENT_COLORS  # noqa: E402

st.set_page_config(page_title="Telco Sales Dashboard", layout="wide")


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
    return f"Rp {int(v / 1e5 + 0.5) / 10:,.1f}M"


def pct(new: float, old: float) -> str | None:
    return None if not old else f"{(new / old - 1) * 100:+.1f}% vs Q1"


def style(fig: go.Figure, height: int = 300) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=30, b=0), plot_bgcolor="white",
                      font=dict(color=INK_2), legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, title=None),
                      hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(gridcolor="#ececec", title=None, zeroline=False)
    return fig


df = load_data()
SEGMENTS = ["Retail", "SME", "Corporate"]
CITIES = sorted(df["city"].unique())
CATEGORIES = sorted(df["category"].unique())


def card(title: str):
    box = st.container(border=True)
    box.markdown(f"**{title}**")
    return box


# ------------------------------------------------------------------ sidebar filters
with st.sidebar:
    st.header("Filters")
    first, last = df["transaction_date"].min().date(), df["transaction_date"].max().date()
    date_range = st.date_input("Period", (first, last), min_value=first, max_value=last)
    segments = st.multiselect("Segment", SEGMENTS, default=SEGMENTS)
    cities = st.multiselect("City", CITIES, default=CITIES)
    categories = st.multiselect("Category", CATEGORIES, default=CATEGORIES)
    st.divider()
    st.caption("Data: synthetic sales data from a data pipeline workshop. "
               "[Source code](https://github.com/Vulfixisme/data-science-workshop)")

start, end = (date_range if isinstance(date_range, tuple) and len(date_range) == 2 else (date_range, date_range))
d = df[df["transaction_date"].between(pd.Timestamp(start), pd.Timestamp(end))
       & df["segment"].isin(segments) & df["city"].isin(cities) & df["category"].isin(categories)]

st.title("Telco Sales Dashboard")
st.caption(f"{start:%d %b %Y} to {end:%d %b %Y} · {len(d):,} transactions shown")

if d.empty:
    st.warning("No transactions match the selected filters.")
    st.stop()

# ------------------------------------------------------------------ KPI cards (Q2 vs Q1 delta)
q1, q2 = d[d["quarter"] == "Q1"], d[d["quarter"] == "Q2"]
both = len(q1) > 0 and len(q2) > 0
tpc = lambda x: len(x) / x["customer_id"].nunique() if len(x) else 0  # noqa: E731
kpis = [
    ("Revenue (Rp)", f"{int(d['total_amount'].sum() / 1e5 + 0.5) / 10:,.1f}M", pct(q2["total_amount"].sum(), q1["total_amount"].sum()) if both else None),
    ("Transactions", f"{len(d):,}", pct(len(q2), len(q1)) if both else None),
    ("Active customers", f"{d['customer_id'].nunique()}", pct(q2["customer_id"].nunique(), q1["customer_id"].nunique()) if both else None),
    ("Avg order value (Rp)", f"{d['total_amount'].mean()/1e3:,.0f}k", pct(q2["total_amount"].mean(), q1["total_amount"].mean()) if both else None),
    ("Orders per customer", f"{tpc(d):.1f}", pct(tpc(q2), tpc(q1)) if both else None),
]
for col, (label, value, delta) in zip(st.columns(5), kpis):
    col.metric(label, value, delta, border=True)

# ------------------------------------------------------------------ trend + segment
c1, c2 = st.columns([1.7, 1])
with c1:
    box = card("Monthly revenue by segment")
    monthly = d.groupby(["month", "segment"], as_index=False)["total_amount"].sum()
    fig = px.bar(monthly, x="month", y="total_amount", color="segment", color_discrete_map=SEGMENT_COLORS,
                 category_orders={"segment": SEGMENTS})
    fig.update_traces(marker_line_color="white", marker_line_width=1.5,
                      hovertemplate="%{x|%b %Y}<br>%{fullData.name}: Rp %{y:,.0f}<extra></extra>")
    fig.update_xaxes(dtick="M1", tickformat="%b")
    fig.update_yaxes(tickprefix="Rp ")
    box.plotly_chart(style(fig), width="stretch")

with c2:
    box = card("Revenue per customer by segment")
    seg = d.groupby("segment").agg(revenue=("total_amount", "sum"), customers=("customer_id", "nunique")).reindex(
        [s for s in SEGMENTS if s in segments]).dropna()
    seg["per_customer"] = seg["revenue"] / seg["customers"]
    fig = go.Figure(go.Bar(x=seg.index, y=seg["per_customer"], marker_color=[SEGMENT_COLORS[s] for s in seg.index],
                           text=[idr(v) for v in seg["per_customer"]], textposition="outside", width=0.55,
                           customdata=seg[["revenue", "customers"]],
                           hovertemplate="%{x}<br>Revenue per customer: Rp %{y:,.0f}<br>Total: Rp %{customdata[0]:,.0f}"
                                         "<br>Customers: %{customdata[1]}<extra></extra>"))
    fig.update_yaxes(showticklabels=False, showgrid=False, range=[0, seg["per_customer"].max() * 1.25])
    box.plotly_chart(style(fig).update_layout(margin=dict(t=10)), width="stretch")


# ------------------------------------------------------------------ comparative: city + product
def qoq_bar(frame: pd.DataFrame, dim: str) -> go.Figure:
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
    fig.update_xaxes(range=[-lim, lim], ticksuffix="%", showgrid=True, gridcolor="#ececec")
    fig.update_yaxes(showgrid=False)
    return style(fig).update_layout(margin=dict(t=10))


c3, c4 = st.columns(2)
with c3:
    box = card("Revenue change by city, Q2 vs Q1")
    if both:
        box.plotly_chart(qoq_bar(d, "city"), width="stretch")
    else:
        box.info("Choose a period that covers both quarters to see this comparison.")
with c4:
    box = card("Revenue change by product, Q2 vs Q1")
    if both:
        box.plotly_chart(qoq_bar(d, "product_name"), width="stretch")
    else:
        box.info("Choose a period that covers both quarters to see this comparison.")

# ------------------------------------------------------------------ top customers + notes
c5, c6 = st.columns([1.7, 1])
with c5:
    box = card("Top 10 customers")
    top = (d.groupby(["customer_id", "customer_name", "segment"], as_index=False)
             .agg(revenue=("total_amount", "sum"), orders=("transaction_id", "count"))
             .sort_values("revenue", ascending=False).head(10))
    top["share"] = top["revenue"] / d["total_amount"].sum() * 100
    box.dataframe(
        top, hide_index=True, width="stretch",
        column_config={
            "customer_id": "ID", "customer_name": "Customer", "segment": "Segment", "orders": "Orders",
            "revenue": st.column_config.NumberColumn("Revenue (Rp)", format="localized"),
            "share": st.column_config.ProgressColumn("Share of revenue", format="%.1f%%",
                                                     min_value=0, max_value=float(top["share"].max())),
        },
    )
with c6:
    box = card("Notes (all data, no filters)")
    box.markdown(
        """
- Q2 revenue was 12.1% lower than Q1. There were 13% fewer orders, but order size stayed the same.
- April fell 48% from March. There is no data for 1 to 3 April.
- All 59 Q1 customers bought again in Q2, but 39 of 60 ordered less often.
- Malang grew 60%. Surabaya fell 27%, Batu 65% and Pasuruan 75%.
- Device sales fell 28%, mostly Router WiFi.
- SME customers spend the most per customer, Corporate the least.
"""
    )

with st.expander("Show filtered transactions"):
    st.dataframe(d.drop(columns=["source_quarter"]), hide_index=True, width="stretch")
    st.download_button("Download CSV", d.to_csv(index=False).encode("utf-8"), "sales_filtered.csv", "text/csv")
