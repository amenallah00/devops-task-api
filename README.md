# Items API – DevOps Project

A small REST API (FastAPI, ~120 lines) deployed with a full DevOps toolchain: CI/CD with GitHub Actions, Docker, Kubernetes (kind), observability (Prometheus, Grafana, Jaeger, JSON logs) and security scans (Bandit SAST, OWASP ZAP DAST).

## Architecture

```
Client ──► Kubernetes Service (NodePort 30080) ──► 2 x items-api pods
                                                      │
              ┌───────────────────────────────────────┼──────────────────┐
              ▼                   ▼                   ▼
        /metrics ──► Prometheus ──► Grafana     JSON logs (stdout)   OTLP traces ──► Jaeger
```

CI pipeline (GitHub Actions): `test` + `sast` → `dast` + `k8s` → `docker` (build and push to Docker Hub).

## API endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/items` | List items |
| POST | `/items` | Create an item (`{"name": "...", "description": "..."}`) |
| DELETE | `/items/{id}` | Delete an item (404 if missing) |
| GET | `/metrics` | Prometheus metrics |
| GET | `/docs` | Swagger UI |

Examples:

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/items -H "Content-Type: application/json" -d '{"name":"task 1"}'
curl http://localhost:8000/items
curl -X DELETE http://localhost:8000/items/1
```

## Run locally (Python 3.11 or 3.12)

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
uvicorn app:app --reload
```

## Run with Docker

```bash
docker build -t devops-task-api .
docker run -p 8000:8000 devops-task-api
# or pull the published image
docker run -p 8000:8000 amn000/devops-task-api:latest
```

## Run the full stack with Docker Compose

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| API | http://localhost:8000 |
| Prometheus | http://localhost:9090 |
| Grafana (admin / admin) | http://localhost:3000 |
| Jaeger | http://localhost:16686 |

Import `grafana/dashboard.json` into Grafana (Dashboards → New → Import) and add a Prometheus data source with URL `http://prometheus:9090`.

## Deploy to Kubernetes (kind)

```bash
kind create cluster --name devops --config kind-config.yaml
docker build -t devops-task-api:local .
kind load docker-image devops-task-api:local --name devops
kubectl apply -f k8s/
kubectl rollout status deployment/items-api
curl http://localhost:8080/health
```

The Deployment runs 2 replicas with readiness and liveness probes on `/health` and CPU/memory limits. Note: items are stored in memory, so each replica has its own list.

## Observability

- **Metrics:** `http_requests_total` (method, path, status) and `http_request_duration_seconds` histogram at `/metrics`, scraped by Prometheus, shown in Grafana (`docs/grafana-dashboard.png`).
- **Logs:** one JSON line per request with method, path, status, duration and `trace_id` (`docs/sample-logs-with-traces.txt`).
- **Tracing:** OpenTelemetry FastAPI instrumentation exporting to Jaeger (`docs/jaeger-traces.png`). The `trace_id` in logs matches the trace in Jaeger.

## Security

- **SAST:** Bandit runs in CI and fails on medium severity or higher (`docs/bandit-report.txt`).
- **DAST:** OWASP ZAP API scan against the running container using the OpenAPI spec. First scan: 2 warnings (missing `X-Content-Type-Options` and `Cross-Origin-Resource-Policy` headers). After adding both headers, rescan: 0 warnings, 120 passed (`docs/zap-report-before.html`, `docs/zap-report-after.html`).
- The container runs as a non-root user.

## CI/CD

`.github/workflows/ci.yml` runs on every push and pull request: pytest, Bandit, ZAP, a temporary kind cluster deploy with a smoke test, and finally the image build and push to Docker Hub (push only on `main`). Secrets: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`.

## Project layout

```
app.py              API, metrics, logging, tracing
test_app.py         unit tests
Dockerfile
docker-compose.yml  API + Prometheus + Grafana + Jaeger
prometheus.yml
kind-config.yaml
k8s/                Deployment and Service
grafana/            dashboard JSON
docs/               screenshots, logs, scan reports
.github/workflows/  CI/CD pipeline
```