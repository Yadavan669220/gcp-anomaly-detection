#!/usr/bin/env python3
"""
Simulate application and network logs for anomaly detection pipeline.
Output: JSON (and optional CSV) to data/ for upload to Cloud Storage.
"""

import json
import random
import argparse
from datetime import datetime, timedelta
from pathlib import Path

# Deterministic-ish but varied traffic
ENDPOINTS = ["/api/health", "/api/users", "/api/orders", "/api/search", "/api/login", "/admin", "/static/"]
STATUS_CODES = [200, 200, 200, 201, 400, 401, 403, 404, 500]  # more 200s
METHODS = ["GET", "GET", "GET", "POST", "PUT", "DELETE"]


def generate_normal_log(ts: datetime) -> dict:
    """Single log row: normal traffic pattern."""
    return {
        "timestamp": ts.isoformat() + "Z",
        "method": random.choice(METHODS),
        "endpoint": random.choice(ENDPOINTS),
        "status_code": random.choices(STATUS_CODES, weights=[40, 25, 10, 5, 5, 3, 2, 5, 5], k=1)[0],
        "latency_ms": max(10, int(random.gauss(80, 40))),
        "bytes_sent": random.randint(100, 5000),
        "client_ip": f"10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}",
    }


def generate_anomalous_log(ts: datetime) -> dict:
    """Single log row: anomalous (spike/error/weird pattern)."""
    anomaly_type = random.choice(["error_spike", "latency_spike", "rare_endpoint", "burst"])
    base = generate_normal_log(ts)
    if anomaly_type == "error_spike":
        base["status_code"] = random.choice([500, 502, 503])
        base["latency_ms"] = random.randint(500, 3000)
    elif anomaly_type == "latency_spike":
        base["latency_ms"] = random.randint(2000, 8000)
    elif anomaly_type == "rare_endpoint":
        base["endpoint"] = "/api/internal/debug" if random.random() > 0.5 else "/api/admin/export"
        base["status_code"] = random.choice([200, 403])
    else:  # burst: many requests in same second
        base["bytes_sent"] = random.randint(50000, 200000)
    return base


def main():
    parser = argparse.ArgumentParser(description="Generate simulated log data")
    parser.add_argument("--num-records", type=int, default=5000, help="Total log records")
    parser.add_argument("--anomaly-ratio", type=float, default=0.05, help="Fraction of anomalous logs (0–1)")
    parser.add_argument("--output-dir", type=str, default="data", help="Output directory")
    parser.add_argument("--format", choices=["json", "jsonl"], default="jsonl", help="Output format")
    parser.add_argument("--days", type=int, default=3, help="Spread logs over N days")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    end = datetime.utcnow()
    start = end - timedelta(days=args.days)
    total_seconds = int((end - start).total_seconds())
    num_anomaly = int(args.num_records * args.anomaly_ratio)
    num_normal = args.num_records - num_anomaly

    logs = []
    for _ in range(num_normal):
        ts = start + timedelta(seconds=random.randint(0, total_seconds))
        logs.append(generate_normal_log(ts))
    for _ in range(num_anomaly):
        ts = start + timedelta(seconds=random.randint(0, total_seconds))
        logs.append(generate_anomalous_log(ts))
    random.shuffle(logs)
    logs.sort(key=lambda x: x["timestamp"])

    out_file = out_dir / f"logs_{start.strftime('%Y%m%d')}_{end.strftime('%Y%m%d')}.jsonl"
    with open(out_file, "w") as f:
        for log in logs:
            f.write(json.dumps(log) + "\n")

    print(f"Wrote {len(logs)} records to {out_file} ({num_anomaly} anomalous)")
    return str(out_file)


if __name__ == "__main__":
    main()
