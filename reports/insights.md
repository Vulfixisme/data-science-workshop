# Findings and Recommendations

Data: 560 transactions and 60 customers, 1 January to 30 June 2026. All numbers come from `notebooks/02_eda.ipynb` and `sql/analysis.sql` (query names in brackets).

## Summary

Revenue for the six months was Rp 275.1M. Q2 brought in Rp 128.7M, 12.1% less than Q1 (Rp 146.4M). Customers didn't leave and orders didn't get smaller. Customers just ordered less often. Most of the loss happened in April, in four of the five cities, and in device sales.

## What I found

**1. Fewer orders, same order size** (q01, q03)
Transactions fell from 300 to 260 (-13.3%). Average order value went from Rp 487,833 to Rp 495,000 (+1.5%). A Mann-Whitney test found no difference in order values between the quarters (p = 0.88).

**2. April dropped 48%** (q02, q12)
Revenue went from Rp 58.7M in March to Rp 30.5M in April, then back up to Rp 54.6M in June. There are no transactions on 1, 2 and 3 April. That could be a data problem, so I wouldn't report the April figure until someone checks it.

**3. Customers stayed but bought less** (q10)
All 59 Q1 customers bought again in Q2, and one new customer joined. 39 customers ordered less often, and their orders went from 227 to 139. A Wilcoxon test gives p = 0.049, so the drop in frequency is just barely significant.

**4. Malang grew, the other cities fell** (q06)
| City | Q1 | Q2 | Change |
|---|---|---|---|
| Malang | Rp 35.7M | Rp 57.1M | +60% |
| Sidoarjo | Rp 24.5M | Rp 20.2M | -18% |
| Surabaya | Rp 58.9M | Rp 43.0M | -27% |
| Batu | Rp 17.1M | Rp 5.9M | -65% |
| Pasuruan | Rp 10.3M | Rp 2.6M | -75% |

The chi-square test for city by quarter gives p < 0.001. In Malang, 20 of 33 customers spent more in Q2.

**5. Devices fell 28%** (q07)
Router WiFi went down 43% and installation fees went down 22%. The 50 Mbps plan fell 30% while the 20 Mbps plan grew 30%. The plan shift isn't significant (p = 0.07).

**6. Segments** (q04, q05)
Retail: 35 customers, 58.5% of revenue, Rp 4.6M per customer.
SME: 18 customers, 32.1% of revenue, Rp 4.9M per customer.
Corporate: 7 customers, 9.3% of revenue, Rp 3.7M per customer.
All three segments changed by different amounts from Q1 to Q2, but the test says the mix didn't really change (p = 0.69).

**7. No dependence on big customers** (q09)
The top 10 customers make up 27.6% of revenue. It takes 41 of the 60 customers to reach 80%.

## What I would do

1. **Check 1 to 3 April in the source system.** If those days are missing, the April drop is smaller than it looks.
2. **Find out what happened outside Malang.** Compare sales staff, partners and promotions in each city during Q2. The goal is to get Surabaya back to about Rp 19.6M a month, its Q1 average.
3. **Contact the 39 customers who ordered less.** The query q10 gives the list. Bandwidth upgrades grew 18%, so an upgrade offer is a good place to start.
4. **Bundle routers with internet plans.** Devices were 26% of revenue in Q1 and 22% in Q2.
5. **Review the Corporate offer.** Corporate customers spend less than SME customers. The product list has nothing aimed at companies, which may explain it.
6. **Watch the 20 Mbps vs 50 Mbps split in Q3.** Act only if it keeps moving.

## Limitations

- The data is synthetic. It was made for a workshop, not taken from a real company.
- The sample is small. Only 7 customers are Corporate.
- I only have revenue. Without costs I can't say which segment is most profitable.
- 24 orders had no quantity and I filled them with 1. Revenue could be up to 6.9% higher.
- Some customer IDs share a company name and might be duplicates (for example C006 and C011).
- Two quarters can't show seasonality.
