
import os
from pathlib import Path

from dotenv import load_dotenv

# Racine du projet
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Chargement du fichier .env
load_dotenv(PROJECT_ROOT / ".env")

# Google Cloud
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")
BQ_LOCATION = os.getenv("BQ_LOCATION", "US")

# BigQuery datasets
BQ_RAW_DATASET = os.getenv("BQ_RAW_DATASET", "raw")
BQ_MARTS_DATASET = os.getenv("BQ_MARTS_DATASET", "marts")

# Source GA4
BQ_SOURCE_PROJECT = os.getenv(
    "BQ_SOURCE_PROJECT",
    "bigquery-public-data"
)
BQ_SOURCE_DATASET = os.getenv(
    "BQ_SOURCE_DATASET",
    "ga4_obfuscated_sample_ecommerce"
)
BQ_SOURCE_TABLE_PREFIX = os.getenv(
    "BQ_SOURCE_TABLE_PREFIX",
    "events_"
)

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def validate_config():
    """Vérifie que les variables indispensables sont définies."""
    required_variables = {
        "GCP_PROJECT_ID": GCP_PROJECT_ID,
        "BQ_LOCATION": BQ_LOCATION,
        "BQ_MARTS_DATASET": BQ_MARTS_DATASET,
        "BQ_RAW_DATASET": BQ_RAW_DATASET,
        "BQ_SOURCE_PROJECT": BQ_SOURCE_PROJECT,
        "BQ_SOURCE_DATASET": BQ_SOURCE_DATASET,
    }

    missing = [
        name
        for name, value in required_variables.items()
        if not value
    ]

    if missing:
        raise ValueError(
            f"Variables manquantes dans .env : {', '.join(missing)}"
        )
