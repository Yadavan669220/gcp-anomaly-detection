#!/usr/bin/env python3
"""
Load log data from Cloud Storage (or local JSONL) into BigQuery.
Uses Application Default Credentials or GOOGLE_APPLICATION_CREDENTIALS.
No credentials in code — use env or config.
"""

import os
import argparse
from pathlib import Path

from google.cloud import bigquery
from google.cloud import storage


def get_config():
    """Read from environment (set via config.env or Secret Manager)."""
    project = os.environ.get("GCP_PROJECT_ID")
    dataset_id = os.environ.get("BIGQUERY_DATASET", "anomaly_detection")
    table_id = os.environ.get("BIGQUERY_RAW_TABLE", "raw_logs")
    bucket = os.environ.get("BUCKET_NAME")
    return project, dataset_id, table_id, bucket


def ensure_dataset_table(client: bigquery.Client, project: str, dataset_id: str, table_id: str, schema_path: str):
    """Create dataset and table if they do not exist."""
    dataset_ref = f"{project}.{dataset_id}"
    try:
        client.get_dataset(dataset_ref)
    except Exception:
        client.create_dataset(bigquery.Dataset(dataset_ref))
    table_ref = f"{dataset_ref}.{table_id}"
    try:
        client.get_table(table_ref)
        return
    except Exception:
        pass
    schema_file = Path(schema_path)
    if schema_file.exists():
        with open(schema_file) as f:
            import json
            schema_fields = [bigquery.SchemaField(**f) for f in json.load(f)]
        table = bigquery.Table(table_ref, schema=schema_fields)
        client.create_table(table, exists_ok=True)
    else:
        # Auto-detect from load job
        table = bigquery.Table(table_ref)
        client.create_table(table, exists_ok=True)


def load_from_gcs(client: bigquery.Client, project: str, dataset_id: str, table_id: str, uri: str):
    """Load JSONL from GCS into BigQuery."""
    table_ref = f"{project}.{dataset_id}.{table_id}"
    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        autodetect=True,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
    )
    job = client.load_table_from_uri(uri, table_ref, job_config=job_config)
    job.result()
    print(f"Loaded {job.output_rows} rows into {table_ref}")


def load_from_local(client: bigquery.Client, project: str, dataset_id: str, table_id: str, path: str):
    """Load JSONL from local file into BigQuery."""
    table_ref = f"{project}.{dataset_id}.{table_id}"
    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        autodetect=True,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
    )
    with open(path, "rb") as f:
        job = client.load_table_from_file(f, table_ref, job_config=job_config)
    job.result()
    print(f"Loaded {job.output_rows} rows into {table_ref}")


def upload_to_gcs(local_path: str, bucket: str, blob_prefix: str = "logs") -> str:
    """Upload local JSONL to GCS; return gs:// URI."""
    client = storage.Client()
    bucket_obj = client.bucket(bucket)
    blob_name = f"{blob_prefix}/{Path(local_path).name}"
    blob = bucket_obj.blob(blob_name)
    blob.upload_from_filename(local_path)
    uri = f"gs://{bucket}/{blob_name}"
    print(f"Uploaded to {uri}")
    return uri


def main():
    parser = argparse.ArgumentParser(description="Load logs into BigQuery from GCS or local file")
    parser.add_argument("--local", type=str, help="Local JSONL file to load (optional)")
    parser.add_argument("--upload-first", action="store_true", help="Upload --local to GCS then load from GCS")
    parser.add_argument("--gcs-uri", type=str, help="gs://bucket/path/to/file.jsonl (optional)")
    parser.add_argument("--schema", type=str, default="bigquery/schema/raw_logs.json", help="Path to schema JSON")
    args = parser.parse_args()

    project, dataset_id, table_id, bucket = get_config()
    if not project:
        raise SystemExit("Set GCP_PROJECT_ID in environment (e.g. config/config.env)")

    client = bigquery.Client(project=project)
    schema_path = Path(__file__).resolve().parent.parent / "bigquery" / "schema" / "raw_logs.json"
    if args.schema:
        schema_path = Path(args.schema)
    ensure_dataset_table(client, project, dataset_id, table_id, str(schema_path))

    if args.upload_first and args.local:
        if not bucket:
            raise SystemExit("Set BUCKET_NAME for upload")
        uri = upload_to_gcs(args.local, bucket)
        load_from_gcs(client, project, dataset_id, table_id, uri)
    elif args.gcs_uri:
        load_from_gcs(client, project, dataset_id, table_id, args.gcs_uri)
    elif args.local:
        load_from_local(client, project, dataset_id, table_id, args.local)
    else:
        raise SystemExit("Provide --local path and/or --gcs-uri or --upload-first with --local")


if __name__ == "__main__":
    main()
