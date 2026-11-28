# Sentinels — DevOps Monitoring & Anomaly Detection

Sentinels is a containerized observability demo. It instruments an HTTP service, collects application metrics with Prometheus, and runs a Python detector that warns when the observed HTTP error ratio crosses a configurable threshold.

## Architecture

```text
Client
  |
  v
FastAPI demo service (:8000)
  |-- /healthz       liveness endpoint
  |-- /readyz        readiness endpoint
  |-- /work          instrumented workload
  |-- /metrics       Prometheus metrics
  '-- /admin/failure/{mode}  controlled demo fault injection
             |
             v
Prometheus (:9090) <---- scrapes /metrics every 5 seconds
             |
             v
Python detector ---- queries Prometheus every 15 seconds
```

## Requirements

- Docker Engine
- Docker Compose v2 (`docker compose`)
- `curl` for the examples

## Run locally

```bash
docker compose up --build -d
docker compose ps
```

Service endpoints:

| URL | Purpose |
|---|---|
| http://localhost:8000/ | Service information |
| http://localhost:8000/healthz | Liveness |
| http://localhost:8000/readyz | Readiness |
| http://localhost:8000/docs | FastAPI interactive API docs |
| http://localhost:8000/metrics | Prometheus metrics |
| http://localhost:9090 | Prometheus UI |
| http://localhost:9090/targets | Scrape target status |

## Exercise the detector

Generate normal traffic:

```bash
for i in $(seq 1 30); do curl -s http://localhost:8000/work; echo; done
```

Enable controlled error mode (the default local demo token is shown):

```bash
curl -X POST \
  -H "X-Demo-Token: local-demo" \
  http://localhost:8000/admin/failure/errors
```

Generate enough traffic for Prometheus to observe errors:

```bash
for i in $(seq 1 60); do curl -s -o /dev/null http://localhost:8000/work; done
docker compose logs -f detector
```

Reset the service:

```bash
curl -X POST \
  -H "X-Demo-Token: local-demo" \
  http://localhost:8000/admin/failure/none
```

Try latency mode:

```bash
curl -X POST \
  -H "X-Demo-Token: local-demo" \
  http://localhost:8000/admin/failure/latency
```

Stop the stack:

```bash
docker compose down
```

Use `docker compose down -v` only when you also want to delete the persisted Prometheus time-series volume.

## Configuration

| Variable | Default | Description |
|---|---:|---|
| `DEMO_TOKEN` | `local-demo` | Token required for demo fault injection |
| `PROMETHEUS_URL` | `http://prometheus:9090` | Prometheus API URL |
| `CHECK_EVERY_SECONDS` | `15` | Detector polling interval (minimum 5 seconds) |
| `ERROR_RATE_THRESHOLD` | `0.20` | Error ratio that triggers a warning |
| `LOG_LEVEL` | `INFO` | Detector log verbosity |

For local use, create a `.env` file and set a non-default `DEMO_TOKEN`. The fault-injection endpoint is intended only for local experimentation; do not expose it publicly without authentication, authorization, rate limiting, and network restrictions.

## Roadmap

- [x] Containerized FastAPI workload
- [x] Prometheus metrics and scrape configuration
- [x] Python error-rate detector
- [x] Health/readiness endpoints and container health checks
- [x] Persistent Prometheus storage
- [ ] Grafana dashboards and alert rules
- [ ] Unit and integration tests
- [ ] GitHub Actions CI
- [ ] Jenkins pipeline and image publishing
- [ ] Dependency and container vulnerability scanning

## Troubleshooting

View logs:

```bash
docker compose logs -f demo-service prometheus detector
```

Check health:

```bash
docker compose ps
curl -i http://localhost:8000/healthz
curl -i http://localhost:8000/readyz
```

If the detector reports no data immediately after startup, generate traffic and wait for Prometheus to collect enough samples for the one-minute rate window.
