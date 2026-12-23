-- KopiNusa Roastery Data Warehouse - Semantic KPI Views
-- Standardizes executive metric definitions across SQL, tests, and BI dashboard.

DROP VIEW IF EXISTS vw_daily_sales_kpi;
DROP VIEW IF EXISTS vw_monthly_executive_kpi;
DROP VIEW IF EXISTS vw_branch_channel_kpi;
DROP VIEW IF EXISTS vw_product_margin_kpi;
DROP VIEW IF EXISTS vw_customer_monthly_activity;
DROP VIEW IF EXISTS vw_cohort_retention;
DROP VIEW IF EXISTS vw_customer_rfm;

-- 1. Daily Sales & Margin KPI (Completed orders only for revenue/margin)
CREATE VIEW vw_daily_sales_kpi AS
SELECT
    d.full_date,
    d.month_label AS order_month,
    d.quarter_label,
    d.is_weekend,
    f.branch_id,
    b.branch_name,
    f.channel_id,
    c.channel_name,
    COUNT(*) AS total_orders_all_status,
    SUM(f.is_completed) AS completed_orders,
    SUM(CASE WHEN f.order_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_orders,
    SUM(CASE WHEN f.order_status = 'REFUNDED' THEN 1 ELSE 0 END) AS refunded_orders,
    SUM(CASE WHEN f.is_completed = 1 THEN f.gross_sales_idr ELSE 0 END) AS gross_sales_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.discount_idr ELSE 0 END) AS discount_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END) AS net_sales_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.cogs_idr ELSE 0 END) AS cogs_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.gross_profit_idr ELSE 0 END) AS gross_profit_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.commission_fee_idr ELSE 0 END) AS commission_fee_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.payment_fee_idr ELSE 0 END) AS payment_fee_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.packaging_cost_idr ELSE 0 END) AS packaging_cost_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.contribution_margin_idr ELSE 0 END) AS contribution_margin_idr
FROM fact_orders f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_branch b ON f.branch_id = b.branch_id
JOIN dim_channel c ON f.channel_id = c.channel_id
GROUP BY
    d.full_date, d.month_label, d.quarter_label, d.is_weekend,
    f.branch_id, b.branch_name, f.channel_id, c.channel_name;

-- 2. Monthly Executive Rollup with derived margin & AOV ratios
CREATE VIEW vw_monthly_executive_kpi AS
SELECT
    order_month,
    SUM(completed_orders) AS completed_orders,
    SUM(cancelled_orders) AS cancelled_orders,
    SUM(refunded_orders) AS refunded_orders,
    SUM(gross_sales_idr) AS gross_sales_idr,
    SUM(discount_idr) AS discount_idr,
    SUM(net_sales_idr) AS net_sales_idr,
    SUM(cogs_idr) AS cogs_idr,
    SUM(gross_profit_idr) AS gross_profit_idr,
    SUM(commission_fee_idr) AS commission_fee_idr,
    SUM(payment_fee_idr) AS payment_fee_idr,
    SUM(packaging_cost_idr) AS packaging_cost_idr,
    SUM(contribution_margin_idr) AS contribution_margin_idr,
    ROUND(100.0 * SUM(discount_idr) / NULLIF(SUM(gross_sales_idr), 0), 2) AS discount_rate_pct,
    ROUND(100.0 * SUM(gross_profit_idr) / NULLIF(SUM(net_sales_idr), 0), 2) AS gross_margin_pct,
    ROUND(100.0 * SUM(contribution_margin_idr) / NULLIF(SUM(net_sales_idr), 0), 2) AS contribution_margin_pct,
    ROUND(1.0 * SUM(net_sales_idr) / NULLIF(SUM(completed_orders), 0), 0) AS aov_idr
FROM vw_daily_sales_kpi
GROUP BY order_month
ORDER BY order_month;

