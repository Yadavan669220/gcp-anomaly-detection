-- Feature engineering for anomaly detection (run in BigQuery).
-- Replace @project_id, @dataset_id with your project and dataset (e.g. anomaly_detection).
-- Creates: request count per minute, error rate, latency stats, traffic patterns.

-- Option A: Create a table (materialized features)
-- CREATE OR REPLACE TABLE `@project_id.@dataset_id.log_features` AS

-- Option B: Create a view (always fresh from raw_logs)
CREATE OR REPLACE VIEW `{project_id}.{dataset_id}.log_features` AS
WITH
  time_bucketed AS (
    SELECT
      TIMESTAMP_TRUNC(timestamp, MINUTE) AS minute,
      endpoint,
      status_code,
      latency_ms,
      bytes_sent,
      client_ip
    FROM `{project_id}.{dataset_id}.raw_logs`
    WHERE timestamp IS NOT NULL
  ),
  per_minute AS (
    SELECT
      minute,
      COUNT(*) AS request_count,
      COUNTIF(status_code >= 400) AS error_count,
      SAFE_DIVIDE(COUNTIF(status_code >= 400), COUNT(*)) AS error_rate,
      AVG(latency_ms) AS avg_latency_ms,
      APPROX_QUANTILES(latency_ms, 100)[OFFSET(99)] AS p99_latency_ms,
      SUM(bytes_sent) AS total_bytes_sent,
      COUNT(DISTINCT client_ip) AS unique_clients
    FROM time_bucketed
    GROUP BY minute
  ),
  rolling AS (
    SELECT
      minute,
      request_count,
      error_rate,
      avg_latency_ms,
      p99_latency_ms,
      total_bytes_sent,
      unique_clients,
      AVG(request_count) OVER (
        ORDER BY UNIX_SECONDS(minute)
        RANGE BETWEEN 3600 PRECEDING AND CURRENT ROW
      ) AS request_count_1h_avg,
      AVG(error_rate) OVER (
        ORDER BY UNIX_SECONDS(minute)
        RANGE BETWEEN 3600 PRECEDING AND CURRENT ROW
      ) AS error_rate_1h_avg,
      AVG(avg_latency_ms) OVER (
        ORDER BY UNIX_SECONDS(minute)
        RANGE BETWEEN 3600 PRECEDING AND CURRENT ROW
      ) AS latency_1h_avg
    FROM per_minute
  )
SELECT
  minute,
  request_count,
  error_rate,
  avg_latency_ms,
  p99_latency_ms,
  total_bytes_sent,
  unique_clients,
  request_count_1h_avg,
  error_rate_1h_avg,
  latency_1h_avg,
  -- Anomaly-oriented features for ML
  SAFE_DIVIDE(request_count, request_count_1h_avg) AS request_count_ratio,
  error_rate - error_rate_1h_avg AS error_rate_delta,
  avg_latency_ms - latency_1h_avg AS latency_delta_ms
FROM rolling
ORDER BY minute;
