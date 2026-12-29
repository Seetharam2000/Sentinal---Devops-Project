"""Prometheus-backed error-rate detector for the Sentinels demo stack."""

from __future__ import annotations

import logging
import os
import signal
import time
from typing import Any

import requests

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus:9090").rstrip("/")
CHECK_EVERY_SECONDS = max(5, int(os.getenv("CHECK_EVERY_SECONDS", "15")))
ERROR_RATE_THRESHOLD = min(
    1.0, max(0.0, float(os.getenv("ERROR_RATE_THRESHOLD", "0.20")))
)
REQUEST_TIMEOUT_SECONDS = max(1, int(os.getenv("PROMETHEUS_TIMEOUT_SECONDS", "5")))

QUERY = """
sum(rate(sentinel_demo_requests_total{status="500"}[1m]))
/
clamp_min(sum(rate(sentinel_demo_requests_total[1m])), 0.001)
"""

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("sentinels.detector")
running = True


def stop(_signum: int, _frame: Any) -> None:
    """Request graceful shutdown from Docker or the operating system."""
    global running
    running = False


def check_error_rate(session: requests.Session | None = None) -> float:
    """Query Prometheus and return the latest error ratio (0.0–1.0)."""
    client = session or requests
    response = client.get(
        f"{PROMETHEUS_URL}/api/v1/query",
        params={"query": QUERY},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "success":
        raise RuntimeError(f"Prometheus query failed: {payload!r}")

    results = payload.get("data", {}).get("result", [])
    if not results:
        return 0.0

    value = float(results[0]["value"][1])
    return min(1.0, max(0.0, value))


def run() -> None:
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    logger.info(
        "Detector started; prometheus=%s interval=%ss threshold=%.0f%%",
        PROMETHEUS_URL,
        CHECK_EVERY_SECONDS,
        ERROR_RATE_THRESHOLD * 100,
    )

    with requests.Session() as session:
        while running:
            try:
                error_rate = check_error_rate(session)
                logger.info("Current error rate: %.1f%%", error_rate * 100)
                if error_rate > ERROR_RATE_THRESHOLD:
                    logger.warning(
                        "ANOMALY: error rate %.1f%% exceeds threshold %.1f%%",
                        error_rate * 100,
                        ERROR_RATE_THRESHOLD * 100,
                    )
            except (requests.RequestException, ValueError, KeyError, RuntimeError):
                logger.exception("Unable to evaluate Prometheus metrics")

            remaining = CHECK_EVERY_SECONDS
            while running and remaining > 0:
                time.sleep(min(1, remaining))
                remaining -= 1

    logger.info("Detector stopped.")


if __name__ == "__main__":
    run()
