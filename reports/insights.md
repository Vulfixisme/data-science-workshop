# Business Insights & Recommendations

**Scope:** 560 transactions, 60 customers, 5 cities, 7 products · 1 Jan – 30 Jun 2026
**Audience:** Head of Sales / Commercial team
**Evidence:** every number below is produced by [`notebooks/02_eda.ipynb`](../notebooks/02_eda.ipynb) and reproduced in [`sql/analysis.sql`](../sql/analysis.sql).

---

## Executive summary

Revenue for H1 2026 was **Rp 275.1M**. Q2 came in **12.1% below Q1** (Rp 128.7M vs Rp 146.4M). The decline is a **frequency problem, not a churn or pricing problem**: every Q1 customer bought again in Q2 and average order value was unchanged, but most customers ordered less often. The loss is concentrated in **April**, in **four of five cities** (Malang grew strongly), and in **device sales**.

## Key findings

| # | Finding | Evidence | Confidence |
|---|---|---|---|
| 1 | Q2 revenue −12.1% is explained by **13.3% fewer transactions**; AOV moved +1.5% | q01, q03; Mann-Whitney p = 0.88 for order value | High |
| 2 | **April collapsed −48% MoM** (Rp 58.7M → 30.5M), then recovered to Rp 54.6M in June (93% of March) | q02 | High for the drop; 1–3 April have **no records** (q12), so part of it may be a data gap |
| 3 | **No churn**: 59/59 Q1 customers were active in Q2. **39 of 60 customers ordered less often**; their orders fell from 227 to 139 | q10; Wilcoxon p = 0.049 | Medium (borderline significance) |
| 4 | **Malang +60%** became the #1 city; Surabaya −27%, Sidoarjo −18%, Batu −65%, Pasuruan −75% | q06; chi-square p < 0.001 | High; growth is broad (20 of 33 Malang customers spent more) |
| 5 | **Devices −28%**, led by Router WiFi −43% | q07 | Medium |
| 6 | Internet plan mix moved from **50 Mbps (−30%) toward 20 Mbps (+30%)** | q07; chi-square p = 0.07 | Low: a hypothesis to monitor, not a conclusion |
| 7 | **Retail** = 58.5% of revenue; **SME** has the highest revenue per customer (Rp 4.9M); **Corporate** the lowest (Rp 3.7M) despite being the "large account" segment | q04 | High for H1 totals; segment trend differences are **not** significant (p = 0.69) |
| 8 | Revenue is **not concentrated**: top 10 customers = 27.6%; 41 of 60 customers are needed for 80% | q09 | High |

## Business interpretation

- **The customer base is healthy; engagement is not.** Because nobody left and order size held, the lost revenue is recoverable through activation rather than acquisition, which is usually cheaper.
- **The problem is geographic.** Four cities declined at the same time Malang grew. That pattern points to something local (sales coverage, partner or technician capacity, competitor activity) rather than a market-wide demand drop. The data cannot tell which.
- **Devices are an attachment product.** Router and mesh sales typically ride on new or upgraded internet subscriptions; their fall is consistent with fewer upgrade/installation orders (installation fees −22%).
- **Corporate is under-monetised.** Seven corporate customers generate less per account than SME customers. Either the corporate offering is the same as SME (no corporate-specific products appear in the catalogue) or these accounts are under-served.

## Recommendations

| Priority | Recommendation | Based on | Success metric |
|---|---|---|---|
| 1 | **Verify data completeness for 1–3 April** with the source system before reporting April numbers to management | Finding 2 | Gap explained or back-filled |
| 2 | **Diagnose the four declining cities** by comparing them with Malang: sales headcount, partner activity and campaign calendar for Q2. Replicate what worked in Malang | Finding 4 | Surabaya back to its Q1 run-rate (≈ Rp 19.6M/month) |
| 3 | **Run a re-activation programme for the 39 "buying less often" customers** (list from q10): account check-ins, bandwidth-upgrade offers (the only service that grew, +18%) | Finding 3 | Orders per active customer back to ≥ 5 per quarter |
| 4 | **Bundle Router WiFi / Access Point with new and upgraded plans** to recover device attach rate | Finding 5 | Device revenue share back to Q1 level (26%) |
| 5 | **Review the Corporate proposition** (pricing tiers, SLA products, dedicated account management) before investing in corporate acquisition | Finding 7 | Revenue per corporate customer ≥ SME level |
| 6 | **Monitor the 20 Mbps vs 50 Mbps mix** monthly; act (upsell campaign) only if the shift persists in Q3 | Finding 6 | Mix shift significant over 2 quarters |

## Limitations

1. **Synthetic data.** The dataset was generated for a data-pipeline workshop. Patterns are internally consistent but do not describe a real company; recommendations show *how* the analysis would drive decisions.
2. **Small sample.** 560 transactions and 7 corporate customers; several differences are not statistically significant and are labelled as such.
3. **No cost, margin, marketing or competitor data.** Findings are about revenue only; "most profitable" can only be read as "highest revenue".
4. **Imputed quantities.** 24 rows (4.3%) had no quantity and were set to 1; if they were really 3 units, revenue would be up to 6.9% higher.
5. **Possible undetected duplicate customers.** Several `customer_id`s share a company name (e.g. C006 and C011, *PT Berkah Sentosa*, same segment and join date). They are kept separate because the system key differs.
6. **Only two quarters.** Seasonality cannot be separated from trend.
