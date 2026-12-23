-- KopiNusa Roastery - Tested Executive Analytical Queries (FY 2025)
-- Each query is tagged with a name comment (-- @query: <name>) for automated verification.

-- @query: mom_revenue_and_margin_growth
WITH monthly AS (
    SELECT
        order_month,
        completed_orders,
        net_sales_idr,
        gross_profit_idr,
        contribution_margin_idr,
        gross_margin_pct,
        contribution_margin_pct,
        aov_idr,
        LAG(net_sales_idr) OVER (ORDER BY order_month) AS prev_net_sales_idr,
        LAG(contribution_margin_idr) OVER (ORDER BY order_month) AS prev_cm_idr
    FROM vw_monthly_executive_kpi
)
SELECT
    order_month,
    completed_orders,
    net_sales_idr,
    ROUND(100.0 * (net_sales_idr - prev_net_sales_idr) / NULLIF(prev_net_sales_idr, 0), 2) AS mom_net_sales_pct,
    contribution_margin_idr,
    ROUND(100.0 * (contribution_margin_idr - prev_cm_idr) / NULLIF(prev_cm_idr, 0), 2) AS mom_cm_pct,
    gross_margin_pct,
    contribution_margin_pct,
    aov_idr
FROM monthly
ORDER BY order_month;

-- @query: channel_unit_economics_bridge
SELECT
    c.channel_id,
    c.channel_name,
    SUM(CASE WHEN f.is_completed = 1 THEN 1 ELSE 0 END) AS completed_orders,
    ROUND(100.0 * SUM(CASE WHEN f.order_status = 'CANCELLED' THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancel_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN f.order_status = 'REFUNDED' THEN 1 ELSE 0 END) / COUNT(*), 2) AS refund_rate_pct,
    SUM(CASE WHEN f.is_completed = 1 THEN f.gross_sales_idr ELSE 0 END) AS gross_sales_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.discount_idr ELSE 0 END) AS discount_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END) AS net_sales_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.cogs_idr ELSE 0 END) AS cogs_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.gross_profit_idr ELSE 0 END) AS gross_profit_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.commission_fee_idr ELSE 0 END) AS commission_fee_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.payment_fee_idr ELSE 0 END) AS payment_fee_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.packaging_cost_idr ELSE 0 END) AS packaging_cost_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.contribution_margin_idr ELSE 0 END) AS contribution_margin_idr,
    ROUND(100.0 * SUM(CASE WHEN f.is_completed = 1 THEN f.contribution_margin_idr ELSE 0 END) / NULLIF(SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END), 0), 2) AS cm_pct,
    ROUND(1.0 * SUM(CASE WHEN f.is_completed = 1 THEN f.contribution_margin_idr ELSE 0 END) / NULLIF(SUM(CASE WHEN f.is_completed = 1 THEN 1 ELSE 0 END), 0), 0) AS cm_per_order_idr
FROM fact_orders f
JOIN dim_channel c ON f.channel_id = c.channel_id
GROUP BY c.channel_id, c.channel_name
ORDER BY net_sales_idr DESC;

-- @query: branch_profitability_scorecard
WITH branch_totals AS (
    SELECT
        b.branch_id,
        b.branch_name,
        b.city,
        b.region,
        b.monthly_opex_idr * 12 AS annual_opex_idr,
        SUM(CASE WHEN f.is_completed = 1 THEN 1 ELSE 0 END) AS completed_orders,
        SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END) AS net_sales_idr,
        SUM(CASE WHEN f.is_completed = 1 THEN f.gross_profit_idr ELSE 0 END) AS gross_profit_idr,
        SUM(CASE WHEN f.is_completed = 1 THEN f.contribution_margin_idr ELSE 0 END) AS contribution_margin_idr,
        SUM(CASE WHEN f.is_completed = 1 AND f.channel_id = 'CH-APP' THEN f.net_sales_idr ELSE 0 END) AS app_net_sales_idr
    FROM fact_orders f
    JOIN dim_branch b ON f.branch_id = b.branch_id
    GROUP BY b.branch_id, b.branch_name, b.city, b.region, b.monthly_opex_idr
)
SELECT
    branch_id,
    branch_name,
    city,
    region,
    completed_orders,
    net_sales_idr,
    ROUND(100.0 * app_net_sales_idr / NULLIF(net_sales_idr, 0), 2) AS app_sales_share_pct,
    gross_profit_idr,
    ROUND(100.0 * gross_profit_idr / NULLIF(net_sales_idr, 0), 2) AS gross_margin_pct,
    contribution_margin_idr,
    ROUND(100.0 * contribution_margin_idr / NULLIF(net_sales_idr, 0), 2) AS cm_pct,
    annual_opex_idr,
    contribution_margin_idr - annual_opex_idr AS estimated_ebitda_idr,
    ROUND(100.0 * (contribution_margin_idr - annual_opex_idr) / NULLIF(net_sales_idr, 0), 2) AS ebitda_margin_pct
