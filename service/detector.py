import os
import time

import requests

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
CHECK_EVERY_SECONDS = 15

QUERY = """
sum(rate(sentinel_demo_requests_total{status="500"}[1m]))
/
clamp_min(sum(rate(sentinel_demo_requests_total[1m])), 0.001)
"""


def check_error_rate():
    response = requests.get(
        f"{PROMETHEUS_URL}/api/v1/query",
        params={"query": QUERY},
        timeout=5,
    )
    response.raise_for_status()

    result = response.json()["data"]["result"]
    return float(result[0]["value"][1]) if result else 0.0


while True:
    try:
        error_rate = check_error_rate()
        print(f"Current error rate: {error_rate:.1%}", flush=True)

        if error_rate > 0.20:
            print("ALERT: error rate is above 20%!", flush=True)

    except Exception as error:
        print(f"Could not check Prometheus: {error}", flush=True)

    time.sleep(CHECK_EVERY_SECONDS)