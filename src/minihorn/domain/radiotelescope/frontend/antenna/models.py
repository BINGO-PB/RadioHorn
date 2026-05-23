"""
Módulo: src/minihorn/domain/radiotelescope/frontend/antenna/models.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from radioskysims.domain.common import FrequencyRange


class Pointing(BaseModel):
    """Pointing configuration for a transit telescope (alt/az)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    mode: str = Field(default="transit")
    alt_deg: float = Field(default=90.0, description="Altitude in degrees")
    az_deg: float = Field(default=0.0, description="Azimuth in degrees")
    params: dict[str, float | int | str] = Field(default_factory=dict)


class BeamSpec(BaseModel):
    """Lightweight beam description for configuration wiring."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str | None = None
    polarizations: list[str] = Field(default_factory=list)
    beam_pattern_file: str | None = None
    frequency_range: FrequencyRange | None = None


class Antenna(BaseModel):
    """Antenna configuration: beam + pointing + frequency range."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    frequency_range: FrequencyRange | None = None
    pointing: Pointing = Field(default_factory=Pointing)
    beam: BeamSpec | None = None