-- 3. Branch x Channel Performance Matrix
CREATE VIEW vw_branch_channel_kpi AS
SELECT
    b.branch_id,
    b.branch_name,
    b.city,
    b.region,
    b.monthly_opex_idr * 12 AS annual_opex_idr,
    c.channel_id,
    c.channel_name,
    COUNT(*) AS total_orders,
    SUM(f.is_completed) AS completed_orders,
    SUM(CASE WHEN f.order_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_orders,
    SUM(CASE WHEN f.order_status = 'REFUNDED' THEN 1 ELSE 0 END) AS refunded_orders,
    SUM(CASE WHEN f.is_completed = 1 THEN f.gross_sales_idr ELSE 0 END) AS gross_sales_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.discount_idr ELSE 0 END) AS discount_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END) AS net_sales_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.cogs_idr ELSE 0 END) AS cogs_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.gross_profit_idr ELSE 0 END) AS gross_profit_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.commission_fee_idr ELSE 0 END) AS commission_fee_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.payment_fee_idr ELSE 0 END) AS payment_fee_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.packaging_cost_idr ELSE 0 END) AS packaging_cost_idr,
    SUM(CASE WHEN f.is_completed = 1 THEN f.contribution_margin_idr ELSE 0 END) AS contribution_margin_idr,
    ROUND(100.0 * SUM(CASE WHEN f.is_completed = 1 THEN f.discount_idr ELSE 0 END) / NULLIF(SUM(CASE WHEN f.is_completed = 1 THEN f.gross_sales_idr ELSE 0 END), 0), 2) AS discount_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN f.is_completed = 1 THEN f.gross_profit_idr ELSE 0 END) / NULLIF(SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END), 0), 2) AS gross_margin_pct,
    ROUND(100.0 * SUM(CASE WHEN f.is_completed = 1 THEN f.contribution_margin_idr ELSE 0 END) / NULLIF(SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END), 0), 2) AS contribution_margin_pct,
    ROUND(1.0 * SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END) / NULLIF(SUM(f.is_completed), 0), 0) AS aov_idr
FROM fact_orders f
JOIN dim_branch b ON f.branch_id = b.branch_id
JOIN dim_channel c ON f.channel_id = c.channel_id
GROUP BY b.branch_id, b.branch_name, b.city, b.region, b.monthly_opex_idr, c.channel_id, c.channel_name;

-- 4. Product & Category Margin KPI (Completed orders only)
CREATE VIEW vw_product_margin_kpi AS
SELECT
    p.sku,
    p.product_name,
    p.category,
    p.is_hero,
    SUM(i.quantity) AS units_sold,
    COUNT(DISTINCT i.order_id) AS orders_with_sku,
    SUM(i.line_gross_idr) AS gross_sales_idr,
    SUM(i.line_discount_idr) AS discount_idr,
    SUM(i.line_net_idr) AS net_sales_idr,
    SUM(i.line_cogs_idr) AS cogs_idr,
    SUM(i.line_gp_idr) AS gross_profit_idr,
    ROUND(100.0 * SUM(i.line_discount_idr) / NULLIF(SUM(i.line_gross_idr), 0), 2) AS discount_rate_pct,
    ROUND(100.0 * SUM(i.line_gp_idr) / NULLIF(SUM(i.line_net_idr), 0), 2) AS gross_margin_pct
FROM fact_order_items i
JOIN dim_product p ON i.sku = p.sku
WHERE i.is_completed = 1
GROUP BY p.sku, p.product_name, p.category, p.is_hero;

-- 5. Identified Customer Monthly Activity (excludes anonymous GUEST-ANON)
CREATE VIEW vw_customer_monthly_activity AS
SELECT
    f.customer_id,
    c.cohort_month,
    c.acquisition_channel_id,
    c.home_branch_id,
    c.loyalty_tier,
    f.order_month,
    ((CAST(substr(f.order_month, 1, 4) AS INTEGER) - CAST(substr(c.cohort_month, 1, 4) AS INTEGER)) * 12)
        + (CAST(substr(f.order_month, 6, 2) AS INTEGER) - CAST(substr(c.cohort_month, 6, 2) AS INTEGER)) AS month_index,
    COUNT(*) AS orders_count,
    SUM(f.net_sales_idr) AS net_sales_idr,
    SUM(f.contribution_margin_idr) AS contribution_margin_idr
