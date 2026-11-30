CREATE OR REPLACE TABLE `{ORDERS_TABLE}`
    CLUSTER BY order_date, user_pseudo_id
    AS

    WITH purchases AS (
        SELECT
            user_pseudo_id,
            event_timestamp,
            event_date,
            device.category AS device_category,
            geo.country AS country,
            ecommerce.purchase_revenue_in_usd AS order_revenue_usd,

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
            ) AS transaction_id,

            (
                SELECT COALESCE(
                    value.string_value,
                    CAST(value.int_value AS STRING)
                )
                FROM UNNEST(event_params)
                WHERE key = 'ga_session_id'
                LIMIT 1
            ) AS ga_session_id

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

    order_audit AS (
        SELECT
            user_pseudo_id,
            transaction_id,
            COUNT(*) AS purchase_event_count,
            COUNT(DISTINCT order_revenue_usd) AS distinct_revenue_values
        FROM valid_purchases
        GROUP BY user_pseudo_id, transaction_id
    ),

    ranked_purchases AS (
        SELECT
            *,
            ROW_NUMBER() OVER (
                PARTITION BY user_pseudo_id, transaction_id
                ORDER BY event_timestamp
            ) AS purchase_rank
        FROM valid_purchases
    )

    SELECT
        CONCAT(
            ranked.user_pseudo_id,
            '|',
            ranked.transaction_id
        ) AS order_key,

        ranked.user_pseudo_id,
        ranked.transaction_id,

        IF(
            ranked.ga_session_id IS NOT NULL,
            CONCAT(ranked.user_pseudo_id, '|', ranked.ga_session_id),
            NULL
        ) AS session_key,

        TIMESTAMP_MICROS(ranked.event_timestamp) AS order_timestamp,
        PARSE_DATE('%Y%m%d', ranked.event_date) AS order_date,

        ranked.device_category,
        ranked.country,
        ranked.order_revenue_usd,

        audit.purchase_event_count,
        audit.purchase_event_count > 1 AS has_duplicate_purchase_events,
        audit.distinct_revenue_values > 1 AS has_revenue_conflict

    FROM ranked_purchases AS ranked
    JOIN order_audit AS audit
        USING (user_pseudo_id, transaction_id)

    WHERE ranked.purchase_rank = 1
