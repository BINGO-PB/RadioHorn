# src/minihorn/domain/radiotelescope/factory.py
"""
Módulo: src/minihorn/domain/radiotelescope/factory.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from radioskysims.domain.radiotelescope.models import Radiotelescope


class RadiotelescopeFactory:
    @staticmethod
    def create(
        lat: float,
        lon: float,
        alt: float,
        freq_min: float,
        freq_max: float,
        beam_id: int | None = None,
    ) -> Radiotelescope:
        """Cria um objeto Radiotelescope a partir dos parâmetros fornecidos."""
        return Radiotelescope(
            earth_location_lat=lat,
            earth_location_lon=lon,
            earth_location_alt=alt,
            frequency_min=freq_min,
            frequency_max=freq_max,
            beam_id=beam_id,
        )
