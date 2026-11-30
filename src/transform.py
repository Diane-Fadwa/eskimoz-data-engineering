
"""Build and validate the GA4 analytical marts tables."""

from pathlib import Path

from google.cloud import bigquery

from src.config import (
    GCP_PROJECT_ID,
    BQ_LOCATION,
    BQ_RAW_DATASET,
    BQ_MARTS_DATASET,
)
from src.business_rules import channel_case_sql


RAW_TABLE = f"{GCP_PROJECT_ID}.{BQ_RAW_DATASET}.ga4_events"
SESSIONS_TABLE = f"{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.fct_sessions"
ORDERS_TABLE = f"{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.fct_orders"
ORDER_ITEMS_TABLE = f"{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.fct_order_items"
DAILY_CHANNEL_TABLE = f"{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.agg_daily_channel"
PRODUCTS_TABLE = f"{GCP_PROJECT_ID}.{BQ_MARTS_DATASET}.agg_products"

SQL_DIR = Path(__file__).resolve().parent / "sql"


def load_sql(filename: str, **params: str) -> str:
    """Load a SQL file and replace its named placeholders."""

    sql_path = SQL_DIR / filename
    query = sql_path.read_text(encoding="utf-8")

    for name, value in params.items():
        query = query.replace("{" + name + "}", value)

    return query


def execute_query(
    client: bigquery.Client,
    query: str,
    table_name: str,
) -> None:
    """Execute a BigQuery query and print table statistics."""

    job = client.query(query, location=BQ_LOCATION)
    job.result()

    table = client.get_table(table_name)

    print(f"Table: {table_name}")
    print(f"Rows: {table.num_rows:,}")
    print(f"Bytes billed: {job.total_bytes_billed or 0:,}")


def build_sessions(client: bigquery.Client) -> None:
    """Build one row per user/session with acquisition and engagement metrics."""

    selected_source = (
        "COALESCE(attribution.first_external.source, "
        "attribution.first_direct.source)"
    )
    selected_medium = (
        "COALESCE(attribution.first_external.medium, "
        "attribution.first_direct.medium)"
    )

    channel_sql = channel_case_sql(selected_source, selected_medium)

    query = load_sql(
        "fct_sessions.sql",
        SESSIONS_TABLE=SESSIONS_TABLE,
        RAW_TABLE=RAW_TABLE,
        CHANNEL_SQL=channel_sql,
    )

    print("\nBuilding fct_sessions...")
    execute_query(client, query, SESSIONS_TABLE)


def build_orders(client: bigquery.Client) -> None:
    """Build one row per deduplicated GA4 order."""

    query = load_sql(
        "fct_orders.sql",
        ORDERS_TABLE=ORDERS_TABLE,
        RAW_TABLE=RAW_TABLE,
    )

    print("\nBuilding fct_orders...")
    execute_query(client, query, ORDERS_TABLE)


def build_order_items(client: bigquery.Client) -> None:
    """Build one row per item in each deduplicated order."""

    query = load_sql(
        "fct_order_items.sql",
        ORDER_ITEMS_TABLE=ORDER_ITEMS_TABLE,
        RAW_TABLE=RAW_TABLE,
    )

    print("\nBuilding fct_order_items...")
    execute_query(client, query, ORDER_ITEMS_TABLE)


def build_daily_channel(client: bigquery.Client) -> None:
    """Build daily acquisition aggregates by channel and device."""

    query = load_sql(
        "agg_daily_channel.sql",
        DAILY_CHANNEL_TABLE=DAILY_CHANNEL_TABLE,
        SESSIONS_TABLE=SESSIONS_TABLE,
    )

    print("\nBuilding agg_daily_channel...")
    execute_query(client, query, DAILY_CHANNEL_TABLE)



def build_products(client: bigquery.Client) -> None:
    """Build product-level aggregates for the Looker Studio dashboard."""

    query = load_sql(
        "agg_products.sql",
        PRODUCTS_TABLE=PRODUCTS_TABLE,
        ORDER_ITEMS_TABLE=ORDER_ITEMS_TABLE,
    )

    print("\\nBuilding agg_products...")
    execute_query(client, query, PRODUCTS_TABLE)