FROM branch_totals
ORDER BY estimated_ebitda_idr DESC;

-- @query: retention_by_acquisition_channel
WITH base AS (
    SELECT
        c.acquisition_channel_id AS channel_id,
        ch.channel_name,
        a.customer_id,
        a.month_index
    FROM vw_customer_monthly_activity a
    JOIN dim_customer c ON a.customer_id = c.customer_id
    JOIN dim_channel ch ON c.acquisition_channel_id = ch.channel_id
),
cohort_denom AS (
    SELECT channel_id, channel_name, COUNT(DISTINCT customer_id) AS acquired_customers
    FROM base
    WHERE month_index = 0
    GROUP BY channel_id, channel_name
),
m_ret AS (
    SELECT
        b.channel_id,
        COUNT(DISTINCT CASE WHEN b.month_index = 1 THEN b.customer_id END) AS retained_m1,
        COUNT(DISTINCT CASE WHEN b.month_index = 2 THEN b.customer_id END) AS retained_m2,
        COUNT(DISTINCT CASE WHEN b.month_index = 3 THEN b.customer_id END) AS retained_m3
    FROM base b
    JOIN (SELECT DISTINCT customer_id FROM base WHERE month_index = 0) m0
        ON b.customer_id = m0.customer_id
    GROUP BY b.channel_id
),
cohort_eligible AS (
    -- Restrict eligibility so late cohorts (Dec/Nov/Oct) do not artificially depress M1/M2/M3 retention
    SELECT
        b.channel_id,
        COUNT(DISTINCT CASE WHEN c.cohort_month <= '2025-11' THEN b.customer_id END) AS eligible_m1,
        COUNT(DISTINCT CASE WHEN c.cohort_month <= '2025-10' THEN b.customer_id END) AS eligible_m2,
        COUNT(DISTINCT CASE WHEN c.cohort_month <= '2025-09' THEN b.customer_id END) AS eligible_m3
    FROM base b
    JOIN dim_customer c ON b.customer_id = c.customer_id
    WHERE b.month_index = 0
    GROUP BY b.channel_id
)
SELECT
    d.channel_id,
    d.channel_name,
    d.acquired_customers,
    ROUND(100.0 * r.retained_m1 / NULLIF(e.eligible_m1, 0), 2) AS m1_retention_pct,
    ROUND(100.0 * r.retained_m2 / NULLIF(e.eligible_m2, 0), 2) AS m2_retention_pct,
    ROUND(100.0 * r.retained_m3 / NULLIF(e.eligible_m3, 0), 2) AS m3_retention_pct
FROM cohort_denom d
JOIN m_ret r ON d.channel_id = r.channel_id
JOIN cohort_eligible e ON d.channel_id = e.channel_id
ORDER BY m3_retention_pct DESC;

-- @query: promo_vs_fullprice_margin_impact
SELECT
    channel_id,
    CASE WHEN is_promo = 1 THEN 'Promo / Discounted' ELSE 'Full Price' END AS pricing_type,
    COUNT(*) AS completed_orders,
    SUM(gross_sales_idr) AS gross_sales_idr,
    SUM(discount_idr) AS discount_idr,
    ROUND(100.0 * SUM(discount_idr) / NULLIF(SUM(gross_sales_idr), 0), 2) AS avg_discount_pct,
    SUM(net_sales_idr) AS net_sales_idr,
    SUM(contribution_margin_idr) AS contribution_margin_idr,
    ROUND(100.0 * SUM(contribution_margin_idr) / NULLIF(SUM(net_sales_idr), 0), 2) AS cm_pct,
    ROUND(1.0 * SUM(contribution_margin_idr) / NULLIF(COUNT(*), 0), 0) AS cm_per_order_idr
FROM fact_orders
WHERE is_completed = 1
GROUP BY channel_id, is_promo
ORDER BY channel_id, is_promo;

-- @query: rfm_segment_summary
SELECT
    rfm_segment,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS customer_share_pct,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    ROUND(AVG(frequency_orders), 2) AS avg_frequency_orders,
    SUM(monetary_net_sales_idr) AS total_net_sales_idr,
    ROUND(100.0 * SUM(monetary_net_sales_idr) / SUM(SUM(monetary_net_sales_idr)) OVER (), 2) AS revenue_share_pct,
    SUM(lifetime_cm_idr) AS total_cm_idr
FROM vw_customer_rfm
GROUP BY rfm_segment
ORDER BY total_net_sales_idr DESC;

-- @query: top_products_by_gross_profit
SELECT
    sku,
    product_name,
    category,
    units_sold,
    net_sales_idr,
    gross_profit_idr,
    gross_margin_pct,
    discount_rate_pct
FROM vw_product_margin_kpi
ORDER BY gross_profit_idr DESC
LIMIT 10;

-- @query: data_quality_summary
SELECT
    entity_name,
    rule_code,
    severity,
    record_count,
    description
FROM etl_dq_log
ORDER BY severity DESC, record_count DESC;
