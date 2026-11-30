CREATE OR REPLACE TABLE `{DAILY_CHANNEL_TABLE}`
CLUSTER BY channel, device_category
AS

SELECT
    session_date,
    channel,
    device_category,

    COUNT(*) AS sessions,
    COUNT(DISTINCT user_pseudo_id) AS users,
    COUNTIF(is_engaged) AS engaged_sessions,

    SUM(orders) AS orders,
    SUM(revenue_usd) AS revenue_usd,

    SUM(pageviews) AS pageviews,
    SUM(engagement_seconds) AS engagement_seconds

FROM `{SESSIONS_TABLE}`

GROUP BY
    session_date,
    channel,
    device_category