def validate_marts(client: bigquery.Client) -> None:
    """Validate mart keys, relationships, and revenue consistency."""

    print("\nRunning data quality checks...")

    query = f"""
    WITH session_checks AS (
        SELECT
            COUNT(*) AS row_count,
            COUNT(DISTINCT session_key) AS distinct_keys,
            COUNTIF(session_key IS NULL) AS null_keys,
            SUM(orders) AS order_count,
            SUM(revenue_usd) AS revenue,
            COUNTIF(is_engaged) AS engaged_sessions,
            SUM(pageviews) AS pageviews,
            SUM(engagement_seconds) AS engagement_seconds
        FROM `{SESSIONS_TABLE}`
    ),

    order_checks AS (
        SELECT
            COUNT(*) AS row_count,
            COUNT(DISTINCT order_key) AS distinct_keys,
            COUNTIF(order_key IS NULL) AS null_keys,
            COUNTIF(session_key IS NULL) AS missing_session_keys,
            SUM(order_revenue_usd) AS revenue,
            COUNTIF(has_duplicate_purchase_events) AS duplicate_orders,
            COUNTIF(has_revenue_conflict) AS revenue_conflicts
        FROM `{ORDERS_TABLE}`
    ),

    item_checks AS (
        SELECT
            COUNT(*) AS row_count,
            COUNT(DISTINCT CONCAT(
                order_key, '|', CAST(item_position AS STRING)
            )) AS distinct_keys,
            COUNTIF(order_key IS NULL OR item_position IS NULL) AS null_keys,
            SUM(quantity) AS quantity,
            SUM(item_revenue_usd) AS revenue
        FROM `{ORDER_ITEMS_TABLE}`
    ),

    daily_channel_checks AS (
        SELECT
            COUNT(*) AS row_count,
            COUNT(DISTINCT TO_JSON_STRING(
                STRUCT(session_date, channel, device_category)
            )) AS distinct_keys,
            COUNTIF(
                session_date IS NULL
                OR channel IS NULL
                OR device_category IS NULL
            ) AS null_keys,
            SUM(sessions) AS sessions,
            SUM(engaged_sessions) AS engaged_sessions,
            SUM(orders) AS orders,
            SUM(revenue_usd) AS revenue,
            SUM(pageviews) AS pageviews,
            SUM(engagement_seconds) AS engagement_seconds
        FROM `{DAILY_CHANNEL_TABLE}`
    ),

    product_checks AS (
        SELECT
            COUNT(*) AS row_count,
            COUNT(DISTINCT TO_JSON_STRING(
                STRUCT(item_id, item_name, category)
            )) AS distinct_keys,
            COUNTIF(
                item_id IS NULL
                OR TRIM(item_id) = ''
                OR category IS NULL
            ) AS null_keys,
            SUM(total_quantity) AS quantity,
            SUM(total_revenue_usd) AS revenue
        FROM `{PRODUCTS_TABLE}`
    )

    SELECT
        session_checks.*,
        session_checks.engaged_sessions AS session_engaged_sessions,
        session_checks.pageviews AS session_pageviews,
        session_checks.engagement_seconds AS session_engagement_seconds,
        daily_channel_checks.row_count AS daily_row_count,
        daily_channel_checks.distinct_keys AS daily_distinct_keys,
        daily_channel_checks.null_keys AS daily_null_keys,
        daily_channel_checks.sessions AS daily_sessions,
        daily_channel_checks.engaged_sessions AS daily_engaged_sessions,
        daily_channel_checks.orders AS daily_orders,
        daily_channel_checks.revenue AS daily_revenue,
        daily_channel_checks.pageviews AS daily_pageviews,
        daily_channel_checks.engagement_seconds AS daily_engagement_seconds,
        order_checks.row_count AS order_count_rows,
        order_checks.distinct_keys AS order_distinct_keys,
        order_checks.null_keys AS order_null_keys,
        order_checks.missing_session_keys,
        order_checks.revenue AS order_revenue,
        order_checks.duplicate_orders,
        order_checks.revenue_conflicts,
        item_checks.row_count AS item_count_rows,
        item_checks.distinct_keys AS item_distinct_keys,
        item_checks.null_keys AS item_null_keys,
        item_checks.quantity AS item_quantity,
        item_checks.revenue AS item_revenue,
        product_checks.row_count AS product_row_count,
        product_checks.distinct_keys AS product_distinct_keys,
        product_checks.null_keys AS product_null_keys,
        product_checks.quantity AS product_quantity,
        product_checks.revenue AS product_revenue
    FROM session_checks
    CROSS JOIN order_checks
    CROSS JOIN item_checks
    CROSS JOIN daily_channel_checks
    CROSS JOIN product_checks
    """

    row = next(client.query(query, location=BQ_LOCATION).result())

    errors = []

    # Sessions
    if row.row_count == 0:
        errors.append("fct_sessions is empty")

    if row.row_count != row.distinct_keys:
        errors.append("Duplicate session keys detected")

    if row.null_keys > 0:
        errors.append(f"Null session keys: {row.null_keys}")

    # Orders
    if row.order_count_rows == 0:
        errors.append("fct_orders is empty")

    if row.order_count_rows != row.order_distinct_keys:
        errors.append("Duplicate order keys detected")

    if row.order_null_keys > 0:
        errors.append(f"Null order keys: {row.order_null_keys}")

    if row.missing_session_keys > 0:
        errors.append(
            f"Orders without a session key: {row.missing_session_keys}"
        )

    # Order items
    if row.item_count_rows != row.item_distinct_keys:
        errors.append("Duplicate order item keys detected")

    if row.item_null_keys > 0:
        errors.append(f"Null order item keys: {row.item_null_keys}")

    # Product aggregate checks
    if row.product_row_count == 0:
        errors.append("agg_products is empty")

    if row.product_row_count != row.product_distinct_keys:
        errors.append("Duplicate product aggregation keys detected")

    if row.product_null_keys > 0:
        errors.append(
            f"Null product aggregation keys: {row.product_null_keys}"
        )

    if row.product_quantity != row.item_quantity:
        errors.append(
            "Product quantities do not match fct_order_items"
        )

    if abs(
        (row.product_revenue or 0) - (row.item_revenue or 0)
    ) > 0.01:
        errors.append(
            "Product revenue does not match fct_order_items"
        )

    # Daily channel aggregate checks
    if row.daily_row_count == 0:
        errors.append("agg_daily_channel is empty")

    if row.daily_row_count != row.daily_distinct_keys:
        errors.append("Duplicate daily channel aggregation keys detected")

    if row.daily_null_keys > 0:
        errors.append(
            f"Null daily channel aggregation keys: {row.daily_null_keys}"
        )

    if row.daily_sessions != row.row_count:
        errors.append(
            "Daily channel sessions do not match fct_sessions"
        )

    if row.daily_engaged_sessions != row.session_engaged_sessions:
        errors.append(
            "Daily channel engaged sessions do not match fct_sessions"
        )

    if row.daily_orders != row.order_count_rows:
        errors.append(
            "Daily channel orders do not match fct_orders"
        )

    if row.daily_pageviews != row.session_pageviews:
        errors.append(
            "Daily channel pageviews do not match fct_sessions"
        )

    if abs(
    (row.daily_engagement_seconds or 0)
    - (row.session_engagement_seconds or 0)
    ) > 0.001:
     errors.append(
        "Daily channel engagement time does not match fct_sessions"
    )

    if abs((row.daily_revenue or 0) - (row.revenue or 0)) > 0.01:
        errors.append(
            "Daily channel revenue does not match fct_sessions"
        )

    # Reconciliation between sessions and orders
    if row.order_count != row.order_count_rows:
        errors.append(
            "Session order count does not match fct_orders row count"
        )

    session_revenue = row.revenue or 0
    order_revenue = row.order_revenue or 0
    item_revenue = row.item_revenue or 0

    if abs(session_revenue - order_revenue) > 0.01:
        errors.append(
            "Session revenue does not match order revenue "
            f"({session_revenue:.2f} vs {order_revenue:.2f})"
        )

    # Report revenue differences without hiding source discrepancies.
    item_difference = order_revenue - item_revenue

    print("\nValidation summary:")
    print(f"Sessions: {row.row_count:,}")
    print(f"Orders: {row.order_count_rows:,}")
    print(f"Order items: {row.item_count_rows:,}")
    print(f"Aggregated products: {row.product_row_count:,}")
    print(f"Product quantity: {row.product_quantity:,}")
    print(f"Product revenue: ${row.product_revenue:,.2f}")
    print(f"Session revenue: ${session_revenue:,.2f}")
    print(f"Order revenue: ${order_revenue:,.2f}")
    print(f"Item revenue: ${item_revenue:,.2f}")
    print(f"Order/item revenue difference: ${item_difference:,.2f}")

    print(
        "Orders with duplicate purchase events: "
        f"{row.duplicate_orders:,}"
    )
    print(
        "Orders with conflicting purchase revenues: "
        f"{row.revenue_conflicts:,}"
    )

    if abs(item_difference) > 0.01:
        print(
            "WARNING: Order revenue and item revenue differ. "
            "This discrepancy is reported, not automatically corrected."
        )

    if row.duplicate_orders > 0:
        print(
            "WARNING: Some orders have multiple raw purchase events. "
            "They are deduplicated in fct_orders."
        )

    if row.revenue_conflicts > 0:
        print(
            "WARNING: Some duplicate purchase events contain "
            "conflicting revenue values."
        )

    if errors:
        raise RuntimeError(
            "Data quality validation failed:\n- "
            + "\n- ".join(errors)
        )

    print("\nAll blocking data quality checks passed.")


def run_transformations(client: bigquery.Client) -> None:
    """Execute transformations and validate their output."""

    print("\nStarting analytical transformations...")

    build_sessions(client)
    build_orders(client)
    build_order_items(client)
    build_daily_channel(client)
    build_products(client)

    validate_marts(client)

    print("\nAll analytical transformations completed successfully.")


if __name__ == "__main__":
    client = bigquery.Client(project=GCP_PROJECT_ID)
    run_transformations(client)
