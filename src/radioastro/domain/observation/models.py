"""Modelos de domínio para observação."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ObservationPlan:
    plan_id: str
    target_name: str
    start_time: datetime
    end_time: datetime
    frequency_hz: float


@dataclass(frozen=True)
class Track:
    track_id: str
    path_description: str


@dataclass
class ObservationSession:
    session_id: str
    plan: ObservationPlan
    status: str


@dataclass
class ObservationMetadata:
    observer: str
    location: str
    comments: str | None = None
