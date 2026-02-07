-- View joining predictions (from Vertex AI / batch job) with features for Looker Studio.
-- After you load predictions into `predictions` table, this view gives dashboard-ready data.
-- Replace {project_id}.{dataset_id} with your project and dataset.

CREATE OR REPLACE VIEW `{project_id}.{dataset_id}.anomaly_dashboard` AS
SELECT
  f.minute,
  f.request_count,
  f.error_rate,
  f.avg_latency_ms,
  f.p99_latency_ms,
  f.request_count_ratio,
  f.error_rate_delta,
  f.latency_delta_ms,
  p.anomaly_score,
  p.is_anomaly,
  p.severity
FROM `{project_id}.{dataset_id}.log_features` f
LEFT JOIN `{project_id}.{dataset_id}.predictions` p
  ON f.minute = p.minute
ORDER BY f.minute DESC;
