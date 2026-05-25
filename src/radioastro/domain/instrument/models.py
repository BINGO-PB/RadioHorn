"""Modelos de domínio do instrumento radioastronômico."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BeamProfile:
    width_deg: float
    gain_db: float
    polarization: str


@dataclass(frozen=True)
class Pointing:
    azimuth_deg: float
    elevation_deg: float


@dataclass
class Radiotelescope:
    name: str
    location: str
    beam: BeamProfile
    pointing: Pointing


@dataclass
class SpectrometerSession:
    session_id: str
    bandwidth_hz: float
    center_frequency_hz: float
    integration_time_s: float
