# Real-Time Anomaly Detection Pipeline using BigQuery & Vertex AI

**GCP Project: Cloud-Native Anomaly Detection for Log & Telemetry Data**

## 🎯 Problem Statement

Enterprises generate massive volumes of logs and telemetry. Manual analysis is slow and error-prone. This project builds a cloud-native ML solution on GCP to detect anomalies in log/metric data and help engineers respond faster.

## 🏗️ Architecture

```
Log Data → Cloud Storage → BigQuery → Vertex AI → Alert Dashboard
```

| Stage            | GCP Service   | Purpose                          |
|------------------|---------------|----------------------------------|
| Ingestion        | Cloud Storage | Raw log storage                  |
| Warehouse        | BigQuery      | Data warehouse & feature extraction |
| ML               | Vertex AI     | Training + prediction            |
| Triggers (opt.)  | Cloud Functions | Trigger predictions            |
| Visualization    | Looker Studio | Dashboards & alerts              |

## 📁 Project Structure

```
gcp-anomaly-detection/
├── README.md
├── requirements.txt
├── config/
│   └── config.example.env
├── data/
│   └── .gitkeep
├── ingestion/
│   ├── generate_logs.py          # Simulate app/network logs
│   └── load_to_bigquery.py       # GCS → BigQuery load
├── bigquery/
│   ├── schema/
│   │   └── raw_logs.json         # BigQuery table schema
│   └── sql/
│       ├── feature_engineering.sql
│       └── predictions_view.sql
├── training/
│   ├── train_anomaly_model.py    # Vertex AI training job
│   └── model/
│       └── preprocess.py         # Feature prep for ML
├── prediction/
│   ├── predict.py                # Batch/online inference
│   └── function/                 # Cloud Function (optional)
│       └── main.py
└── docs/
    └── looker_studio.md          # Dashboard setup
```

## ⚙️ Setup

### 1. Prerequisites

- Google Cloud SDK (`gcloud`) installed and authenticated
- Python 3.10+
- A GCP project with APIs enabled:
  - Cloud Storage
  - BigQuery
  - Vertex AI
  - (Optional) Cloud Functions

### 2. Environment

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp config/config.example.env config/config.env
# Edit config/config.env with your GCP_PROJECT_ID, BUCKET, DATASET, etc.
```

**Never commit `config.env`** — use environment variables or Secret Manager for credentials.

### 3. Run Pipeline

| Step | Command / Action |
|------|-------------------|
| 1. Generate logs | `python ingestion/generate_logs.py` |
| 2. Upload to GCS | `gsutil cp data/logs_*.json gs://YOUR_BUCKET/logs/` |
| 3. Create dataset & table | Use `bigquery/schema/raw_logs.json` in BigQuery |
| 4. Load into BigQuery | `python ingestion/load_to_bigquery.py` |
| 5. Run feature SQL | In BigQuery, run `bigquery/sql/feature_engineering.sql` and `predictions_view.sql` after replacing `{project_id}` and `{dataset_id}` with your project and dataset (e.g. `my-project`, `anomaly_detection`) |
| 6. Train model | `python training/train_anomaly_model.py` (or with `--csv features.csv` if you exported features to CSV). Use `--upload-gcs --register-vertex` to push to GCS and Vertex |
| 7. Deploy endpoint | Via Vertex AI Console or `prediction/predict.py` |
| 8. Dashboard | Connect Looker Studio to BigQuery views (see `docs/looker_studio.md`) |

## 📊 Outcome

- **Detected** abnormal traffic and error spikes automatically  
- **Reduced** manual log analysis effort  
- **Enabled** faster incident detection using ML  
- **Demonstrated** end-to-end Cloud + AI solution on GCP  

## 📜 License

MIT
# gcp-anomaly-detection
# gcp-anomaly-detection
# gcp-anomaly-detection
# gcp-anomaly-detection
# gcp-anomaly-detection
