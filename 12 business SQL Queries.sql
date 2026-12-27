USE Zippto;
GO

SELECT TOP 10 *
FROM dbo.cleaned_orders;

SELECT
    status,
    COUNT(*) AS order_count
FROM dbo.cleaned_orders
GROUP BY status;

-- =====================================================
-- Q1: Total delivered orders across 16 weeks
-- =====================================================

SELECT COUNT(*) AS delivered_orders
FROM dbo.cleaned_orders
WHERE status = 'DELIVERED';



-- =====================================================
-- Q2: City-wise Net GMV Ranking
-- =====================================================

SELECT
    city,
    COUNT(*) AS total_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS total_refunds,
    ROUND(SUM(net_gmv), 2) AS total_net_gmv,
    RANK() OVER (
        ORDER BY SUM(net_gmv) DESC
    ) AS city_rank
FROM dbo.cleaned_orders
WHERE created_at_ist >= '20260928'
GROUP BY city
ORDER BY city_rank;


-- =====================================================
-- Q3: Percentage of Night Orders
-- =====================================================

SELECT
    COUNT(*) AS total_orders,

    SUM(CASE
        WHEN hour_band = 'night' THEN 1
        ELSE 0
    END) AS night_orders,

    SUM(CASE
        WHEN hour_band = 'day' THEN 1
        ELSE 0
    END) AS day_orders,

    ROUND(
        100.0 * SUM(CASE
            WHEN hour_band = 'night' THEN 1
            ELSE 0
        END) / NULLIF(COUNT(*), 0), 2
    ) AS night_order_percentage

FROM dbo.cleaned_orders
WHERE created_at_ist >= '20260928'


-- =====================================================
-- Q4: Average Order Value - Day vs Night
-- =====================================================

SELECT
    hour_band,
    COUNT(*) AS total_orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(AVG(CAST(gmv AS DECIMAL(19,4))), 2)
        AS average_order_value,
    ROUND(AVG(CAST(net_gmv AS DECIMAL(19,4))), 2)
        AS net_average_order_value
FROM dbo.cleaned_orders
WHERE created_at_ist >= '20260928'
GROUP BY hour_band
ORDER BY hour_band;


-- =====================================================
-- Q5: On-Time Delivery Percentage - Day vs Night
-- =====================================================

SELECT
    hour_band,
    COUNT(*) AS total_orders,

    SUM(CASE
        WHEN delivered_minutes <= promised_minutes
        THEN 1 ELSE 0
    END) AS on_time_orders,

    SUM(CASE
        WHEN delivered_minutes > promised_minutes
        THEN 1 ELSE 0
    END) AS late_orders,

    SUM(CASE
        WHEN delivered_minutes IS NULL
          OR promised_minutes IS NULL
        THEN 1 ELSE 0
    END) AS missing_timing_orders,

    ROUND(
        100.0 * SUM(CASE
            WHEN delivered_minutes <= promised_minutes
            THEN 1 ELSE 0
        END)
        / NULLIF(SUM(CASE
            WHEN delivered_minutes IS NOT NULL
             AND promised_minutes IS NOT NULL
            THEN 1 ELSE 0
        END), 0), 2
    ) AS on_time_percentage

FROM dbo.cleaned_orders
WHERE created_at_ist >= '20260928'
GROUP BY hour_band;


-- =====================================================
-- Q6: Contribution Margin per Order - Day vs Night
-- Include operating costs of zero-order store nights
-- =====================================================

;WITH margin_summary AS
(
    SELECT
        hour_band,
        COUNT(*) AS total_orders,
        SUM(contribution_margin) AS total_margin
    FROM dbo.orders_with_economics
    WHERE created_at_ist >= '20260928'
    GROUP BY hour_band
),
zero_order_cost AS
(
    SELECT
        COALESCE(SUM(store_night_cost), 0)
            AS unallocated_cost
    FROM dbo.store_nights
    WHERE night_order_count = 0
      AND order_date >= '20260928'
)
SELECT
    m.hour_band,
    m.total_orders,

    ROUND(
        m.total_margin -
        CASE
            WHEN m.hour_band = 'night'
            THEN z.unallocated_cost
            ELSE 0
        END, 2
    ) AS final_contribution_margin,

    ROUND(
        (
            m.total_margin -
            CASE
                WHEN m.hour_band = 'night'
                THEN z.unallocated_cost
                ELSE 0
            END
        ) / NULLIF(m.total_orders, 0), 2
    ) AS margin_per_order

FROM margin_summary AS m
CROSS JOIN zero_order_cost AS z;


-- =====================================================
-- Q7: Worst Performing Night City
-- Based on contribution margin per order
-- =====================================================

