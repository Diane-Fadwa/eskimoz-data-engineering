
"""Calculate GA4 business KPIs and export Markdown and CSV reports."""

import csv
from pathlib import Path

from google.cloud import bigquery

from src.business_rules import (
    arithmetic_mean,
    channel_case_sql,
    weighted_average,
)
from src.config import (
    GCP_PROJECT_ID,
    BQ_LOCATION,
    BQ_RAW_DATASET,
    BQ_MARTS_DATASET,
)


RAW_TABLE = f"{GCP_PROJECT_ID}.{BQ_RAW_DATASET}.ga4_events"
SESSIONS_TABLE = f"{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.fct_sessions"
ORDERS_TABLE = f"{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.fct_orders"
ORDER_ITEMS_TABLE = f"{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.fct_order_items"

REPORT_DIR = Path(__file__).resolve().parent.parent / "reports"
CSV_PATH = REPORT_DIR / "kpis.csv"
MD_PATH = REPORT_DIR / "kpis.md"


def run_query(client: bigquery.Client, query: str) -> list:
    """Execute a BigQuery query and return its rows."""

    return list(
        client.query(query, location=BQ_LOCATION).result()
    )


def add_record(
    records: list,
    metric: str,
    dimension: str,
    value,
    unit: str = "",
    notes: str = "",
) -> None:
    """Add one KPI result to the export collection."""

    records.append(
        {
            "metric": metric,
            "dimension": dimension,
            "value": value,
            "unit": unit,
            "notes": notes,
        }
    )


def format_number(value, decimals: int = 2) -> str:
    if value is None:
        return "N/A"

    return f"{float(value):,.{decimals}f}"


def format_percent(value) -> str:
    if value is None:
        return "N/A"

    return f"{float(value) * 100:.2f}%"


def calculate_conversion(client, records, sections):
    """Calculate global, channel and monthly conversion rates."""

    global_query = f"""
        SELECT
            SUM(sessions) AS sessions,
            SUM(orders) AS orders,
            SAFE_DIVIDE(SUM(orders), SUM(sessions)) AS conversion_rate
        FROM `{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.agg_daily_channel`
    """

    global_row = run_query(client, global_query)[0]

    add_record(
        records,
        "Global conversion rate",
        "All channels",
        global_row["conversion_rate"],
        "ratio",
        "Orders / sessions",
    )

    channel_query = f"""
        SELECT
            channel,
            SUM(sessions) AS sessions,
            SUM(orders) AS orders,
            SAFE_DIVIDE(SUM(orders), SUM(sessions)) AS conversion_rate
        FROM `{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.agg_daily_channel`
        GROUP BY channel
        ORDER BY conversion_rate DESC
    """

    channel_rows = run_query(client, channel_query)

    channel_rates = [
        float(row["conversion_rate"])
        for row in channel_rows
        if row["conversion_rate"] is not None
    ]

    average_channel_rate = arithmetic_mean(channel_rates)

    add_record(
        records,
        "Average channel conversion rate",
        "Unweighted channel average",
        average_channel_rate,
        "ratio",
        "Arithmetic mean of channel conversion rates",
    )

    sections.append("## 1. Conversion rate")

    sections.append(
        f"- Global conversion rate: "
        f"**{format_percent(global_row['conversion_rate'])}**"
    )
    sections.append(
        f"- Total sessions: {global_row['sessions']:,}"
    )
    sections.append(
        f"- Total orders: {global_row['orders']:,}"
    )
    sections.append(
        f"- Average channel conversion rate: "
        f"**{format_percent(average_channel_rate)}**"
    )

    sections.append("\n### Conversion by channel\n")
    sections.append(
        "| Channel | Sessions | Orders | Conversion rate |\n"
        "|---|---:|---:|---:|"
    )

    for row in channel_rows:
        rate = format_percent(row["conversion_rate"])

        sections.append(
            f"| {row['channel']} | {row['sessions']:,} "
            f"| {row['orders']:,} | {rate} |"
        )

        add_record(
            records,
            "Conversion rate",
            row["channel"],
            row["conversion_rate"],
            "ratio",
            f"{row['orders']} orders / {row['sessions']} sessions",
        )

    monthly_query = f"""
        SELECT
            FORMAT_DATE('%Y-%m', session_date) AS month,
            SUM(sessions) AS sessions,
            SUM(orders) AS orders,
            SAFE_DIVIDE(SUM(orders), SUM(sessions)) AS conversion_rate
        FROM `{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.agg_daily_channel`
        GROUP BY month
        ORDER BY month
    """

    monthly_rows = run_query(client, monthly_query)

    sections.append("\n### Monthly conversion\n")
    sections.append(
        "| Month | Sessions | Orders | Conversion rate |\n"
        "|---|---:|---:|---:|"
    )

    for row in monthly_rows:
        sections.append(
            f"| {row['month']} | {row['sessions']:,} "
            f"| {row['orders']:,} "
            f"| {format_percent(row['conversion_rate'])} |"
        )

        add_record(
            records,
            "Monthly conversion rate",
            row["month"],
            row["conversion_rate"],
            "ratio",
            f"{row['orders']} orders / {row['sessions']} sessions",
        )


