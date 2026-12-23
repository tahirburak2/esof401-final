"""Validated request and response models for incidents."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high"]
Status = Literal["open", "investigating", "resolved"]


class IncidentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=1000)
    severity: Severity


class IncidentStatusUpdate(BaseModel):
    status: Status


class Incident(IncidentCreate):
    id: UUID
    status: Status
    created_at: datetime
    updated_at: datetime
