# src/minihorn/domain/skymap/operations.py
"""
Módulo: src/minihorn/domain/data/maps/operations.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

import healpy as hp
import numpy as np

from .exceptions import AnalysisError, InvalidNSideError
from .value_objects import NSide


class SkyMapOperations:
    """
    Domain Service com operações físicas sobre mapas HEALPix.
    """

    @staticmethod
    def smooth(map_data: np.ndarray, fwhm_rad: float) -> np.ndarray:
        """
        Aplica convolução com feixe gaussiano.

        Parameters
        ----------
        map_data : np.ndarray
            Mapa HEALPix
        fwhm_rad : float
            Full Width at Half Maximum em radianos
        """
        if not isinstance(map_data, np.ndarray):
            msg = "map_data deve ser numpy.ndarray"
            raise AnalysisError(msg)

        if fwhm_rad <= 0:
            msg = "fwhm_rad deve ser positivo"
            raise AnalysisError(msg)

        return hp.smoothing(map_data, fwhm=fwhm_rad)

    @staticmethod
    def rotate(map_data: np.ndarray, rot: tuple[float, float, float]) -> np.ndarray:
        """
        Rotaciona o mapa usando ângulos de Euler (ZYX).

        rot = (alpha, beta, gamma) em radianos
        """
        if len(rot) != 3:
            msg = "rot deve ter 3 ângulos (alpha, beta, gamma)"
            raise AnalysisError(msg)

        alm = hp.map2alm(map_data)
        alm_rot = hp.rotate_alm(alm, rot=rot)
        return hp.alm2map(alm_rot, hp.get_nside(map_data), verbose=False)

    @staticmethod
    def downgrade(map_data: np.ndarray, target_nside: NSide) -> np.ndarray:
        """
        Reamostra o mapa para um NSide menor.
        """
        if not isinstance(target_nside, NSide):
            msg = "target_nside deve ser NSide"
            raise InvalidNSideError(msg)

        return hp.ud_grade(
            map_data,
            nside_out=target_nside.value,
            order_in="RING",
            order_out="RING",
            power=-2,
        )
