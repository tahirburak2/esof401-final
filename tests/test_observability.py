"""Focused checks for JSON logs and per-app HTTP metrics."""

import json
import logging
from uuid import uuid4
from datetime import datetime

from fastapi.testclient import TestClient

from app.main import create_app
from app.logging_config import JsonFormatter


def sample_value(metrics: str, name: str, labels: str) -> float:
    target = f"{name}{{{labels}}} "
    return float(next(line.removeprefix(target) for line in metrics.splitlines() if line.startswith(target)))


def test_metrics_endpoint_and_successful_request() -> None:
    with TestClient(create_app()) as client:
        assert client.get("/health").status_code == 200
        response = client.get("/metrics")
        assert response.status_code == 200
        assert "text/plain" in response.headers["content-type"]
        labels = 'method="GET",route="/health",status_code="200"'
        assert sample_value(response.text, "http_requests_total", labels) == 1
        assert sample_value(response.text, "http_request_duration_seconds_count", labels) == 1
        assert client.get("/metrics").text == response.text


def test_error_metrics_use_route_template() -> None:
    with TestClient(create_app()) as client:
        assert client.get(f"/incidents/{uuid4()}").status_code == 404
        metrics = client.get("/metrics").text
        labels = 'method="GET",route="/incidents/{incident_id}",status_code="404"'
        assert sample_value(metrics, "http_requests_total", labels) == 1
        assert sample_value(metrics, "http_errors_total", labels) == 1
        assert "/incidents/00000000" not in metrics


def test_invalid_request_is_counted() -> None:
    with TestClient(create_app()) as client:
        assert client.post("/incidents", json={"title": ""}).status_code == 422
        metrics = client.get("/metrics").text
        labels = 'method="POST",route="/incidents",status_code="422"'
        assert sample_value(metrics, "http_errors_total", labels) == 1


def test_json_logs_and_request_id(caplog) -> None:
    caplog.set_level(logging.INFO, logger="incident_tracker")
    request_id = str(uuid4())
    with TestClient(create_app()) as client:
        response = client.get("/health", headers={"X-Request-ID": request_id})
    assert response.headers["X-Request-ID"] == request_id
    record = next(record for record in caplog.records if record.name == "incident_tracker")
    entry = json.loads(JsonFormatter().format(record))
    assert datetime.fromisoformat(entry["timestamp"]).utcoffset().total_seconds() == 0
    assert entry["service"] == "incident-tracker-api"
    assert entry["message"] == "Request completed"
    assert entry["duration_ms"] >= 0
    assert record.levelname == "INFO"
    assert record.method == "GET"
    assert record.path == "/health"
    assert record.status_code == 200
    assert record.request_id == request_id


def test_warning_log_and_untrusted_request_id(caplog) -> None:
    caplog.set_level(logging.WARNING, logger="incident_tracker")
    with TestClient(create_app()) as client:
        response = client.get(f"/incidents/{uuid4()}", headers={"X-Request-ID": "secret-token-value"})
    assert response.status_code == 404
    assert response.headers["X-Request-ID"] != "secret-token-value"
    record = next(record for record in caplog.records if record.name == "incident_tracker")
    entry = json.loads(JsonFormatter().format(record))
    assert entry["level"] == "WARNING"
    assert entry["path"] == "/incidents/{incident_id}"
    assert entry["status_code"] == 404
    assert "secret-token-value" not in json.dumps(entry)


def test_unexpected_error_is_logged_and_counted(caplog) -> None:
    caplog.set_level(logging.ERROR, logger="incident_tracker")
    app = create_app()

    @app.get("/test-only-failure")
    def fail_for_test() -> None:
        raise RuntimeError("test-only secret must stay out of logs")

    with TestClient(app) as client:
        response = client.get("/test-only-failure")
        metrics = client.get("/metrics").text
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    labels = 'method="GET",route="/test-only-failure",status_code="500"'
    assert sample_value(metrics, "http_errors_total", labels) == 1
    error = next(record for record in caplog.records if record.name == "incident_tracker" and record.levelname == "ERROR")
    assert error.request_id == response.headers["X-Request-ID"]
    assert "secret" not in error.getMessage()


def test_metrics_registry_is_isolated_between_apps() -> None:
    with TestClient(create_app()) as first:
        first.get("/health")
    with TestClient(create_app()) as second:
        assert 'route="/health"' not in second.get("/metrics").text