def calculate_aov(client, records, sections):
    """Calculate global and channel average order values."""

    query = f"""
        SELECT
            channel,
            SUM(orders) AS orders,
            SUM(revenue_usd) AS revenue_usd,
            SAFE_DIVIDE(SUM(revenue_usd), SUM(orders)) AS aov
        FROM `{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.agg_daily_channel`
        GROUP BY channel
        ORDER BY aov DESC
    """

    rows = run_query(client, query)

    total_orders = sum(row["orders"] for row in rows)
    total_revenue = sum(float(row["revenue_usd"] or 0) for row in rows)

    global_aov = (
        total_revenue / total_orders
        if total_orders
        else None
    )

    channel_aovs = [
        float(row["aov"])
        for row in rows
        if row["aov"] is not None
    ]

    average_channel_aov = arithmetic_mean(channel_aovs)

    add_record(
        records,
        "Global AOV",
        "All channels",
        global_aov,
        "USD",
        "Total revenue / total orders",
    )

    add_record(
        records,
        "Average channel AOV",
        "Unweighted channel average",
        average_channel_aov,
        "USD",
        "Arithmetic mean of channel AOVs",
    )

    sections.append("\n## 2. Average Order Value (AOV)\n")

    sections.append(
        f"- Global AOV: **${format_number(global_aov)}**"
    )
    sections.append(
        f"- Average channel AOV: "
        f"**${format_number(average_channel_aov)}**"
    )

    sections.append("\n### AOV by channel\n")
    sections.append(
        "| Channel | Orders | Revenue (USD) | AOV (USD) |\n"
        "|---|---:|---:|---:|"
    )

    for row in rows:
        sections.append(
            f"| {row['channel']} | {row['orders']:,} "
            f"| {format_number(row['revenue_usd'])} "
            f"| {format_number(row['aov'])} |"
        )

        add_record(
            records,
            "AOV",
            row["channel"],
            row["aov"],
            "USD",
            f"{row['orders']} orders",
        )




def calculate_product_prices(client, records, sections):
    """Compare simple and quantity-weighted unit prices by category."""

    query = f"""
        WITH products AS (
            SELECT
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
                unit_price_usd,
                quantity
            FROM `{ORDER_ITEMS_TABLE}`
            WHERE unit_price_usd IS NOT NULL
              AND quantity > 0
        )

        SELECT
            category,
            COUNT(*) AS item_rows,
            SUM(quantity) AS total_quantity,

            ARRAY_AGG(
                STRUCT(
                    unit_price_usd AS price,
                    quantity AS quantity
                )
            ) AS product_values

        FROM products
        GROUP BY category
    """

    rows = run_query(client, query)

    results = []

    for row in rows:
        product_values = row["product_values"]

        prices = [
            float(item["price"])
            for item in product_values
        ]

        quantities = [
            float(item["quantity"])
            for item in product_values
        ]

        # Simple arithmetic mean: every item row has equal weight.
        simple_price = arithmetic_mean(prices)

        # Weighted mean: every item row is weighted by its quantity.
        weighted_price = weighted_average(prices, quantities)

        absolute_gap = (
            abs(simple_price - weighted_price)
            if simple_price is not None and weighted_price is not None
            else None
        )

        results.append({
            "category": row["category"],
            "item_rows": row["item_rows"],
            "total_quantity": row["total_quantity"],
            "simple_average_price": simple_price,
            "weighted_average_price": weighted_price,
            "absolute_gap": absolute_gap,
        })

    results.sort(
        key=lambda row: (
            row["absolute_gap"]
            if row["absolute_gap"] is not None
            else -1
        ),
        reverse=True,
    )

    sections.append("\n## 3. Product unit prices\n")

    sections.append(
        "The simple average gives equal weight to each item row. "
        "The weighted average accounts for purchased quantities. "
        "Both averages are calculated in Python using reusable "
        "and unit-tested business rules."
    )

    sections.append(
        "\n| Category | Item rows | Quantity | Simple average (USD) "
        "| Weighted average (USD) | Absolute gap |\n"
        "|---|---:|---:|---:|---:|---:|"
    )

    for row in results:
        sections.append(
            f"| {row['category']} | {row['item_rows']:,} "
            f"| {row['total_quantity']:,} "
            f"| {format_number(row['simple_average_price'])} "
            f"| {format_number(row['weighted_average_price'])} "
            f"| {format_number(row['absolute_gap'])} |"
        )

        add_record(
            records,
            "Simple average unit price",
            row["category"],
            row["simple_average_price"],
            "USD",
        )

        add_record(
            records,
            "Quantity-weighted unit price",
            row["category"],
            row["weighted_average_price"],
            "USD",
        )

    if results:
        biggest_gap = results[0]

        sections.append(
            f"\n**Biggest difference:** {biggest_gap['category']} "
            f"with an absolute gap of "
            f"**${format_number(biggest_gap['absolute_gap'])}**."
        )

        add_record(
            records,
            "Biggest unit price gap",
            biggest_gap["category"],
            biggest_gap["absolute_gap"],
            "USD",
        )



