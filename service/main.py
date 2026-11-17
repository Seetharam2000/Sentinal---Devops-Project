from fastapi import FastAPI, Header, HTTPException
from prometheus_client import Counter, Gauge, Histogram, make_asgi_app
import os
import random
import time

app = FastAPI(title="Sentinel Demo Service")
app.mount("/metrics", make_asgi_app())

REQUESTS = Counter(
    "sentinel_demo_requests_total",
    "Requests served",
    ["route", "status"],
)
LATENCY = Histogram(
    "sentinel_demo_request_duration_seconds",
    "Request duration",
    ["route"],
)
FAILURES = Gauge(
    "sentinel_demo_failure_mode",
    "Active demo failure mode: 0 none, 1 errors, 2 latency",
)

failure_mode = "none"


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/work")
def work():
    global failure_mode

    started = time.perf_counter()

    if failure_mode == "latency":
        time.sleep(random.uniform(1.5, 2.5))

    if failure_mode == "errors" and random.random() < 0.8:
        REQUESTS.labels(route="work", status="500").inc()
        LATENCY.labels(route="work").observe(time.perf_counter() - started)
        raise HTTPException(status_code=500, detail="Injected demo failure")

    REQUESTS.labels(route="work", status="200").inc()
    LATENCY.labels(route="work").observe(time.perf_counter() - started)

    return {"result": "ok", "failure_mode": failure_mode}


@app.post("/admin/failure/{mode}")
def set_failure(
    mode: str,
    x_demo_token: str | None = Header(default=None),
):
    global failure_mode

    if x_demo_token != os.getenv("DEMO_TOKEN", "local-demo"):
        raise HTTPException(status_code=403, detail="Invalid demo token")

    if mode not in {"none", "errors", "latency"}:
        raise HTTPException(
            status_code=400,
            detail="Mode must be none, errors, or latency",
        )

    failure_mode = mode
    FAILURES.set({"none": 0, "errors": 1, "latency": 2}[mode])

    return {"failure_mode": failure_mode}