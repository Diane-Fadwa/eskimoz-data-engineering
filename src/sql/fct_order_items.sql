
CREATE OR REPLACE TABLE `{ORDER_ITEMS_TABLE}`
CLUSTER BY order_date, item_id
AS

WITH purchases AS (
    SELECT
        user_pseudo_id,
        event_timestamp,
        event_date,
        device.category AS device_category,
        geo.country AS country,
        ecommerce.purchase_revenue_in_usd AS order_revenue_usd,
        items,

                COALESCE(
            CASE
                WHEN ecommerce.transaction_id IS NULL
                  OR TRIM(ecommerce.transaction_id) = ''
                  OR LOWER(TRIM(ecommerce.transaction_id)) = '(not set)'
                THEN NULL
                ELSE TRIM(ecommerce.transaction_id)
            END,
            (
                SELECT
                    CASE
                        WHEN raw_id IS NULL
                          OR TRIM(raw_id) = ''
                          OR LOWER(TRIM(raw_id)) = '(not set)'
                        THEN NULL
                        ELSE TRIM(raw_id)
                    END
                FROM (
                    SELECT COALESCE(
                        value.string_value,
                        CAST(value.int_value AS STRING)
                    ) AS raw_id
                    FROM UNNEST(event_params)
                    WHERE key = 'transaction_id'
                    LIMIT 1
                )
            )
        ) AS transaction_id

    FROM `{RAW_TABLE}`
    WHERE event_name = 'purchase'
      AND user_pseudo_id IS NOT NULL
),

valid_purchases AS (
    SELECT *
    FROM purchases
    WHERE transaction_id IS NOT NULL
      AND TRIM(transaction_id) != ''
),

ranked_purchases AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY user_pseudo_id, transaction_id
            ORDER BY event_timestamp
        ) AS purchase_rank
    FROM valid_purchases
),

deduplicated_orders AS (
    SELECT *
    FROM ranked_purchases
    WHERE purchase_rank = 1
)

SELECT
    CONCAT(
        orders.user_pseudo_id,
        '|',
        orders.transaction_id
    ) AS order_key,

    orders.user_pseudo_id,
    orders.transaction_id,

    PARSE_DATE('%Y%m%d', orders.event_date) AS order_date,

    orders.event_timestamp AS order_timestamp,
    orders.device_category,
    orders.country,

    item_offset AS item_position,
    item.item_id,
    item.item_name,
    item.item_brand,
    item.item_variant,
    item.item_category,
    item.item_category2,
    item.item_category3,
    item.item_category4,
    item.item_category5,

    item.quantity AS quantity,
    item.price_in_usd AS unit_price_usd,

    COALESCE(
        item.item_revenue_in_usd,
        item.price_in_usd * item.quantity
    ) AS item_revenue_usd

FROM deduplicated_orders AS orders
CROSS JOIN UNNEST(orders.items) AS item
    WITH OFFSET AS item_offset

WHERE item.item_id IS NOT NULL
  AND item.item_id != '(not set)'
  AND item.quantity IS NOT NULL
