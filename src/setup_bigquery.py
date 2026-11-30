from google.cloud import bigquery

from src.config import (
    GCP_PROJECT_ID,
    BQ_LOCATION,
    BQ_RAW_DATASET,
    BQ_MARTS_DATASET,
    validate_config,
)


def create_datasets():
    validate_config()

    client = bigquery.Client(project=GCP_PROJECT_ID)

    datasets = {
        BQ_RAW_DATASET: "Raw GA4 ecommerce event data",
        BQ_MARTS_DATASET: "Analytical GA4 data marts",
    }

    for dataset_name, description in datasets.items():
        dataset_id = f"{GCP_PROJECT_ID}.{dataset_name}"

        dataset = bigquery.Dataset(dataset_id)
        dataset.location = BQ_LOCATION
        dataset.description = description

        client.create_dataset(dataset, exists_ok=True)

        print(f"Dataset prêt : {dataset_id}")

    print(f"Région : {BQ_LOCATION}")


if __name__ == "__main__":
    create_datasets()
