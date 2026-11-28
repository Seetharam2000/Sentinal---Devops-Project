# Sentinels — DevOps Monitoring & Anomaly Detection

Sentinels is a containerized observability demo. It instruments an HTTP service, collects application metrics with Prometheus, evaluates alert rules, and visualizes service health in a pre-provisioned Grafana dashboard.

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
Prometheus (:9090) ----> Prometheus alert rules
  |                         |
  |                         '-- service down / high 5xx / p95 latency
  |
  '--> Python detector (threshold-based error-rate warning)
  |
  '--> Grafana (:3000) with provisioned Prometheus datasource + dashboard
```

## Requirements

- Docker Engine
- Docker Compose v2 (`docker compose`)
- `curl` for the examples below

## Configure and run locally

Copy the environment template and replace both secrets with unique values:

```bash
cp .env.example .env
```

Then start the stack:

```bash
docker compose up --build -d
docker compose ps
```

Do not commit your `.env` file. It is excluded by `.gitignore`.

## Service endpoints

| URL | Purpose |
|---|---|
| http://localhost:8000/ | Service information |
| http://localhost:8000/healthz | Liveness |
| http://localhost:8000/readyz | Readiness |
| http://localhost:8000/docs | FastAPI interactive API docs |
| http://localhost:8000/metrics | Prometheus metrics |
| http://localhost:9090 | Prometheus UI |
| http://localhost:9090/targets | Scrape target status |
| http://localhost:9090/alerts | Prometheus alert rule status |
| http://localhost:3000 | Grafana dashboard (bound to localhost only) |

Grafana credentials are the values configured in `.env`. The dashboard is provisioned automatically under the **Sentinels** folder.

## Exercise the detector and alerts

Generate normal traffic:

```bash
for i in $(seq 1 30); do curl -s http://localhost:8000/work; echo; done
```

Enable controlled error mode. Replace the placeholder with the DEMO_TOKEN value from your `.env` file:

```bash
curl -X POST \
  -H "X-Demo-Token: <your-DEMO_TOKEN>" \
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
  -H "X-Demo-Token: <your-DEMO_TOKEN>" \
  http://localhost:8000/admin/failure/none
```

Try latency mode:

```bash
curl -X POST \
  -H "X-Demo-Token: <your-DEMO_TOKEN>" \
  http://localhost:8000/admin/failure/latency
```

Stop the stack:

```bash
docker compose down
```

Use `docker compose down -v` only when you also want to delete the persisted Prometheus and Grafana data volumes.

## Alert rules

Prometheus evaluates three rules from `prometheus/alerts.yml`:

| Alert | Condition | Hold duration |
|---|---|---:|
| `SentinelServiceDown` | Demo-service scrape target is down | 1 minute |
| `SentinelHighErrorRate` | HTTP 5xx ratio exceeds 20% with sufficient traffic | 2 minutes |
| `SentinelHighP95Latency` | p95 request latency exceeds 1 second | 2 minutes |

The rules are visible in Prometheus at `/alerts`. Alertmanager notification routing is not configured yet; this milestone provides rule evaluation and dashboard visibility.

## Configuration

| Variable | Default | Description |
|---|---:|---|
| `DEMO_TOKEN` | Required | Token required for demo fault injection |
| `GRAFANA_ADMIN_USER` | `admin` | Grafana administrator username |
| `GRAFANA_ADMIN_PASSWORD` | Required | Grafana administrator password |
| `CHECK_EVERY_SECONDS` | `15` | Detector polling interval (minimum 5 seconds) |
| `ERROR_RATE_THRESHOLD` | `0.20` | Detector warning threshold |
| `LOG_LEVEL` | `INFO` | Detector log verbosity |

The fault-injection endpoint is intended only for local experimentation. Do not expose it publicly without authentication, authorization, rate limiting, and network restrictions.

## Roadmap

- [x] Containerized FastAPI workload
- [x] Prometheus metrics and persistent time-series storage
- [x] Python error-rate detector
- [x] Health/readiness endpoints and container health checks
- [x] Automated tests and GitHub Actions CI
- [x] Provisioned Grafana dashboard
- [x] Prometheus alert rules for availability, errors, and latency
- [ ] Alertmanager notification routing
- [x] Jenkins build and smoke-test pipeline
- [ ] Container image publishing and deployment automation
- [ ] Container and dependency vulnerability scanning

## Troubleshooting

View logs:

```bash
docker compose logs -f demo-service prometheus detector grafana
```

Check health:

```bash
docker compose ps
curl -i http://localhost:8000/healthz
curl -i http://localhost:8000/readyz
```

If the detector reports no data immediately after startup, generate traffic and wait for Prometheus to collect enough samples for the one-minute rate window.


## Jenkins pipeline

The repository includes a `Jenkinsfile` for a Jenkins agent with Python 3.12, Docker Engine, Docker Compose v2, and `curl` installed. The pipeline:

1. Checks out the configured SCM revision.
2. Installs development dependencies and runs compilation plus unit tests.
3. Validates Compose configuration, builds the images, and starts the stack.
4. Smoke-tests the FastAPI service, Prometheus readiness/scrape target, and Grafana health endpoint.
5. Removes the isolated Jenkins Compose project and its volumes in the post-build cleanup.

### Jenkins credentials

Create two Jenkins credentials using **Secret text**:

| Credential ID | Value |
|---|---|
| `sentinels-demo-token` | A long random token for the demo fault-injection endpoint |
| `sentinels-grafana-admin-password` | A strong Grafana administrator password |

Create a Pipeline job connected to this repository and use `Jenkinsfile` as the Script Path. The Jenkins agent must be allowed to execute Docker commands. Use a dedicated CI agent: the pipeline removes its own `sentinels-jenkins-ci` Compose project and volumes after each run.

The Jenkins pipeline currently performs build and smoke-test validation; publishing images to a registry and deploying to a persistent environment are separate follow-on stages.