def calculate_engagement(client, records, sections):
    """Calculate session and user engagement statistics."""

    query = f"""
        WITH per_user AS (
            SELECT
                user_pseudo_id,
                SUM(engagement_seconds) AS total_user_engagement,
                AVG(engagement_seconds) AS average_session_engagement
            FROM `{SESSIONS_TABLE}`
            GROUP BY user_pseudo_id
        ),

        session_metrics AS (
            SELECT
                AVG(engagement_seconds) AS mean_session_engagement,

                APPROX_QUANTILES(
                    engagement_seconds,
                    100
                )[OFFSET(50)] AS median_session_engagement

            FROM `{SESSIONS_TABLE}`
        )

        SELECT
            session_metrics.mean_session_engagement,
            session_metrics.median_session_engagement,

            AVG(per_user.total_user_engagement)
                AS mean_engagement_per_user,

            AVG(per_user.average_session_engagement)
                AS average_user_mean_engagement

        FROM per_user
        CROSS JOIN session_metrics
        GROUP BY
            session_metrics.mean_session_engagement,
            session_metrics.median_session_engagement
    """

    row = run_query(client, query)[0]

    mean_session = row["mean_session_engagement"]
    median_session = row["median_session_engagement"]
    mean_user_total = row["mean_engagement_per_user"]
    average_user_mean = row["average_user_mean_engagement"]

    values = [
        ("Mean engagement per session", mean_session),
        ("Median engagement per session", median_session),
        ("Mean total engagement per user", mean_user_total),
        ("Average user mean engagement", average_user_mean),
    ]

    sections.append("\n## 4. Engagement analysis\n")

    for metric, value in values:
        sections.append(
            f"- {metric}: **{format_number(value)} seconds**"
        )

        add_record(
            records,
            metric,
            "All users",
            value,
            "seconds",
        )

    sections.append(
        "\n**Recommendation:** use the median alongside the mean "
        "session engagement to reduce the influence of unusually "
        "long sessions. For user-level comparisons, use the average "
        "of each user's mean session engagement so that users with "
        "many sessions do not automatically dominate the result."
    )


