"""Domain-level operations on sky maps - pure functions without I/O."""

from __future__ import annotations

import importlib

import numpy as np


class SkyMapAnalysis:
    """
    Domain Service para análises científicas de mapas HEALPix.

    Fornece operações matemáticas puras sobre mapas de céu.
    Não depende de bibliotecas específicas de infraestrutura.
    """

    @staticmethod
    def mean(map_data: np.ndarray) -> float:
        """Calcula a média dos valores do mapa."""
        if not isinstance(map_data, np.ndarray):
            msg = "map_data deve ser numpy.ndarray"
            raise TypeError(msg)

        return float(np.mean(map_data))

    @staticmethod
    def rms(map_data: np.ndarray) -> float:
        """Calcula o RMS (root mean square) dos valores do mapa."""
        if not isinstance(map_data, np.ndarray):
            msg = "map_data deve ser numpy.ndarray"
            raise TypeError(msg)

        return float(np.sqrt(np.mean(map_data**2)))

    @staticmethod
    def min_max(map_data: np.ndarray) -> tuple[float, float]:
        """Retorna os valores mínimo e máximo do mapa."""
        if not isinstance(map_data, np.ndarray):
            msg = "map_data deve ser numpy.ndarray"
            raise TypeError(msg)

        return float(np.min(map_data)), float(np.max(map_data))

    @staticmethod
    def angular_power_spectrum(
        map_data: np.ndarray, lmax: int | None = None
    ) -> np.ndarray:
        """
        Calcula o espectro de potência angular C_ell.

        Nota: Esta é uma operação que requer healpy.
        Para versão infrastructure-aware, use HealpySkyMapAnalyzerAdapter.
        """
        try:
            hp = importlib.import_module("healpy")
        except ImportError as e:
            msg = "healpy é necessário para calcular angular_power_spectrum"
            raise ImportError(msg) from e

        if not isinstance(map_data, np.ndarray):
            msg = "map_data deve ser numpy.ndarray"
            raise TypeError(msg)

        if lmax is not None and lmax <= 0:
            msg = "lmax deve ser positivo"
            raise ValueError(msg)

        return hp.anafast(map_data, lmax=lmax)
