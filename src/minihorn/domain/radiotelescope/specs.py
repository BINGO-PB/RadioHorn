"""
Módulo: src/minihorn/domain/radiotelescope/specs.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from radioskysims.domain.common import Observer
from radioskysims.domain.radiotelescope.antenna.models import Antenna
from radioskysims.domain.radiotelescope.backend.spectrometer.models import (
    SpectrometerBackend,
)


class RadiotelescopeSpec(BaseModel):
    """Domain specification for a radiotelescope setup."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    observer: Observer
    antenna: Antenna
    backend: SpectrometerBackend | None = None