def calculate_rolling_conversion(client, records, sections):
    """Compare rolling conversion based on sums and daily averages."""

    query = f"""
        WITH calendar AS (
            SELECT day
            FROM UNNEST(
                GENERATE_DATE_ARRAY(
                    (SELECT MIN(session_date) FROM `{SESSIONS_TABLE}`),
                    (SELECT MAX(session_date) FROM `{SESSIONS_TABLE}`)
                )
            ) AS day
        ),

        daily AS (
            SELECT
                session_date,
                SUM(orders) AS orders,
                SUM(sessions) AS sessions
            FROM `{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.agg_daily_channel`
            GROUP BY session_date
        ),

        daily_complete AS (
            SELECT
                calendar.day,
                COALESCE(daily.orders, 0) AS orders,
                COALESCE(daily.sessions, 0) AS sessions,

                COALESCE(
                    SAFE_DIVIDE(daily.orders, daily.sessions),
                    0
                ) AS daily_conversion_rate

            FROM calendar
            LEFT JOIN daily
                ON calendar.day = daily.session_date
        ),

        rolling AS (
            SELECT
                day,

                SUM(orders) OVER window_7d AS rolling_orders,
                SUM(sessions) OVER window_7d AS rolling_sessions,

                AVG(daily_conversion_rate)
                    OVER window_7d AS average_daily_conversion,

                COUNT(*) OVER window_7d AS window_days

            FROM daily_complete

            WINDOW window_7d AS (
                ORDER BY day
                ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
            )
        ),

        comparisons AS (
            SELECT
                day,
                SAFE_DIVIDE(
                    rolling_orders,
                    rolling_sessions
                ) AS rolling_conversion,

                average_daily_conversion,

                ABS(
                    SAFE_DIVIDE(
                        rolling_orders,
                        rolling_sessions
                    ) - average_daily_conversion
                ) AS absolute_difference,

                rolling_orders,
                rolling_sessions

            FROM rolling
            WHERE window_days = 7
        )

        SELECT *
        FROM comparisons
        ORDER BY absolute_difference DESC
        LIMIT 1
    """

    rows = run_query(client, query)

    sections.append("\n## 5. Rolling 7-day conversion\n")

    if not rows:
        sections.append("Not enough daily data for a 7-day comparison.")
        return

    row = rows[0]

    sections.append(
        f"- Date with maximum difference: **{row['day']}**"
    )
    sections.append(
        f"- Rolling conversion (ratio of sums): "
        f"**{format_percent(row['rolling_conversion'])}**"
    )
    sections.append(
        f"- Mean of daily conversion rates: "
        f"**{format_percent(row['average_daily_conversion'])}**"
    )
    sections.append(
        f"- Maximum absolute difference: "
        f"**{row['absolute_difference'] * 100:.2f} percentage points (pp)**"
    )

    sections.append(
        "\nThe ratio of sums weights each day by its session volume. "
        "The mean of daily rates gives each day equal weight. "
        "The ratio of sums is generally more representative of "
        "overall conversion performance. The maximum absolute "
        "difference is expressed in percentage points (pp)."
    )

    add_record(
        records,
        "Rolling 7-day conversion",
        str(row["day"]),
        row["rolling_conversion"],
        "ratio",
    )

    add_record(
        records,
        "Mean daily conversion over 7 days",
        str(row["day"]),
        row["average_daily_conversion"],
        "ratio",
    )

    add_record(
        records,
        "Maximum rolling conversion difference",
        str(row["day"]),
        row["absolute_difference"],
        "ratio",
        "Absolute difference between the two methods",
    )




