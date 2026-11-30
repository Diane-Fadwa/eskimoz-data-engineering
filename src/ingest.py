
import argparse
import csv
import logging
from datetime import date, timedelta
from pathlib import Path

from google.api_core.exceptions import NotFound
from google.cloud import bigquery

from src.config import (
    GCP_PROJECT_ID,
    BQ_LOCATION,
    BQ_RAW_DATASET,
    BQ_SOURCE_PROJECT,
    BQ_SOURCE_DATASET,
    validate_config,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = PROJECT_ROOT / "logs"
CSV_LOG = LOG_DIR / "ingestion_log.csv"

TARGET_TABLE = f"{GCP_PROJECT_ID}.{BQ_RAW_DATASET}.ga4_events"
STAGING_PREFIX = f"{GCP_PROJECT_ID}.{BQ_RAW_DATASET}.ga4_events_stage_"


def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        force=True,
    )


def generate_dates(start_date, end_date):
    if start_date > end_date:
        raise ValueError("La date de début doit précéder la date de fin.")

    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def initialize_csv_log():
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    if not CSV_LOG.exists():
        with CSV_LOG.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow([
                "event_date",
                "status",
                "rows_loaded",
                "bytes_billed",
            ])


def log_result(event_date, status, rows_loaded, bytes_billed):
    with CSV_LOG.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            event_date.isoformat(),
            status,
            rows_loaded,
            bytes_billed,
        ])


def get_source_table_id(event_date):
    suffix = event_date.strftime("%Y%m%d")
    return (
        f"{BQ_SOURCE_PROJECT}."
        f"{BQ_SOURCE_DATASET}."
        f"events_{suffix}"
    )


def get_staging_table_id(event_date):
    suffix = event_date.strftime("%Y%m%d")
    return f"{STAGING_PREFIX}{suffix}"


def table_exists(client, table_id):
    try:
        client.get_table(table_id)
        return True
    except NotFound:
        return False


def stage_day(client, event_date):
    source_table = get_source_table_id(event_date)
    staging_table = get_staging_table_id(event_date)

    query = f"""
        CREATE OR REPLACE TABLE `{staging_table}` AS
        SELECT *
        FROM `{source_table}`
    """

    job = client.query(query, location=BQ_LOCATION)
    job.result()

    rows_loaded = client.get_table(staging_table).num_rows
    bytes_billed = job.total_bytes_billed or 0

    return rows_loaded, bytes_billed



def consolidate(client, start_date, end_date):
    # Recréer la table avec un partitionnement compatible avec BigQuery Sandbox.
    client.delete_table(TARGET_TABLE, not_found_ok=True)

    query = f"""
        CREATE TABLE `{TARGET_TABLE}`
        PARTITION BY ingestion_date
        CLUSTER BY event_name, user_pseudo_id
        AS
        SELECT
            *,
            CURRENT_DATE() AS ingestion_date
        FROM `{STAGING_PREFIX}*`
    """

    job = client.query(query, location=BQ_LOCATION)
    job.result()

    target = client.get_table(TARGET_TABLE)

    logging.info("Table finale créée : %s", TARGET_TABLE)
    logging.info("Total final : %s lignes", target.num_rows)
    logging.info("Partitionnement : ingestion_date")
    logging.info("Clustering : event_name, user_pseudo_id")
    logging.info(
        "Bytes facturés pour consolidation : %s",
        job.total_bytes_billed or 0,
    )


def ingest(start_date, end_date, refresh_existing=False):
    validate_config()
    setup_logging()
    initialize_csv_log()

    dates = list(generate_dates(start_date, end_date))
    client = bigquery.Client(project=GCP_PROJECT_ID)

    total_rows = 0
    successful_days = 0
    skipped_days = 0

    for event_date in dates:
        staging_table = get_staging_table_id(event_date)

        logging.info("Traitement du %s", event_date)

        try:
            exists = table_exists(client, staging_table)

            if exists and not refresh_existing:
                logging.info("Staging existant, journée ignorée : %s",
                             event_date)
                log_result(event_date, "SKIPPED", 0, 0)
                skipped_days += 1
                continue

            rows, bytes_billed = stage_day(client, event_date)

            status = "REFRESHED" if exists else "LOADED"
            total_rows += rows
            successful_days += 1

            logging.info(
                "%s : %s lignes, %s octets facturés",
                event_date,
                rows,
                bytes_billed,
            )

            log_result(event_date, status, rows, bytes_billed)

        except Exception:
            logging.exception("Échec de l'ingestion du %s", event_date)
            log_result(event_date, "FAILED", 0, 0)
            raise

    if successful_days > 0 or not table_exists(client, TARGET_TABLE):
        consolidate(client, start_date, end_date)

    logging.info("Ingestion terminée.")
    logging.info("Journées chargées : %s", successful_days)
    logging.info("Journées ignorées : %s", skipped_days)
    logging.info("Total des lignes chargées : %s", total_rows)


def main():
    parser = argparse.ArgumentParser(
        description="Ingestion quotidienne des événements GA4."
    )

    parser.add_argument(
        "--start-date",
        required=True,
        help="Date de début au format YYYY-MM-DD",
    )
    parser.add_argument(
        "--end-date",
        required=True,
        help="Date de fin au format YYYY-MM-DD",
    )
    parser.add_argument(
        "--refresh-existing",
        action="store_true",
        help="Recharge les journées déjà présentes.",
    )

    args = parser.parse_args()

    start_date = date.fromisoformat(args.start_date)
    end_date = date.fromisoformat(args.end_date)

    ingest(
        start_date,
        end_date,
        refresh_existing=args.refresh_existing,
    )


if __name__ == "__main__":
    main()