;WITH city_margin AS
(
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(contribution_margin) AS total_margin
    FROM dbo.orders_with_economics
    WHERE hour_band = 'night'
      AND created_at_ist >= '20260928'
    GROUP BY city
),
city_zero_cost AS
(
    SELECT
        city,
        SUM(store_night_cost) AS zero_order_cost
    FROM dbo.store_nights
    WHERE night_order_count = 0
      AND order_date >= '20260928'
    GROUP BY city
),
city_performance AS
(
    SELECT
        c.city,
        c.night_orders,

        c.total_margin -
        COALESCE(z.zero_order_cost, 0)
            AS final_margin,

        (
            c.total_margin -
            COALESCE(z.zero_order_cost, 0)
        ) / NULLIF(c.night_orders, 0)
            AS margin_per_order

    FROM city_margin AS c
    LEFT JOIN city_zero_cost AS z
        ON c.city = z.city
)
SELECT
    city,
    night_orders,
    ROUND(final_margin, 2) AS final_margin,
    ROUND(margin_per_order, 2) AS margin_per_order,

    RANK() OVER (
        ORDER BY margin_per_order ASC
    ) AS worst_performance_rank

FROM city_performance
ORDER BY worst_performance_rank;


-- =====================================================
-- Q8: Night Customer Repeat Rate
-- Customers with at least two delivered night orders
-- =====================================================

;WITH customer_night_orders AS
(
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM dbo.cleaned_orders
    WHERE hour_band = 'night'
      AND created_at_ist >='20260928'
      AND customer_id IS NOT NULL
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS total_night_customers,

    SUM(CASE
        WHEN night_order_count >= 2 THEN 1
        ELSE 0
    END) AS repeat_night_customers,

    ROUND(
        100.0 * SUM(CASE
            WHEN night_order_count >= 2 THEN 1
            ELSE 0
        END) / NULLIF(COUNT(*), 0), 2
    ) AS night_repeat_rate

FROM customer_night_orders;


-- =====================================================
-- Q9: Refund Rate - Day vs Night
-- Percentage of delivered orders with a refund
-- =====================================================

SELECT
    hour_band,
    COUNT(*) AS total_orders,

    SUM(CASE
        WHEN refund_amount > 0 THEN 1
        ELSE 0
    END) AS refunded_orders,

    ROUND(SUM(refund_amount), 2)
        AS total_refund_amount,

    ROUND(
        100.0 * SUM(CASE
            WHEN refund_amount > 0 THEN 1
            ELSE 0
        END) / NULLIF(COUNT(*), 0), 2
    ) AS refund_percentage

FROM dbo.cleaned_orders
WHERE created_at_ist >= '20260928'
GROUP BY hour_band;


-- =====================================================
-- Q10: Number of Exact Duplicate Rows Removed
-- Across the complete raw dataset
-- =====================================================

;WITH exact_duplicates AS
(
    SELECT
        ROW_NUMBER() OVER
        (
            PARTITION BY
                order_id,
                customer_id,
                store_id,
                rider_id,
                city,
                created_at,
                source_system,
                status,
                gmv,
                discount,
                delivery_fee,
                promo_code,
                promised_minutes,
                delivered_minutes,
                is_test
            ORDER BY order_id
        ) AS row_num

    FROM dbo.raw_orders
)
SELECT
    COUNT(*) AS exact_duplicate_rows
FROM exact_duplicates
WHERE row_num > 1;


-- Additional validation:
-- Review all cleaning-stage removal counts

SELECT *
FROM dbo.data_quality_audit;


-- =====================================================
-- Q11: Number of Raw UTC Timestamp Rows
-- legacy_pos records contain UTC timestamps
-- =====================================================

SELECT
    source_system,
    COUNT(*) AS total_rows
FROM dbo.raw_orders
GROUP BY source_system;


SELECT
    COUNT(*) AS raw_utc_rows
FROM dbo.raw_orders
WHERE source_system = 'legacy_pos';


-- =====================================================
-- Q12: Free Delivery Experiment
-- Night orders per assigned user and percentage lift
-- =====================================================

SELECT
    TABLE_NAME,
    COLUMN_NAME,
    DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME LIKE '%experiment%'
   OR TABLE_NAME LIKE '%assignment%'
ORDER BY TABLE_NAME, ORDINAL_POSITION;

SELECT TOP 10 *
FROM dbo.experiment_assignment;

SELECT COUNT(*) AS total_assignments
FROM dbo.experiment_assignment;

EXEC sp_help 'dbo.experiment_assignment';


SELECT TOP 5 *
FROM dbo.experiment_assignment;

SELECT COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'experiment_assignment';