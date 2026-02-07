#!/usr/bin/env python3
"""
Train unsupervised anomaly detection model (Isolation Forest) and optionally
register with Vertex AI. Reads features from BigQuery or local CSV.
Uses env: GCP_PROJECT_ID, GCP_REGION, BUCKET_NAME, BIGQUERY_DATASET, BIGQUERY_FEATURES_TABLE.
No credentials in code — use ADC or GOOGLE_APPLICATION_CREDENTIALS.
"""

import os
import argparse
import joblib
from pathlib import Path
import sys

# Allow running as: python training/train_anomaly_model.py from project root
_script_dir = Path(__file__).resolve().parent
if str(_script_dir) not in sys.path:
    sys.path.insert(0, str(_script_dir))

import pandas as pd
from sklearn.ensemble import IsolationForest
from google.cloud import bigquery
from google.cloud import storage
from google.cloud import aiplatform

from model.preprocess import FEATURE_COLUMNS, prepare_features


def get_config():
    project = os.environ.get("GCP_PROJECT_ID")
    region = os.environ.get("GCP_REGION", "us-central1")
    bucket = os.environ.get("BUCKET_NAME")
    dataset = os.environ.get("BIGQUERY_DATASET", "anomaly_detection")
    features_table = os.environ.get("BIGQUERY_FEATURES_TABLE", "log_features")
    model_name = os.environ.get("VERTEX_MODEL_DISPLAY_NAME", "log_anomaly_detector")
    return project, region, bucket, dataset, features_table, model_name


def load_from_bigquery(project: str, dataset: str, table: str) -> pd.DataFrame:
    """Load feature view/table from BigQuery."""
    client = bigquery.Client(project=project)
    sql = f"""
    SELECT * FROM `{project}.{dataset}.{table}`
    WHERE minute IS NOT NULL
    ORDER BY minute
    """
    return client.query(sql).to_dataframe()


def train_local(X, contamination: float = 0.05, random_state: int = 42):
    """Train Isolation Forest. contamination = expected anomaly fraction."""
    model = IsolationForest(contamination=contamination, random_state=random_state)
    model.fit(X)
    return model


def save_artifacts(model, scaler, local_dir: str):
    """Save model and scaler to local dir."""
    Path(local_dir).mkdir(parents=True, exist_ok=True)
    joblib.dump(model, Path(local_dir) / "model.joblib")
    joblib.dump(scaler, Path(local_dir) / "scaler.joblib")
    joblib.dump(FEATURE_COLUMNS, Path(local_dir) / "feature_columns.joblib")


def upload_to_gcs(local_dir: str, bucket: str, prefix: str) -> str:
    """Upload model artifacts to GCS; return gs:// path."""
    client = storage.Client()
    bucket_obj = client.bucket(bucket)
    for name in ["model.joblib", "scaler.joblib", "feature_columns.joblib"]:
        path = Path(local_dir) / name
        if path.exists():
            blob = bucket_obj.blob(f"{prefix}/{name}")
            blob.upload_from_filename(str(path))
    return f"gs://{bucket}/{prefix}"


def register_vertex_model(project: str, region: str, gcs_artifact_uri: str, display_name: str):
    """Register the trained artifact (custom container predict) or upload as custom model."""
    aiplatform.init(project=project, location=region)
    # For a simple joblib model we upload as artifact; prediction can use custom container or Vertex custom prediction.
    # Here we upload to Model Registry as a generic artifact; for full endpoint you'd use a custom prediction image.
    from google.cloud.aiplatform import Model
    model = Model.upload(
        display_name=display_name,
        artifact_uri=gcs_artifact_uri,
    )
    print(f"Uploaded model: {model.resource_name}")
    return model


def main():
    parser = argparse.ArgumentParser(description="Train anomaly detection model")
    parser.add_argument("--csv", type=str, help="Local CSV of features (columns match log_features)")
    parser.add_argument("--contamination", type=float, default=0.05, help="Isolation Forest contamination")
    parser.add_argument("--output-dir", type=str, default="model_artifacts", help="Local output dir")
    parser.add_argument("--upload-gcs", action="store_true", help="Upload artifacts to GCS (BUCKET_NAME)")
    parser.add_argument("--register-vertex", action="store_true", help="Register model in Vertex AI")
    parser.add_argument("--gcs-prefix", type=str, default="anomaly_model", help="GCS path prefix for artifacts")
    args = parser.parse_args()

    project, region, bucket, dataset, features_table, model_name = get_config()
    if not project:
        raise SystemExit("Set GCP_PROJECT_ID")

    if args.csv:
        df = pd.read_csv(args.csv)
    else:
        if not project or not dataset:
            raise SystemExit("Use --csv or set BIGQUERY_DATASET and run feature_engineering.sql first")
        df = load_from_bigquery(project, dataset, features_table)

    X, scaler = prepare_features(df, fit=True)
    model = train_local(X, contamination=args.contamination)
    save_artifacts(model, scaler, args.output_dir)
    print(f"Saved artifacts to {args.output_dir}")

    if args.upload_gcs:
        if not bucket:
            raise SystemExit("Set BUCKET_NAME for --upload-gcs")
        uri = upload_to_gcs(args.output_dir, bucket, args.gcs_prefix)
        print(f"Uploaded to {uri}")
        if args.register_vertex:
            register_vertex_model(project, region, uri, model_name)


if __name__ == "__main__":
    main()
