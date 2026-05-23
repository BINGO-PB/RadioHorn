"""
Módulo: src/minihorn/domain/data/maps/factory.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from typing import Any

import numpy as np

from radioskysims.domain.skymap.models import SkyMap
from radioskysims.domain.skymap.value_objects import NSide, SkyMapDataset
from radioskysims.infrastructure.logging_config import get_logger

logger = get_logger("radioskysims.skymap")


class SkyMapFactory:
    """
    Fábrica de SkyMap com metadados padronizados.

    Mantém o domínio livre de dependências externas (ex.: PySM3).
    """

    def __init__(
        self,
        *,
        unit: str = "unknown",
        frame: str = "galactic",
        field: str = "I",
    ) -> None:
        self._unit = unit
        self._frame = frame
        self._field = field

    def create(
        self,
        *,
        dataset: SkyMapDataset | np.ndarray | Any,
        nside: NSide,
        freq_ghz: float | None = None,
        unit: str | None = None,
        frame: str | None = None,
        field: str | None = None,
    ) -> SkyMap:
        try:
            logger.info(
                "skymap_create_start",
                nside=nside,
                freq_ghz=freq_ghz,
                frame=frame or self._frame,
                field=field or self._field,
            )

            skymap = SkyMap(
                dataset=dataset,
                nside=nside,
                unit=unit or self._unit,
                frame=frame or self._frame,
                freq_ghz=freq_ghz,
                field=field or self._field,
            )

            logger.info("skymap_create_success", nside=nside, freq_ghz=freq_ghz)
            return skymap
        except Exception as e:
            logger.exception(
                "skymap_create_failed",
                nside=nside,
                freq_ghz=freq_ghz,
                error=str(e),
            )
            raise
