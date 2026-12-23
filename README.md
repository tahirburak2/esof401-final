# Incident Tracker API

An individual ESOF401 Software Deployment & Maintenance project by **Tahir Burak Avar**. The service provides a small in-memory incident API, a lightweight incident web interface, and automated testing, container packaging, monitoring, and centralized logging.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/incidents` | Create an incident (201) |
| GET | `/incidents` | List incidents; optional `?status=open` filter |
| GET | `/incidents/{incident_id}` | Get one incident (404 if absent) |
| PATCH | `/incidents/{incident_id}` | Update its status (404 if absent) |
| GET | `/health` | Health and author information |
| GET | `/metrics` | Prometheus metrics |

Interactive API documentation is available at `/docs`. Incidents are stored in memory and disappear when the API process restarts. Input is validated with Pydantic; invalid requests receive 422.

## Run locally

Use Python 3.12:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/docs> or check `curl http://127.0.0.1:8000/health`. Run tests with `python -m pytest -q`.

## Run the monitoring stack

Docker Compose starts the web interface, API, Prometheus, Grafana, Loki, and Alloy. Before starting it, copy `.env.example` to `.env` and replace the example Grafana password with a unique local value. The `.env` file is ignored by Git.

```sh
cp .env.example .env
# Edit .env locally, then:
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Open the incident web interface at <http://localhost:8080>. Create incidents, filter the list, and update status there. Nginx serves the static frontend and proxies `/api/` to the API over Docker's internal network, so the browser uses one origin. The API documentation remains at <http://localhost:8000/docs>, Prometheus at <http://localhost:9090>, and Grafana at <http://localhost:3000>. Grafana's default local username is `admin`; use the password from your local `.env` file. The Prometheus and Loki data sources and the four-panel dashboard are provisioned automatically. Loki has no host port; Alloy collects only API container logs through Docker discovery. Docker socket access grants broad Docker API capabilities even with a read-only mount, so use this stack only in a trusted local environment.

To generate bounded local traffic for the dashboard and logs:

```sh
python3.12 monitoring/generate_traffic.py
```

The API writes structured JSON logs to stdout with request IDs. Prometheus scrapes `/metrics`; that endpoint does not count its own scrape requests. The alert rule reports when the API target is down.

## Delivery and evidence

`.github/workflows/ci.yml` runs separate Build, Test, and Package jobs on pushes and pull requests. Package builds both Docker images and smoke tests the API `/health` endpoint and the frontend proxy. Successful pushes to `main` publish the API image for `linux/amd64` and `linux/arm64` to `ghcr.io/tahirburak2/esof401-final` with commit SHA and `latest` tags. The workflow uses GitHub's short-lived `GITHUB_TOKEN`; no registry credential is stored in the repository.

Configuration is in `Dockerfile`, `docker-compose.yml`, and `monitoring/`. The real validation screenshots are in `docs/screenshots/`. The submission report is [Tahir_Burak_Avar_20232022935_ESOF401_Final.docx](docs/report/Tahir_Burak_Avar_20232022935_ESOF401_Final.docx).