def calculate_self_referrals(client, records, sections):
    """Measure self-referrals and historical last-external attribution."""

    channel_expression = channel_case_sql(
        "last_external.source",
        "last_external.medium",
    )

    query = f"""
        WITH event_sources AS (
            SELECT
                user_pseudo_id,
                event_timestamp,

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
                ) AS medium

            FROM `{RAW_TABLE}`
            WHERE user_pseudo_id IS NOT NULL
        ),

        session_flags AS (
            SELECT
                user_pseudo_id,
                ga_session_id,

                MIN(
                    IF(
                        LOWER(TRIM(COALESCE(source, ''))) IN (
                            'shop.googlemerchandisestore.com',
                            'googlemerchandisestore.com'
                        ),
                        event_timestamp,
                        NULL
                    )
                ) AS first_self_referral_timestamp,

                MIN(
                    IF(
                        source IS NOT NULL
                        AND TRIM(source) != ''
                        AND LOWER(TRIM(source)) NOT IN (
                            'shop.googlemerchandisestore.com',
                            'googlemerchandisestore.com',
                            '(direct)',
                            '(data deleted)'
                        )
                        AND LOWER(TRIM(COALESCE(medium, ''))) != '(none)',
                        event_timestamp,
                        NULL
                    )
                ) AS first_external_timestamp

            FROM event_sources
            WHERE ga_session_id IS NOT NULL
            GROUP BY user_pseudo_id, ga_session_id
        ),

        self_referral_orders AS (
            SELECT
                orders.order_key,
                orders.user_pseudo_id,
                orders.order_timestamp,
                flags.first_self_referral_timestamp,
                flags.first_external_timestamp

            FROM `{ORDERS_TABLE}` AS orders

            JOIN session_flags AS flags
                ON orders.session_key = CONCAT(
                    orders.user_pseudo_id,
                    '|',
                    flags.ga_session_id
                )

            WHERE flags.first_self_referral_timestamp IS NOT NULL
        ),

        external_candidates AS (
            SELECT
                orders.order_key,
                events.source,
                events.medium,
                events.event_timestamp,

                ROW_NUMBER() OVER (
                    PARTITION BY orders.order_key
                    ORDER BY events.event_timestamp DESC
                ) AS candidate_rank

            FROM self_referral_orders AS orders

            LEFT JOIN event_sources AS events
                ON events.user_pseudo_id = orders.user_pseudo_id
                AND events.event_timestamp
                    < orders.first_self_referral_timestamp

                AND events.event_timestamp
                    < UNIX_MICROS(orders.order_timestamp)

                AND events.source IS NOT NULL
                AND TRIM(events.source) != ''

                AND LOWER(TRIM(events.source)) NOT IN (
                    'shop.googlemerchandisestore.com',
                    'googlemerchandisestore.com',
                    '(direct)',
                    '(data deleted)'
                )

                AND LOWER(TRIM(COALESCE(events.medium, '')))
                    != '(none)'
        ),

        last_external_by_order AS (
            SELECT
                order_key,
                source,
                medium,
                event_timestamp

            FROM external_candidates
            WHERE candidate_rank = 1
        ),

        classified_orders AS (
            SELECT
                orders.*,
                last_external.source,
                last_external.medium,
                last_external.event_timestamp AS external_timestamp,

                CASE
                    WHEN last_external.source IS NOT NULL
                    THEN {channel_expression}
                    ELSE NULL
                END AS last_external_channel

            FROM self_referral_orders AS orders

            LEFT JOIN last_external_by_order AS last_external
                USING (order_key)
        ),

        channel_counts AS (
            SELECT
                last_external_channel AS channel,
                COUNT(*) AS orders

            FROM classified_orders
            WHERE last_external_channel IS NOT NULL
            GROUP BY last_external_channel
        )

        SELECT
            (SELECT COUNT(*) FROM `{ORDERS_TABLE}`)
                AS total_orders,

            COUNT(*) AS self_referral_orders,

            COUNTIF(
                first_external_timestamp IS NOT NULL
                AND first_external_timestamp
                    < first_self_referral_timestamp
            ) AS same_session_external_orders,

            COUNTIF(
                external_timestamp IS NOT NULL
            ) AS historically_reattributed_orders,

            COUNTIF(
                external_timestamp IS NULL
            ) AS orders_without_prior_external,

            ARRAY(
                SELECT AS STRUCT channel, orders
                FROM channel_counts
                ORDER BY orders DESC
            ) AS channel_breakdown

        FROM classified_orders
    """

    row = run_query(client, query)[0]

    total_orders = row["total_orders"]
    self_orders = row["self_referral_orders"]
    same_session_external = row["same_session_external_orders"]
    reattributed_orders = row["historically_reattributed_orders"]
    without_prior_external = row["orders_without_prior_external"]

    self_share = self_orders / total_orders if total_orders else None
    reattribution_share = (
        reattributed_orders / self_orders if self_orders else None
    )
    without_prior_share = (
        without_prior_external / self_orders if self_orders else None
    )

    sections.append("\n## 6. Self-referral analysis\n")
    sections.append(f"- Total orders: **{total_orders:,}**")
    sections.append(
        f"- Orders in sessions containing self-referrals: "
        f"**{self_orders:,}**"
    )
    sections.append(
        f"- Self-referral order share: **{format_percent(self_share)}**"
    )
    sections.append(
        f"- Orders with an external source before self-referral "
        f"in the same session: **{same_session_external:,}**"
    )
    sections.append(
        f"- Orders reattributed using the last historical external source: "
        f"**{reattributed_orders:,}**"
    )
    sections.append(
        f"- Historical reattribution share: "
        f"**{format_percent(reattribution_share)}**"
    )
    sections.append(
        f"- Orders without a prior external source: "
        f"**{without_prior_external:,}**"
    )
    sections.append(
        f"- Share without a prior external source: "
        f"**{format_percent(without_prior_share)}**"
    )

    sections.append("\n### Last external channel before self-referral\n")
    sections.append("| Channel | Orders |")
    sections.append("|---|---:|")

    for item in row["channel_breakdown"]:
        channel = item["channel"]
        count = item["orders"]
        sections.append(f"| {channel} | {count:,} |")

        add_record(
            records,
            "Self-referral reattributed orders",
            channel,
            count,
            "orders",
        )

    add_record(records, "Self-referral order share", "All orders",
               self_share, "ratio")

    add_record(records, "Historical reattribution share",
               "Self-referral orders", reattribution_share, "ratio",
               "Last external source before the first self-referral")

    add_record(records, "Self-referral orders reattributed",
               "Self-referral orders", reattributed_orders, "orders")

    add_record(records, "Self-referral orders without prior external source",
               "Self-referral orders", without_prior_external, "orders")

    add_record(records, "Share without prior external source",
               "Self-referral orders", without_prior_share, "ratio")

