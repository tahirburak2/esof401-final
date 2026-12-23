"""API behavior tests with an isolated store for each test."""

from datetime import datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    with TestClient(create_app()) as test_client:
        yield test_client


def create_incident(client: TestClient, title: str = "Database outage") -> dict:
    response = client.post(
        "/incidents",
        json={"title": title, "description": "Users cannot sign in", "severity": "high"},
    )
    assert response.status_code == 201
    return response.json()


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "application": "Incident Tracker API",
        "status": "healthy",
        "author": "Tahir Burak Avar",
    }


def test_create_incident(client: TestClient) -> None:
    incident = create_incident(client)
    assert UUID(incident["id"])
    assert incident["status"] == "open"
    assert incident["severity"] == "high"
    assert datetime.fromisoformat(incident["created_at"]).utcoffset().total_seconds() == 0
    assert incident["updated_at"] == incident["created_at"]


def test_list_incidents(client: TestClient) -> None:
    assert client.get("/incidents").json() == []
    create_incident(client, "First")
    create_incident(client, "Second")
    assert len(client.get("/incidents").json()) == 2


def test_get_incident(client: TestClient) -> None:
    incident = create_incident(client)
    response = client.get(f"/incidents/{incident['id']}")
    assert response.status_code == 200
    assert response.json() == incident


def test_update_status(client: TestClient) -> None:
    incident = create_incident(client)
    response = client.patch(f"/incidents/{incident['id']}", json={"status": "investigating"})
    assert response.status_code == 200
    assert response.json()["status"] == "investigating"
    assert response.json()["created_at"] == incident["created_at"]
    assert datetime.fromisoformat(response.json()["updated_at"]) >= datetime.fromisoformat(incident["updated_at"])


@pytest.mark.parametrize("method", ["get", "patch"])
def test_missing_incident_returns_404(client: TestClient, method: str) -> None:
    incident_id = uuid4()
    response = (
        client.get(f"/incidents/{incident_id}")
        if method == "get"
        else client.patch(f"/incidents/{incident_id}", json={"status": "resolved"})
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "path,payload",
    [
        ("/incidents", {"title": "", "description": "Issue", "severity": "high"}),
        ("/incidents", {"title": "Issue", "description": "Details", "severity": "critical"}),
    ],
)
def test_invalid_create_returns_422(client: TestClient, path: str, payload: dict) -> None:
    assert client.post(path, json=payload).status_code == 422


def test_invalid_status_returns_422(client: TestClient) -> None:
    incident = create_incident(client)
    assert client.patch(f"/incidents/{incident['id']}", json={"status": "unknown"}).status_code == 422
    assert client.get("/incidents?status=unknown").status_code == 422


def test_status_filter(client: TestClient) -> None:
    first = create_incident(client, "Open issue")
    second = create_incident(client, "Resolved issue")
    client.patch(f"/incidents/{second['id']}", json={"status": "resolved"})
    response = client.get("/incidents?status=open")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [first["id"]]


def test_store_isolation_between_tests(client: TestClient) -> None:
    assert client.get("/incidents").json() == []
