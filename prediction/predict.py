#!/usr/bin/env python3
"""
Run anomaly detection (batch or single record) using trained model artifacts.
Load from local dir or GCS. Optionally write predictions back to BigQuery.
Uses env: GCP_PROJECT_ID, BUCKET_NAME, BIGQUERY_DATASET, BIGQUERY_PREDICTIONS_TABLE.
No credentials in code.
"""

import os
import argparse
import joblib
import sys
from pathlib import Path

# Project root on path so "training.model" resolves
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import pandas as pd
from google.cloud import storage
from google.cloud import bigquery


def get_config():
    project = os.environ.get("GCP_PROJECT_ID")
    bucket = os.environ.get("BUCKET_NAME")
    dataset = os.environ.get("BIGQUERY_DATASET", "anomaly_detection")
    table = os.environ.get("BIGQUERY_PREDICTIONS_TABLE", "predictions")
    return project, bucket, dataset, table


def load_artifacts_from_gcs(bucket: str, prefix: str, local_dir: str):
    """Download model artifacts from GCS to local_dir and load."""
    Path(local_dir).mkdir(parents=True, exist_ok=True)
    client = storage.Client()
    bucket_obj = client.bucket(bucket)
    for name in ["model.joblib", "scaler.joblib", "feature_columns.joblib"]:
        blob = bucket_obj.blob(f"{prefix}/{name}")
        path = Path(local_dir) / name
        if not path.exists() or True:  # re-download to be safe
            blob.download_to_filename(str(path))
    model = joblib.load(Path(local_dir) / "model.joblib")
    scaler = joblib.load(Path(local_dir) / "scaler.joblib")
    return model, scaler


def load_artifacts_local(local_dir: str):
    """Load model and scaler from local dir."""
    model = joblib.load(Path(local_dir) / "model.joblib")
    scaler = joblib.load(Path(local_dir) / "scaler.joblib")
    return model, scaler


def predict(model, scaler, df, feature_columns):
    """Return anomaly scores (-1 = anomaly, 1 = normal) and score as confidence."""
    from training.model.preprocess import prepare_features  # noqa: E402
    X, _ = prepare_features(df, fit=False, scaler=scaler)
    pred = model.predict(X)  # -1 or 1
    score = model.decision_function(X)  # lower = more anomalous
    return pred, score


def score_to_severity(score, threshold_low=-0.1, threshold_high=0.1):
    """Map decision score to severity string."""
    if score < threshold_low:
        return "high"
    if score < threshold_high:
        return "medium"
    return "low"


def write_to_bigquery(project: str, dataset: str, table: str, df: pd.DataFrame, predictions, scores):
    """Append predictions to BigQuery predictions table."""
    client = bigquery.Client(project=project)
    table_ref = f"{project}.{dataset}.{table}"
    minutes = df["minute"] if "minute" in df.columns else df.index.astype(str)
    rows = []
    for i, (pred, score) in enumerate(zip(predictions, scores)):
        minute_val = minutes.iloc[i] if hasattr(minutes, "iloc") else minutes[i]
        rows.append({
            "minute": pd.Timestamp(minute_val).isoformat() if minute_val else None,
            "anomaly_score": float(score),
            "is_anomaly": bool(pred == -1),
            "severity": score_to_severity(score),
        })
    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        schema=[
            bigquery.SchemaField("minute", "TIMESTAMP"),
            bigquery.SchemaField("anomaly_score", "FLOAT64"),
            bigquery.SchemaField("is_anomaly", "BOOL"),
            bigquery.SchemaField("severity", "STRING"),
        ],
    )
    job = client.load_table_from_json(rows, table_ref, job_config=job_config)
    job.result()
    print(f"Wrote {len(rows)} predictions to {table_ref}")


def main():
    parser = argparse.ArgumentParser(description="Run anomaly prediction")
    parser.add_argument("--csv", type=str, help="Local CSV of features (with minute column)")
    parser.add_argument("--artifacts-dir", type=str, default="model_artifacts", help="Local model dir")
    parser.add_argument("--gcs-prefix", type=str, default="anomaly_model", help="GCS prefix if loading from GCS")
    parser.add_argument("--from-gcs", action="store_true", help="Load model from GCS (BUCKET_NAME)")
    parser.add_argument("--write-bq", action="store_true", help="Write predictions to BigQuery")
    args = parser.parse_args()

    project, bucket, dataset, table = get_config()

    if args.from_gcs and bucket:
        model, scaler = load_artifacts_from_gcs(bucket, args.gcs_prefix, args.artifacts_dir)
    else:
        model, scaler = load_artifacts_local(args.artifacts_dir)

    feature_columns = joblib.load(Path(args.artifacts_dir) / "feature_columns.joblib")
    df = pd.read_csv(args.csv)
    pred, scores = predict(model, scaler, df, feature_columns)
    df["anomaly_score"] = scores
    df["is_anomaly"] = pred == -1
    print(df[["minute", "anomaly_score", "is_anomaly"]].head(20))
    if args.write_bq and project:
        write_to_bigquery(project, dataset, table, df, pred, scores)


if __name__ == "__main__":
    main()
