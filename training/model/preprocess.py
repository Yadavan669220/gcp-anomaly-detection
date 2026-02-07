"""
Feature preprocessing for anomaly detection model.
Aligns with BigQuery feature_engineering.sql output columns.
"""

import numpy as np
import pandas as pd

# Columns used as model features (numeric only)
FEATURE_COLUMNS = [
    "request_count",
    "error_rate",
    "avg_latency_ms",
    "p99_latency_ms",
    "request_count_ratio",
    "error_rate_delta",
    "latency_delta_ms",
]


def prepare_features(df: pd.DataFrame, fit: bool = False, scaler=None):
    """
    Select and scale features. Returns (X, scaler).
    If fit=True, fit scaler; otherwise use provided scaler (e.g. for prediction).
    """
    from sklearn.preprocessing import StandardScaler

    available = [c for c in FEATURE_COLUMNS if c in df.columns]
    if len(available) < len(FEATURE_COLUMNS):
        missing = set(FEATURE_COLUMNS) - set(available)
        raise ValueError(f"Missing feature columns: {missing}")
    X = df[FEATURE_COLUMNS].fillna(0).astype(np.float64)
    if fit:
        scaler = StandardScaler()
        X = scaler.fit_transform(X)
        return X, scaler
    if scaler is None:
        raise ValueError("scaler required when fit=False")
    X = scaler.transform(X)
    return X, scaler
