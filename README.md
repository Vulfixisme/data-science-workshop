# Telco Sales & Customer Segment Analysis · Jan–Jun 2026

**End-to-end data analyst project: paginated API → pandas cleaning → DuckDB warehouse → SQL analysis → Streamlit dashboard → business recommendations.**

![Dashboard overview](images/dashboard_overview.png)

## TL;DR

A regional internet provider in East Java saw **Q2 revenue fall 12.1%** versus Q1. This project finds that the drop came from **customers ordering less often (−13% transactions)**, not from churn or smaller orders. It was concentrated in **April**, in **four of five cities** (Malang grew +60%), and in **device sales** (−28%). It ends with six prioritised, evidence-linked recommendations.

| Skill shown | Where |
|---|---|
| Data collection from a paginated API | [`src/pipeline.py`](src/pipeline.py) |
| Data cleaning with a logged, validated rule set | [`notebooks/01_data_cleaning.ipynb`](notebooks/01_data_cleaning.ipynb) |
| EDA, statistical testing (chi-square, Mann-Whitney, Wilcoxon) | [`notebooks/02_eda.ipynb`](notebooks/02_eda.ipynb) |
| SQL: JOIN, CASE WHEN, subqueries, CTEs, window functions | [`sql/analysis.sql`](sql/analysis.sql) · [`notebooks/03_sql_analysis.ipynb`](notebooks/03_sql_analysis.ipynb) |
| Interactive dashboard (KPI cards, trend, comparisons, filters) | [`dashboard/app.py`](dashboard/app.py) |
| Business insights & recommendations | [`reports/insights.md`](reports/insights.md) |

---

## 1. Business problem

Management sees that Q2 2026 revenue is below Q1 and wants to know **why, where, and what to do about it** before planning Q3.

| # | Business question | KPIs |
|---|---|---|
| BQ1 | How did revenue develop Jan–Jun, and was the Q2 change driven by fewer or smaller orders? | Revenue, transactions, average order value (AOV), MoM % |
| BQ2 | Which customer segment is most valuable, and how is each trending? | Revenue share, revenue per customer, QoQ % |
| BQ3 | Which cities and products grew or declined? | Revenue by city/product, QoQ % |
| BQ4 | Who are the top customers, and how concentrated is revenue? | Top-10 share, customers needed for 80% of revenue |
| BQ5 | Are we losing customers or losing purchase frequency? | Active customers, orders per customer |

## 2. Data

| Table | Rows (raw → clean) | Description |
|---|---|---|
| Transactions Q1 | 304 → 300 | `api/static/sales_page_{1..4}.json` |
| Transactions Q2 | 264 → 260 | `api/static/sales_q2_page_{1..3}.json` |
| Customers | 64 → 60 | `api/static/customers.json` (segment: Retail / SME / Corporate) |

