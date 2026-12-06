# Telco Sales Analysis (Jan to Jun 2026)

I analysed six months of sales data from a small internet provider in East Java to find out why revenue dropped in Q2. The project covers the whole flow: pulling data from an API, cleaning it in pandas, loading it into DuckDB, answering questions with SQL, and building a Streamlit dashboard.

![Dashboard](images/dashboard_overview.png)

The data comes from a data pipeline workshop I attended (credit at the bottom). The workshop only asked for Q2. I combined Q1 and Q2 so I could compare the two quarters.

## Questions

1. How did revenue change from January to June, and why was Q2 lower than Q1?
2. Which customer segment (Retail, SME, Corporate) brings in the most money?
3. Which cities and products went up or down?
4. Who are the biggest customers, and does the business depend on a few of them?
5. Did we lose customers, or did customers just buy less often?

## Data

| File | Raw rows | After cleaning |
|---|---|---|
| Q1 transactions (`api/static/sales_page_*.json`) | 304 | 300 |
| Q2 transactions (`api/static/sales_q2_page_*.json`) | 264 | 260 |
| Customers (`api/static/customers.json`) | 64 | 60 |

The API returns pages of 100 rows, so the extract step loops through the pages until `has_next` is false. CSV copies are in `data/raw/`.

The data is synthetic. The workshop added the quality problems on purpose, and that limits how much the business conclusions mean (see Limitations).

## Cleaning

| Problem | Rows | What I did |
|---|---|---|
| Exact duplicate transactions | 8 | Dropped them |
| Dates in two formats (`2026-03-02` and `02/03/2026`) | 61 | Parsed both formats |
| City names like `malang`, ` Malang`, `MALANG` | 352 | Trimmed spaces and used title case |
| Empty quantity | 24 | Filled with 1 |
| Negative unit price | 15 | Took the absolute value |
| Same customer ID twice with different name casing | 4 | Kept one row |
| Segment spelled several ways (`sme`, `Retail `) | 41 | Mapped to Retail, SME or Corporate |

Two of these needed a decision:

- **Negative prices.** I checked whether they could be refunds. Each product has only one list price, and the negative values are that same price with a minus sign, so I treated them as typos.
- **Empty quantity.** Filling with 1 is an assumption. If those 24 orders were really 3 units each, total revenue would be 6.9% higher.

I checked the cleaned data against the totals the workshop published (for example 300 Q1 rows and Rp 35,850,000 revenue in January). Everything matched.

I also found something the workshop didn't mention: some different customer IDs share the same company name. C006 and C011 (PT Berkah Sentosa) even have the same segment and join date. I kept them as separate customers because I can't confirm they are duplicates.

## Findings

![Monthly revenue](images/monthly_revenue.png)

**Q2 revenue was 12.1% lower than Q1** (Rp 128.7M vs Rp 146.4M). The number of transactions fell 13.3%, but the average order value stayed about the same (+1.5%). So the drop came from fewer orders.

**April was the worst month**, down 48% from March. Sales recovered in May and June, but June was still below March. There are no transactions at all on 1 to 3 April, which looks like missing data, so part of the April drop may not be real.

**No customers left.** All 59 customers who bought in Q1 also bought in Q2. But 39 of the 60 customers placed fewer orders.

![Change by city](images/city_change.png)

**Malang grew 60% and every other city declined.** Batu and Pasuruan lost about two thirds of their revenue. A chi-square test shows this shift is unlikely to be random (p < 0.001), and 20 of the 33 customers in Malang spent more in Q2.

**Device sales fell 28%**, mostly Router WiFi (down 43%). Customers also moved from the 50 Mbps plan to the 20 Mbps plan, but that change isn't statistically significant (p = 0.07), so I'd only keep an eye on it.

![Segments](images/segment_overview.png)

**Retail brings in 58.5% of revenue.** SME customers spend the most per customer (Rp 4.9M). Corporate customers spend the least per customer (Rp 3.7M), which I didn't expect. There are only 7 Corporate customers, though.

**Revenue is spread across many customers.** The top 10 customers make up 27.6% of revenue, so losing one big customer wouldn't hurt much.

## Recommendations

1. Check the source system for 1 to 3 April before reporting April numbers.
2. Compare the declining cities with Malang (sales staff, partners, promotions in Q2) to find what Malang did differently.
3. Contact the 39 customers who ordered less in Q2. Bandwidth upgrades were the one service that grew (+18%), so that's a reasonable offer.
4. Offer routers and mesh access points as a bundle with new or upgraded internet plans.
5. Look at what Corporate customers are offered. They currently spend less than SME customers.

More detail is in [reports/insights.md](reports/insights.md).

## Dashboard

The Streamlit app in `dashboard/app.py` shows revenue, transactions, active customers, average order value and orders per customer, each compared with Q1. You can filter by date, segment, city and product category.

![Dashboard filtered to SME](images/dashboard_filtered_sme.png)

## Limitations

- The data is synthetic, so the recommendations show how I would use the analysis, not facts about a real company.
- 560 transactions and only 7 Corporate customers is a small sample. I mark the results that aren't statistically significant.
- There is no cost or margin data, so I can only talk about revenue, not profit.
- Two quarters isn't enough to tell seasonality from a real trend.

## How to run

```bash
git clone https://github.com/Vulfixisme/data-science-workshop.git
cd data-science-workshop
python -m venv .venv
.venv\Scripts\activate          # on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python src/pipeline.py          # builds data/warehouse.duckdb
jupyter lab notebooks/          # run 01, 02, 03 in order
streamlit run dashboard/app.py
```

You don't need a database server or any passwords.

## Files

```
api/static/        source data as paginated JSON
data/raw/          raw CSV copies
data/processed/    cleaned tables and the cleaning log
src/pipeline.py    extract, clean, load
notebooks/         01 cleaning, 02 EDA, 03 SQL
sql/analysis.sql   the SQL queries used in notebook 03
dashboard/app.py   Streamlit dashboard
reports/           findings and recommendations
images/            charts and screenshots
workshop/          original workshop material
```

## Credits

The data, the mock API and the original exercise come from the workshop "Membangun Data Pipeline Sederhana: dari API ke Dashboard" (17 October 2026) by Aisah Alfiyatus Ramadhanti. The original material is in `workshop/`.
