CREATE OR REPLACE TABLE `{PRODUCTS_TABLE}`
CLUSTER BY category, item_id
AS

WITH categorized_items AS (
    SELECT
        item_id,
        item_name,
        COALESCE(
            (
                SELECT category_value
                FROM UNNEST([
                    item_category,
                    item_category2,
                    item_category3,
                    item_category4,
                    item_category5
                ]) AS category_value
                WHERE category_value IS NOT NULL
                  AND TRIM(category_value) != ''
                  AND LOWER(TRIM(category_value)) != '(not set)'
                LIMIT 1
            ),
            'Uncategorized'
        ) AS category,
        order_key,
        quantity,
        unit_price_usd,
        item_revenue_usd
    FROM `{ORDER_ITEMS_TABLE}`
    WHERE item_id IS NOT NULL
      AND TRIM(item_id) != ''
),

product_order_totals AS (
    SELECT
        item_id,
        item_name,
        category,
        order_key,
        SUM(quantity) AS order_quantity
    FROM categorized_items
    GROUP BY item_id, item_name, category, order_key
),

product_order_metrics AS (
    SELECT
        item_id,
        item_name,
        category,
        AVG(order_quantity) AS avg_quantity_per_order,
        COUNT(*) AS orders_count
    FROM product_order_totals
    GROUP BY item_id, item_name, category
)

SELECT
    items.item_id,
    items.item_name,
    items.category,
    SUM(items.quantity) AS total_quantity,
    SUM(items.item_revenue_usd) AS total_revenue_usd,
    SAFE_DIVIDE(
        SUM(items.item_revenue_usd),
        SUM(items.quantity)
    ) AS weighted_avg_unit_price_usd,
    AVG(items.unit_price_usd) AS simple_avg_unit_price_usd,
    metrics.avg_quantity_per_order,
    metrics.orders_count
FROM categorized_items AS items
JOIN product_order_metrics AS metrics
    ON items.item_id = metrics.item_id
   AND items.item_name IS NOT DISTINCT FROM metrics.item_name
   AND items.category = metrics.category
GROUP BY
    items.item_id,
    items.item_name,
    items.category,
    metrics.avg_quantity_per_order,
    metrics.orders_count