def calculate_order_consistency(client, records, sections):
    """Reconcile orders by channel, device and country in one query."""

    query = f"""
        SELECT
            COALESCE(s.channel, 'Unknown') AS channel,
            COALESCE(s.device_category, 'Unknown') AS device_category,
            COALESCE(s.country, 'Unknown') AS country,

            COUNT(DISTINCT o.order_key) AS orders,
            SUM(o.order_revenue_usd) AS revenue_usd

        FROM `{ORDERS_TABLE}` AS o

        LEFT JOIN `{SESSIONS_TABLE}` AS s
            ON o.session_key = s.session_key

        GROUP BY channel, device_category, country
        ORDER BY orders DESC
    """

    rows = run_query(client, query)

    sections.append("\n## 7. Order consistency by dimensions\n")

    sections.append(
        "This query reconciles deduplicated orders with their sessions "
        "and groups the results by acquisition channel, device and country. "
        "The table below shows the 10 largest combinations. "
        "The complete breakdown is available in the CSV export."
    )

    sections.append(
        "\n| Channel | Device | Country | Orders | Revenue (USD) |\n"
        "|---|---|---|---:|---:|"
    )

    total_orders = 0
    total_revenue = 0.0

    for index, row in enumerate(rows):
        orders = int(row["orders"])
        revenue = float(row["revenue_usd"] or 0)

        total_orders += orders
        total_revenue += revenue

        if index < 10:
            sections.append(
                f"| {row['channel']} | {row['device_category']} "
                f"| {row['country']} | {orders:,} "
                f"| {format_number(revenue)} |"
            )

        add_record(
            records,
            "Orders by channel/device/country",
            f"{row['channel']} / {row['device_category']} / "
            f"{row['country']}",
            orders,
            "orders",
            f"Revenue: {format_number(revenue)} USD",
        )

    sections.append(
        f"\n**Reconciled total:** {total_orders:,} orders and "
        f"${format_number(total_revenue)} revenue."
    )

    add_record(
        records,
        "Reconciled orders total",
        "All dimensions",
        total_orders,
        "orders",
    )

    add_record(
        records,
        "Reconciled revenue total",
        "All dimensions",
        total_revenue,
        "USD",
    )


def export_reports(records: list, sections: list) -> None:
    """Write the KPI results to CSV and Markdown."""

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    with CSV_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "metric",
                "dimension",
                "value",
                "unit",
                "notes",
            ],
        )

        writer.writeheader()
        writer.writerows(records)

    title = "# GA4 KPI Report\n\n"
    introduction = (
        "This report covers the GA4 ecommerce sample from "
        "2020-11-01 to 2021-01-31.\n\n"
        "Currency: USD. Conversion rate = orders / sessions. "
        "AOV = revenue / orders.\n\n"
    )

    MD_PATH.write_text(
        title + introduction + "\n".join(sections),
        encoding="utf-8",
    )

    print("\nKPI reports generated successfully.")
    print(f"Markdown: {MD_PATH}")
    print(f"CSV: {CSV_PATH}")
    print(f"Metrics exported: {len(records)}")


def main() -> None:
    """Run all KPI calculations and export the reports."""

    client = bigquery.Client(project=GCP_PROJECT_ID)

    records = []
    sections = []

    print("Starting GA4 KPI calculations...")

    calculate_conversion(client, records, sections)
    calculate_aov(client, records, sections)
    calculate_product_prices(client, records, sections)
    calculate_engagement(client, records, sections)
    calculate_rolling_conversion(client, records, sections)
    calculate_self_referrals(client, records, sections)
    calculate_order_consistency(client, records, sections)

    export_reports(records, sections)

    print("All KPI calculations completed.")


if __name__ == "__main__":
    main()
