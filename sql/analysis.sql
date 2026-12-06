-- =====================================================================
-- Telco Sales Analysis (Jan-Jun 2026) - SQL analysis layer
-- Engine : DuckDB (data/warehouse.duckdb, built by `python src/pipeline.py`)
-- Tables : sales_enriched  (560 rows, one per transaction, with customer attributes)
--          customers_clean (60 rows), sales_clean, cleaning_log
-- Each query starts with `-- name: <id>` so notebooks/03_sql_analysis.ipynb can run it.
-- =====================================================================


-- name: q01_kpi_by_quarter
-- BQ1: How did headline KPIs move from Q1 to Q2?  (GROUP BY, conditional aggregation)
SELECT
    quarter,
    COUNT(*)                                 AS transactions,
    COUNT(DISTINCT customer_id)              AS active_customers,
    SUM(total_amount)                        AS revenue,
    ROUND(AVG(total_amount))                 AS avg_order_value,
    ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT customer_id), 2) AS tx_per_customer
FROM sales_enriched
GROUP BY quarter
ORDER BY quarter;


-- name: q02_monthly_trend_mom
-- BQ1: Monthly revenue, month-over-month growth and running total.  (CTE + LAG + running SUM)
WITH monthly AS (
    SELECT month,
           COUNT(*)          AS transactions,
           SUM(total_amount) AS revenue
    FROM sales_enriched
    GROUP BY month
)
SELECT
    strftime(month, '%Y-%m')                                   AS month,
    transactions,
    revenue,
    LAG(revenue) OVER (ORDER BY month)                         AS prev_revenue,
    ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
          / LAG(revenue) OVER (ORDER BY month), 1)             AS mom_growth_pct,
    SUM(revenue) OVER (ORDER BY month)                         AS running_revenue
FROM monthly
ORDER BY month;


-- name: q03_qoq_driver_decomposition
-- BQ1: Was the Q2 decline caused by fewer orders or smaller orders?  (CTE + pivot with FILTER)
WITH q AS (
    SELECT
        COUNT(*)          FILTER (WHERE quarter = 'Q1') AS tx_q1,
        COUNT(*)          FILTER (WHERE quarter = 'Q2') AS tx_q2,
        SUM(total_amount) FILTER (WHERE quarter = 'Q1') AS rev_q1,
        SUM(total_amount) FILTER (WHERE quarter = 'Q2') AS rev_q2
    FROM sales_enriched
)
SELECT
    rev_q1, rev_q2,
    ROUND(100.0 * (rev_q2 - rev_q1) / rev_q1, 1)               AS revenue_change_pct,
    ROUND(100.0 * (tx_q2 - tx_q1) / tx_q1, 1)                  AS volume_change_pct,
    ROUND(100.0 * ((rev_q2 / tx_q2) - (rev_q1 / tx_q1)) / (rev_q1 / tx_q1), 1) AS aov_change_pct
FROM q;


-- name: q04_segment_value
-- BQ2: Which segment is most valuable - in total and per customer?  (JOIN + window share)
SELECT
    c.segment,
    COUNT(DISTINCT c.customer_id)                                    AS customers,
    COUNT(s.transaction_id)                                          AS transactions,
    SUM(s.total_amount)                                              AS revenue,
    ROUND(100.0 * SUM(s.total_amount) / SUM(SUM(s.total_amount)) OVER (), 1) AS revenue_share_pct,
    ROUND(SUM(s.total_amount) / COUNT(DISTINCT c.customer_id))       AS revenue_per_customer,
    ROUND(AVG(s.total_amount))                                       AS avg_order_value
FROM customers_clean AS c
LEFT JOIN sales_clean AS s USING (customer_id)
GROUP BY c.segment
ORDER BY revenue DESC;


-- name: q05_segment_qoq
-- BQ2: How did each segment trend between quarters?  (CTE + conditional aggregation)
WITH seg AS (
    SELECT segment,
           SUM(total_amount) FILTER (WHERE quarter = 'Q1') AS rev_q1,
           SUM(total_amount) FILTER (WHERE quarter = 'Q2') AS rev_q2
    FROM sales_enriched
    GROUP BY segment
)
SELECT segment, rev_q1, rev_q2,
       rev_q2 - rev_q1                                  AS change,
       ROUND(100.0 * (rev_q2 - rev_q1) / rev_q1, 1)     AS change_pct
FROM seg
ORDER BY change_pct DESC;


-- name: q06_city_shift
-- BQ3: Which cities grew or declined, and how did their rank change?  (CTE + RANK)
WITH city_q AS (
    SELECT city,
           SUM(total_amount) FILTER (WHERE quarter = 'Q1') AS rev_q1,
           SUM(total_amount) FILTER (WHERE quarter = 'Q2') AS rev_q2
    FROM sales_enriched
    GROUP BY city
)
SELECT city, rev_q1, rev_q2,
       ROUND(100.0 * (rev_q2 - rev_q1) / rev_q1, 1) AS change_pct,
       RANK() OVER (ORDER BY rev_q1 DESC)           AS rank_q1,
       RANK() OVER (ORDER BY rev_q2 DESC)           AS rank_q2,
       CASE
           WHEN rev_q2 >= rev_q1 * 1.10 THEN 'Growing'
           WHEN rev_q2 <= rev_q1 * 0.90 THEN 'Declining'
           ELSE 'Stable'
       END                                          AS status