The data is **synthetic**. It comes from the *Simple Data Pipeline* workshop (see [Credits](#credits)), which deliberately injected quality issues. CSV copies are in [`data/raw/`](data/raw). The full data dictionary is in [notebook 01](notebooks/01_data_cleaning.ipynb) (section 5).

## 3. Approach

```
api/static/*.json ──extract──▶ pandas ──transform──▶ DuckDB (data/warehouse.duckdb) ──▶ SQL / notebooks / Streamlit
   (paginated)                (9 logged rules,        tables: sales_clean, customers_clean,
                               9 validation checks)    sales_enriched, cleaning_log
```

**Cleaning** (full log in [`data/processed/cleaning_log.csv`](data/processed/cleaning_log.csv)):

| Issue | Rows | Rule |
|---|---|---|
| Exact duplicate transactions | 8 | dropped |
| Mixed date formats (`DD/MM/YYYY`) | 61 | parsed both formats |
| Inconsistent city spelling (`malang`, ` MALANG`) | 352 | trimmed + Title Case → 5 cities |
| Missing quantity | 24 | imputed 1 (sensitivity: at most +6.9% revenue) |
| Negative unit price | 15 | absolute value (verified: same list price, not refunds) |
| Duplicate customer IDs | 4 | kept first (identical attributes) |
| Segment spelling variants | 41 | mapped to Retail / SME / Corporate |

The result is validated against control totals published with the workshop (e.g. 300 Q1 rows, January revenue Rp 35,850,000). The cleaning also surfaced an issue the workshop did not flag: **different customer IDs that share a company name**. These are kept separate and listed as a limitation instead of being merged on a guess.

## 4. Key findings

![Monthly revenue](images/monthly_revenue.png)

1. **Q2 −12.1% is a volume problem.** Transactions −13.3%, AOV +1.5% (order-value distributions not different, Mann-Whitney p = 0.88).
2. **April collapsed −48% MoM**, then recovered to 93% of the March level by June. 1–3 April have no records at all; this needs a data-completeness check.
3. **No churn, but lower frequency.** All 59 Q1 customers bought again; 39 of 60 ordered less often (Wilcoxon p = 0.049).

![City change](images/city_change.png)

4. **Malang +60% became #1**, while Surabaya (−27%), Batu (−65%) and Pasuruan (−75%) declined. This shift is statistically significant (chi-square p < 0.001) and broad-based.
5. **Devices −28%** (Router WiFi −43%). Within internet plans, demand moved from 50 Mbps to 20 Mbps, but this is *not yet significant* (p = 0.07).

![Segments](images/segment_overview.png)

6. **Retail is 58.5% of revenue; SME earns the most per customer; Corporate the least**, an unusual result that suggests the corporate offering is under-monetised.
7. **Revenue is not concentrated**: the top 10 customers hold only 27.6%.

## 5. Recommendations

| Priority | Action | Success metric |
|---|---|---|
| 1 | Verify 1–3 April data completeness before reporting | Gap explained / back-filled |
| 2 | Diagnose the 4 declining cities against Malang (coverage, partners, campaigns) | Surabaya back to ≈ Rp 19.6M/month |
| 3 | Re-activate the 39 "buying less often" customers with upgrade offers | ≥ 5 orders per active customer per quarter |
| 4 | Bundle routers / mesh APs with new and upgraded plans | Device share back to 26% |
| 5 | Review the Corporate proposition before investing in acquisition | Revenue per corporate customer ≥ SME |
| 6 | Monitor the 20 vs 50 Mbps mix; act only if it persists in Q3 | Shift significant over 2 quarters |

Full reasoning, confidence levels and evidence links: [`reports/insights.md`](reports/insights.md).

## 6. Dashboard

`dashboard/app.py` (Streamlit + Plotly) reads the DuckDB warehouse and offers:

- **KPI cards**: revenue, transactions, active customers, AOV and orders per customer, each with a Q2-vs-Q1 delta
- **Trend**: monthly revenue by segment
- **Comparisons**: revenue per customer by segment, and Q2-vs-Q1 change by city and by product
- **Filters**: period, segment, city, category, plus a top-10 customer table and CSV export

| Filtered to the SME segment |
|---|
| ![Dashboard filtered to SME](images/dashboard_filtered_sme.png) |

## 7. Limitations

- **Synthetic data** from a teaching workshop; recommendations demonstrate the decision process, not facts about a real company.
- **Small sample** (560 transactions, 7 corporate customers): non-significant differences are labelled as such.
- **Revenue only**: no cost, margin, marketing or competitor data, so profitability cannot be assessed.
- **Two quarters only**: seasonality cannot be separated from trend.
- **Assumptions**: 24 imputed quantities; possible duplicate customers under different IDs.

## 8. How to run

```bash
git clone https://github.com/Vulfixisme/data-science-workshop.git
cd data-science-workshop
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

python src/pipeline.py            # extract → clean → load into data/warehouse.duckdb
jupyter lab notebooks/            # 01 → 02 → 03
streamlit run dashboard/app.py    # interactive dashboard
```

No database server and no credentials are needed.

## 9. Repository structure

```
├── api/static/          paginated JSON "API" (source system)
├── data/
│   ├── raw/             raw CSV copies of the source data
│   └── processed/       cleaned tables + cleaning log (generated)
├── src/
│   ├── pipeline.py      extract / transform / load + validation
│   └── viz_style.py     shared chart palette
├── notebooks/
│   ├── 01_data_cleaning.ipynb
│   ├── 02_eda.ipynb
│   └── 03_sql_analysis.ipynb
├── sql/analysis.sql     12 business queries (CTE, window functions, CASE WHEN, subqueries)
├── dashboard/app.py     Streamlit dashboard
├── reports/insights.md  findings, recommendations, limitations
├── images/              charts and dashboard screenshots
└── workshop/            original workshop material (archived, see Credits)
```

## Credits

The dataset, mock API and pipeline exercise come from the workshop **"Membangun Data Pipeline Sederhana: dari API ke Dashboard"** (17 October 2026) by **Aisah Alfiyatus Ramadhanti**. The original material is preserved in [`workshop/`](workshop/). The cleaning pipeline, statistical analysis, SQL analysis, dashboard and recommendations in this repository extend the workshop's mini project from Q2 only to the full half-year.
