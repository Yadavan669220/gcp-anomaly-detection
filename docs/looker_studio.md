# Looker Studio Dashboard Setup

Connect Looker Studio to your BigQuery dataset to visualize **normal vs anomalous behavior**, **time-based anomaly trends**, and **alert severity**.

## 1. Data source

1. In [Looker Studio](https://lookerstudio.google.com), create a new report.
2. **Add data** → **BigQuery** → choose your project and dataset.
3. Use the **view** `anomaly_dashboard` (created by `bigquery/sql/predictions_view.sql`).
   - If you haven’t created it, run the SQL in BigQuery first, replacing `{project_id}` and `{dataset_id}` with your project and dataset (e.g. `my-project` and `anomaly_detection`).

## 2. Suggested charts

| Chart | Purpose |
|-------|--------|
| **Time series (line)** | X: `minute`, Y: `request_count`, `error_rate`, `avg_latency_ms`; break down by `is_anomaly` or use a filter. |
| **Time series – anomaly score** | X: `minute`, Y: `anomaly_score`; add a threshold line (e.g. 0) to highlight anomalies. |
| **Scorecard** | Count of rows where `is_anomaly = true` (total anomalies in selected period). |
| **Table** | `minute`, `request_count`, `error_rate`, `anomaly_score`, `is_anomaly`, `severity` for drill-down. |
| **Pie/bar** | `severity` (high / medium / low) for alert distribution. |

## 3. Filters and alerts

- **Date range**: Use the built-in date range control on `minute`.
- **Severity**: Filter by `severity` to focus on high-severity anomalies.
- **Alerts**: In Looker Studio, use **Schedule email** or **Alert** (if available) to send when anomaly count exceeds a threshold.

## 4. SQL to create the dashboard view

Run in BigQuery (replace placeholders):

```sql
-- See bigquery/sql/feature_engineering.sql and bigquery/sql/predictions_view.sql
-- Replace {project_id} and {dataset_id}, then run in BigQuery Console.
```

Example for `anomaly_dashboard`:

- `feature_engineering.sql`: creates `log_features` view.
- `predictions_view.sql`: creates `anomaly_dashboard` view joining `log_features` and `predictions`.

After the views exist, select `anomaly_dashboard` as the Looker Studio data source.
