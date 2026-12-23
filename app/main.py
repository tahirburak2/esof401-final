"""HTTP interface for the Incident Tracker API."""

import logging
from uuid import UUID
from uuid import uuid4
from time import perf_counter

from fastapi import FastAPI, HTTPException, Query, status
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.logging_config import configure_logging
from app.metrics import HttpMetrics
from app.models import Incident, IncidentCreate, IncidentStatusUpdate, Status
from app.store import IncidentStore


def create_app() -> FastAPI:
    app = FastAPI(title="Incident Tracker API")
    store = IncidentStore()
    metrics = HttpMetrics()
    logger = configure_logging()

    @app.middleware("http")
    async def observe_request(request: Request, call_next):
        # Accept only UUID request IDs so untrusted header text never enters logs.
        supplied_id = request.headers.get("X-Request-ID")
        try:
            request_id = str(UUID(supplied_id)) if supplied_id else str(uuid4())
        except (ValueError, TypeError):
            request_id = str(uuid4())
        request.state.request_id = request_id
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse(status_code=500, content={"detail": "Internal server error"})
        duration_seconds = perf_counter() - started
        response.headers["X-Request-ID"] = request_id

        if request.url.path != "/metrics":
            route = request.scope.get("route")
            route_path = route.path if route is not None else "unmatched"
            status_code = response.status_code
            metrics.observe(request.method, route_path, status_code, duration_seconds)
            level = "ERROR" if status_code >= 500 else "WARNING" if status_code >= 400 else "INFO"
            message = (
                "Incident created" if request.method == "POST" and route_path == "/incidents" and status_code == 201
                else "Incident status updated" if request.method == "PATCH" and route_path == "/incidents/{incident_id}" and status_code == 200
                else "Request completed" if status_code < 400
                else "Client request rejected" if status_code < 500
                else "Unexpected server error"
            )
            logger.log(
                getattr(logging, level),
                message,
                extra={
                    "method": request.method,
                    "path": route_path,
                    "status_code": status_code,
                    "duration_ms": round(duration_seconds * 1000, 3),
                    "request_id": request_id,
                },
            )
        return response

    @app.get("/metrics", include_in_schema=False)
    def get_metrics() -> Response:
        return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"application": "Incident Tracker API", "status": "healthy", "author": "Tahir Burak Avar"}

    @app.post("/incidents", response_model=Incident, status_code=status.HTTP_201_CREATED)
    def create_incident(data: IncidentCreate) -> Incident:
        return store.create(data)

    @app.get("/incidents", response_model=list[Incident])
    def list_incidents(status_filter: Status | None = Query(default=None, alias="status")) -> list[Incident]:
        return store.list(status_filter)

    @app.get("/incidents/{incident_id}", response_model=Incident)
    def get_incident(incident_id: UUID) -> Incident:
        incident = store.get(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="Incident not found")
        return incident

    @app.patch("/incidents/{incident_id}", response_model=Incident)
    def update_incident(incident_id: UUID, data: IncidentStatusUpdate) -> Incident:
        incident = store.update_status(incident_id, data.status)
        if incident is None:
            raise HTTPException(status_code=404, detail="Incident not found")
        return incident

    return app


app = create_app()