FROM city_q
ORDER BY change_pct DESC;


-- name: q07_product_mix
-- BQ3: Product performance by quarter, with share of category revenue.  (window PARTITION BY)
SELECT
    category,
    product_name,
    SUM(total_amount) FILTER (WHERE quarter = 'Q1') AS rev_q1,
    SUM(total_amount) FILTER (WHERE quarter = 'Q2') AS rev_q2,
    ROUND(100.0 * SUM(total_amount)
          / SUM(SUM(total_amount)) OVER (PARTITION BY category), 1) AS share_of_category_pct
FROM sales_enriched
GROUP BY category, product_name
ORDER BY category, rev_q1 + rev_q2 DESC;


-- name: q08_top_customers_per_segment
-- BQ4: Top 3 customers inside each segment.  (CTE + ROW_NUMBER + QUALIFY-style filter)
WITH cust AS (
    SELECT customer_id, customer_name, segment,
           COUNT(*)          AS transactions,
           SUM(total_amount) AS revenue
    FROM sales_enriched
    GROUP BY customer_id, customer_name, segment
),
ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY segment ORDER BY revenue DESC, customer_id) AS rank_in_segment
    FROM cust
)
SELECT segment, rank_in_segment, customer_id, customer_name, transactions, revenue
FROM ranked
WHERE rank_in_segment <= 3
ORDER BY segment, rank_in_segment;


-- name: q09_revenue_concentration
-- BQ4: How many customers make up 80% of revenue?  (cumulative window share)
WITH cust AS (
    SELECT customer_id, SUM(total_amount) AS revenue
    FROM sales_enriched
    GROUP BY customer_id
),
cum AS (
    SELECT customer_id, revenue,
           ROW_NUMBER() OVER (ORDER BY revenue DESC)                          AS customer_rank,
           SUM(revenue) OVER (ORDER BY revenue DESC ROWS UNBOUNDED PRECEDING)
               / SUM(revenue) OVER ()                                         AS cum_share
    FROM cust
)
SELECT
    COUNT(*)                                       AS total_customers,
    MIN(customer_rank) FILTER (WHERE cum_share >= 0.8) AS customers_for_80pct,
    ROUND(100.0 * MIN(customer_rank) FILTER (WHERE cum_share >= 0.8) / COUNT(*), 1) AS pct_of_customers,
    ROUND(100.0 * MAX(cum_share) FILTER (WHERE customer_rank <= 10), 1) AS top10_share_pct
FROM cum;


-- name: q10_customer_frequency_tiers
-- BQ5: Customer tiers by Q2 purchase frequency vs Q1.  (CTE + CASE WHEN)
WITH freq AS (
    SELECT customer_id, segment,
           COUNT(*) FILTER (WHERE quarter = 'Q1') AS tx_q1,
           COUNT(*) FILTER (WHERE quarter = 'Q2') AS tx_q2
    FROM sales_enriched
    GROUP BY customer_id, segment
)
SELECT
    CASE
        WHEN tx_q1 = 0                 THEN '1. New in Q2'
        WHEN tx_q2 = 0                 THEN '2. Lapsed in Q2'
        WHEN tx_q2 > tx_q1             THEN '3. Buying more often'
        WHEN tx_q2 = tx_q1             THEN '4. Same frequency'
        ELSE                                '5. Buying less often'
    END                              AS customer_tier,
    COUNT(*)                         AS customers,
    SUM(tx_q1)                       AS tx_q1,
    SUM(tx_q2)                       AS tx_q2
FROM freq
GROUP BY customer_tier
ORDER BY customer_tier;


-- name: q11_above_average_customers
-- BQ4: Customers whose revenue is above the overall customer average.  (subquery in HAVING)
SELECT customer_id, customer_name, segment, SUM(total_amount) AS revenue
FROM sales_enriched
GROUP BY customer_id, customer_name, segment
HAVING SUM(total_amount) > (
    SELECT AVG(customer_revenue)
    FROM (SELECT SUM(total_amount) AS customer_revenue FROM sales_enriched GROUP BY customer_id)
)
ORDER BY revenue DESC
LIMIT 10;


-- name: q12_data_completeness_check
-- QA: Days without any transaction (gap check).  (generate_series + anti-join)
WITH calendar AS (
    SELECT CAST(d AS DATE) AS day
    FROM generate_series(DATE '2026-01-01', DATE '2026-06-30', INTERVAL 1 DAY) AS t(d)
)
SELECT strftime(c.day, '%Y-%m') AS month, COUNT(*) AS days_without_sales,
       string_agg(strftime(c.day, '%d'), ', ' ORDER BY c.day) AS days
FROM calendar AS c
LEFT JOIN (SELECT DISTINCT CAST(transaction_date AS DATE) AS day FROM sales_enriched) AS s USING (day)
WHERE s.day IS NULL
GROUP BY 1
ORDER BY 1;