FROM fact_orders f
JOIN dim_customer c ON f.customer_id = c.customer_id
WHERE f.is_completed = 1
  AND c.is_guest = 0
  AND c.cohort_month IS NOT NULL
GROUP BY
    f.customer_id, c.cohort_month, c.acquisition_channel_id,
    c.home_branch_id, c.loyalty_tier, f.order_month;

-- 6. Cohort Retention Matrix (Overall)
CREATE VIEW vw_cohort_retention AS
WITH cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(DISTINCT customer_id) AS cohort_size
    FROM vw_customer_monthly_activity
    WHERE month_index = 0
    GROUP BY cohort_month
),
active_counts AS (
    SELECT
        a.cohort_month,
        a.month_index,
        COUNT(DISTINCT a.customer_id) AS active_customers,
        SUM(a.net_sales_idr) AS cohort_net_sales_idr
    FROM vw_customer_monthly_activity a
    JOIN (
        SELECT DISTINCT customer_id
        FROM vw_customer_monthly_activity
        WHERE month_index = 0
    ) m0 ON a.customer_id = m0.customer_id
    WHERE a.month_index >= 0
    GROUP BY a.cohort_month, a.month_index
)
SELECT
    a.cohort_month,
    s.cohort_size,
    a.month_index,
    a.active_customers,
    ROUND(100.0 * a.active_customers / NULLIF(s.cohort_size, 0), 2) AS retention_pct,
    a.cohort_net_sales_idr
FROM active_counts a
JOIN cohort_sizes s ON a.cohort_month = s.cohort_month
ORDER BY a.cohort_month, a.month_index;

-- 7. RFM Segmentation (as of 2025-12-31, identified completed customers only)
CREATE VIEW vw_customer_rfm AS
WITH base AS (
    SELECT
        f.customer_id,
        c.acquisition_channel_id,
        c.home_branch_id,
        c.customer_segment,
        c.loyalty_tier,
        MAX(f.order_date) AS last_order_date,
        CAST(julianday('2025-12-31') - julianday(MAX(f.order_date)) AS INTEGER) AS recency_days,
        COUNT(*) AS frequency_orders,
        SUM(f.net_sales_idr) AS monetary_net_sales_idr,
        SUM(f.contribution_margin_idr) AS lifetime_cm_idr
    FROM fact_orders f
    JOIN dim_customer c ON f.customer_id = c.customer_id
    WHERE f.is_completed = 1
      AND c.is_guest = 0
    GROUP BY f.customer_id, c.acquisition_channel_id, c.home_branch_id, c.customer_segment, c.loyalty_tier
),
scored AS (
    SELECT
        *,
        CASE
            WHEN recency_days <= 30 THEN 5
            WHEN recency_days <= 60 THEN 4
            WHEN recency_days <= 120 THEN 3
            WHEN recency_days <= 210 THEN 2
            ELSE 1
        END AS r_score,
        CASE
            WHEN frequency_orders >= 8 THEN 5
            WHEN frequency_orders >= 5 THEN 4
            WHEN frequency_orders >= 3 THEN 3
            WHEN frequency_orders >= 2 THEN 2
            ELSE 1
        END AS f_score,
        CASE
            WHEN monetary_net_sales_idr >= 1500000 THEN 5
            WHEN monetary_net_sales_idr >= 750000 THEN 4
            WHEN monetary_net_sales_idr >= 350000 THEN 3
            WHEN monetary_net_sales_idr >= 150000 THEN 2
            ELSE 1
        END AS m_score
    FROM base
)
SELECT
    *,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 THEN 'Champions'
        WHEN r_score >= 3 AND f_score >= 3 THEN 'Loyal Customers'
        WHEN r_score >= 4 AND f_score <= 2 THEN 'New / Promising'
        WHEN r_score <= 2 AND f_score >= 3 THEN 'At Risk'
        WHEN r_score = 3 AND f_score <= 2 THEN 'Needs Attention'
        ELSE 'Hibernating / Lost'
    END AS rfm_segment
FROM scored;
