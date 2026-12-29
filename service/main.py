from __future__ import annotations

import os
import random
import time
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from prometheus_client import Counter, Gauge, Histogram, make_asgi_app

app = FastAPI(
    title="Sentinels Demo Service",
    description="Instrumented service for monitoring and anomaly-detection demonstrations.",
    version="0.2.0",
)
app.mount("/metrics", make_asgi_app())

REQUESTS = Counter(
    "sentinel_demo_requests_total",
    "Total requests served by the demo workload.",
    ["route", "status"],
)
LATENCY = Histogram(
    "sentinel_demo_request_duration_seconds",
    "Request duration in seconds.",
    ["route"],
)
FAILURES = Gauge(
    "sentinel_demo_failure_mode",
    "Active demo failure mode: 0 none, 1 errors, 2 latency.",
)
APP_INFO = Gauge(
    "sentinel_demo_build_info",
    "Build information for the running demo service.",
    ["version"],
)
APP_INFO.labels(version="0.2.0").set(1)

FailureMode = Literal["none", "errors", "latency"]
failure_mode: FailureMode = "none"
FAILURES.set(0)


@app.get("/", tags=["service"])
def root() -> dict[str, str]:
    return {"service": "sentinels-demo-service", "status": "running"}


@app.get("/healthz", tags=["health"])
def healthz() -> dict[str, str]:
    """Liveness probe: the process can answer HTTP requests."""
    return {"status": "ok"}


@app.get("/readyz", tags=["health"])
def readyz() -> dict[str, str]:
    """Readiness probe: the service is ready to receive demo traffic."""
    return {"status": "ready"}


@app.get("/work", tags=["workload"])
def work() -> dict[str, str]:
    global failure_mode

    started = time.perf_counter()
    status = "200"
    try:
        if failure_mode == "latency":
            time.sleep(random.uniform(1.5, 2.5))
        if failure_mode == "errors" and random.random() < 0.8:
            status = "500"
            raise HTTPException(status_code=500, detail="Injected demo failure")
        return {"result": "ok", "failure_mode": failure_mode}
    finally:
        REQUESTS.labels(route="work", status=status).inc()
        LATENCY.labels(route="work").observe(time.perf_counter() - started)


@app.post("/admin/failure/{mode}", tags=["demo controls"])
def set_failure(
    mode: FailureMode,
    x_demo_token: str | None = Header(default=None),
) -> dict[str, str]:
    """Enable controlled fault injection for local demonstrations only."""
    global failure_mode

    expected_token = os.getenv("DEMO_TOKEN")
    if not expected_token:
        raise HTTPException(
            status_code=503,
            detail="Demo controls are disabled: DEMO_TOKEN is not configured.",
        )
    if x_demo_token != expected_token:
        raise HTTPException(status_code=403, detail="Invalid demo token")

    failure_mode = mode
    FAILURES.set({"none": 0, "errors": 1, "latency": 2}[mode])
    return {"failure_mode": failure_mode}
