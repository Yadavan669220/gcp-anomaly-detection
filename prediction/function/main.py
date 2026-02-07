"""
Optional Cloud Function: trigger anomaly prediction (e.g. on new data in GCS or HTTP).
Uses env at deploy time: BUCKET_NAME, GCS_PREFIX, BIGQUERY_DATASET, BIGQUERY_PREDICTIONS_TABLE.
No credentials in code — use the function's service account.
"""

import os
import json
import tempfile

import joblib
import pandas as pd
from google.cloud import storage
from google.cloud import bigquery


def load_artifacts(bucket_name: str, prefix: str):
    """Download model artifacts from GCS to /tmp and load."""
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    tmp = tempfile.mkdtemp()
    for name in ["model.joblib", "scaler.joblib", "feature_columns.joblib"]:
        blob = bucket.blob(f"{prefix}/{name}")
        blob.download_to_filename(f"{tmp}/{name}")
    model = joblib.load(f"{tmp}/model.joblib")
    scaler = joblib.load(f"{tmp}/scaler.joblib")
    feature_columns = joblib.load(f"{tmp}/feature_columns.joblib")
    return model, scaler, feature_columns


def predict(model, scaler, df: pd.DataFrame, feature_columns: list):
    """Return anomaly labels and scores."""
    available = [c for c in feature_columns if c in df.columns]
    if len(available) < len(feature_columns):
        raise ValueError(f"Missing columns: {set(feature_columns) - set(available)}")
    X = df[feature_columns].fillna(0).astype("float64")
    X = scaler.transform(X)
    pred = model.predict(X)
    score = model.decision_function(X)
    return pred, score


def write_bq(project: str, dataset: str, table: str, rows: list):
    """Append prediction rows to BigQuery."""
    client = bigquery.Client(project=project)
    table_ref = f"{project}.{dataset}.{table}"
    job = client.load_table_from_json(rows, table_ref, job_config=bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
    ))
    job.result()


def anomaly_trigger(request):
    """
    HTTP-triggered function. POST body: JSON array of feature rows (with 'minute').
    Or trigger from Cloud Scheduler / Pub/Sub with a message pointing to a BigQuery query or GCS file.
    """
    project = os.environ.get("GCP_PROJECT_ID")
    bucket_name = os.environ.get("BUCKET_NAME")
    prefix = os.environ.get("GCS_PREFIX", "anomaly_model")
    dataset = os.environ.get("BIGQUERY_DATASET", "anomaly_detection")
    table = os.environ.get("BIGQUERY_PREDICTIONS_TABLE", "predictions")

    if not bucket_name or not project:
        return ("Missing BUCKET_NAME or GCP_PROJECT_ID", 500)

    model, scaler, feature_columns = load_artifacts(bucket_name, prefix)
    request_json = request.get_json(silent=True) or {}
    rows_in = request_json.get("rows", [])
    if not rows_in:
        return (json.dumps({"error": "Provide JSON body with 'rows' array of feature objects"}), 400)

    df = pd.DataFrame(rows_in)
    pred, scores = predict(model, scaler, df, feature_columns)
    out_rows = []
    for i, (p, s) in enumerate(zip(pred, scores)):
        minute = df["minute"].iloc[i] if "minute" in df.columns else None
        out_rows.append({
            "minute": minute,
            "anomaly_score": float(s),
            "is_anomaly": bool(p == -1),
            "severity": "high" if s < -0.1 else ("medium" if s < 0.1 else "low"),
        })
    write_bq(project, dataset, table, out_rows)
    return (json.dumps({"predictions": len(out_rows), "anomalies": sum(1 for r in out_rows if r["is_anomaly"])}), 200)
