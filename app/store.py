"""Small in-memory incident store; data is lost on process restart."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.models import Incident, IncidentCreate, Status


class IncidentStore:
    def __init__(self) -> None:
        self._incidents: dict[UUID, Incident] = {}

    def create(self, data: IncidentCreate) -> Incident:
        now = datetime.now(timezone.utc)
        incident = Incident(
            id=uuid4(),
            **data.model_dump(),
            status="open",
            created_at=now,
            updated_at=now,
        )
        self._incidents[incident.id] = incident
        return incident

    def list(self, status: Status | None = None) -> list[Incident]:
        incidents = list(self._incidents.values())
        return [item for item in incidents if item.status == status] if status else incidents

    def get(self, incident_id: UUID) -> Incident | None:
        return self._incidents.get(incident_id)

    def update_status(self, incident_id: UUID, status: Status) -> Incident | None:
        incident = self.get(incident_id)
        if incident is None:
            return None
        updated = incident.model_copy(
            update={"status": status, "updated_at": datetime.now(timezone.utc)}
        )
        self._incidents[incident_id] = updated
        return updated
