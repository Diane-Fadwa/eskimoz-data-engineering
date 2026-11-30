
CREATE OR REPLACE TABLE `{SESSIONS_TABLE}`
CLUSTER BY channel, device_category
AS

WITH events AS (
    SELECT
        user_pseudo_id,
        event_name,
        event_timestamp,
        event_date,
        device.category AS device_category,
        geo.country AS country,

        (
            SELECT COALESCE(
                value.string_value,
                CAST(value.int_value AS STRING),
                CAST(value.float_value AS STRING),
                CAST(value.double_value AS STRING)
            )
            FROM UNNEST(event_params)
            WHERE key = 'ga_session_id'
            LIMIT 1
        ) AS ga_session_id,

        (
            SELECT value.string_value
            FROM UNNEST(event_params)
            WHERE key = 'source'
            LIMIT 1
        ) AS source,

        (
            SELECT value.string_value
            FROM UNNEST(event_params)
            WHERE key = 'medium'
            LIMIT 1
        ) AS medium,

        (
            SELECT value.string_value
            FROM UNNEST(event_params)
            WHERE key = 'campaign'
            LIMIT 1
        ) AS campaign,

        (
            SELECT SAFE_CAST(
                COALESCE(
                    CAST(value.int_value AS STRING),
                    value.string_value
                ) AS INT64
            )
            FROM UNNEST(event_params)
            WHERE key = 'engagement_time_msec'
            LIMIT 1
        ) AS engagement_time_msec,

        (
            SELECT SAFE_CAST(
                COALESCE(
                    CAST(value.int_value AS STRING),
                    value.string_value
                ) AS INT64
            )
            FROM UNNEST(event_params)
            WHERE key = 'session_engaged'
            LIMIT 1
        ) AS session_engaged,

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

        ecommerce.purchase_revenue_in_usd AS purchase_revenue_usd

    FROM `{RAW_TABLE}`
    WHERE user_pseudo_id IS NOT NULL
),

session_events AS (
    SELECT *
    FROM events
    WHERE ga_session_id IS NOT NULL
),

session_attribution AS (
    SELECT
        user_pseudo_id,
        ga_session_id,

        ARRAY_AGG(
            IF(
                source IS NOT NULL
                AND TRIM(source) != ''
                AND LOWER(TRIM(source)) NOT IN (
                    'shop.googlemerchandisestore.com',
                    'googlemerchandisestore.com',
                    '(direct)',
                    '(data deleted)'
                ),
                STRUCT(source, medium, campaign),
                NULL
            )
            IGNORE NULLS
            ORDER BY event_timestamp
            LIMIT 1
        )[SAFE_OFFSET(0)] AS first_external,

        ARRAY_AGG(
            IF(
                LOWER(TRIM(COALESCE(source, ''))) = '(direct)'
                OR LOWER(TRIM(COALESCE(medium, ''))) = '(none)',
                STRUCT(source, medium, campaign),
                NULL
            )
            IGNORE NULLS
            ORDER BY event_timestamp
            LIMIT 1
        )[SAFE_OFFSET(0)] AS first_direct

    FROM session_events
    GROUP BY user_pseudo_id, ga_session_id
),

deduplicated_purchases AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY user_pseudo_id, transaction_id
            ORDER BY event_timestamp
        ) AS purchase_rank
    FROM events
    WHERE event_name = 'purchase'
      AND transaction_id IS NOT NULL
),

session_orders AS (
    SELECT
        user_pseudo_id,
        ga_session_id,
        COUNT(*) AS order_count,
        SUM(COALESCE(purchase_revenue_usd, 0)) AS revenue_usd
    FROM deduplicated_purchases
    WHERE purchase_rank = 1
      AND ga_session_id IS NOT NULL
    GROUP BY user_pseudo_id, ga_session_id
),

session_metrics AS (
    SELECT
        user_pseudo_id,
        ga_session_id,

        ARRAY_AGG(
            PARSE_DATE('%Y%m%d', event_date)
            ORDER BY event_timestamp
            LIMIT 1
        )[OFFSET(0)] AS session_date,

        TIMESTAMP_MICROS(MIN(event_timestamp))
            AS first_event_timestamp,

        ARRAY_AGG(
            device_category IGNORE NULLS
            ORDER BY event_timestamp
            LIMIT 1
        )[SAFE_OFFSET(0)] AS device_category,

        ARRAY_AGG(
            country IGNORE NULLS
            ORDER BY event_timestamp
            LIMIT 1
        )[SAFE_OFFSET(0)] AS country,

        LOGICAL_OR(session_engaged = 1) AS is_engaged,

        SUM(COALESCE(engagement_time_msec, 0)) / 1000.0
            AS engagement_seconds,

        COUNTIF(event_name = 'page_view') AS pageviews

    FROM session_events
    GROUP BY user_pseudo_id, ga_session_id
)

SELECT
    CONCAT(
        metrics.user_pseudo_id,
        '|',
        metrics.ga_session_id
    ) AS session_key,

    metrics.user_pseudo_id,
    metrics.ga_session_id,
    metrics.session_date,
    metrics.first_event_timestamp,

    COALESCE(
        attribution.first_external.source,
        attribution.first_direct.source
    ) AS session_source,

    COALESCE(
        attribution.first_external.medium,
        attribution.first_direct.medium
    ) AS session_medium,

    COALESCE(
        attribution.first_external.campaign,
        attribution.first_direct.campaign
    ) AS session_campaign,

    {CHANNEL_SQL} AS channel,

    metrics.device_category,
    metrics.country,
    COALESCE(metrics.is_engaged, FALSE) AS is_engaged,
    metrics.engagement_seconds,
    metrics.pageviews,

    COALESCE(orders.order_count, 0) AS orders,
    COALESCE(orders.revenue_usd, 0) AS revenue_usd

FROM session_metrics AS metrics

LEFT JOIN session_attribution AS attribution
    USING (user_pseudo_id, ga_session_id)

LEFT JOIN session_orders AS orders
    USING (user_pseudo_id, ga_session_id)
