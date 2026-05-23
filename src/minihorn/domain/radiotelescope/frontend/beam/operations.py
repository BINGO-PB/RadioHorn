"""  
Módulo: src/minihorn/domain/beam/operations.py

Descrição:
    Operações de transformação e manipulação de feixes (Beam).
    Contém métodos estáticos para normalização, fatiamento, interpolação
    e simetrização de padrões de radiação.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from .models import Beam


class BeamOps:
    """
    Operações de transformação para objetos Beam.

    Fornece métodos estáticos para manipular e transformar dados de feixes,
    incluindo normalização, fatiamento, interpolação e simetrização.
    """

    @staticmethod
    def normalize(beam: Beam) -> Beam:
        """
        Normaliza a amplitude do feixe pelo valor máximo.

        Args:
            beam (Beam): Feixe a ser normalizado.

        Returns:
            Beam: Novo feixe com amplitude normalizada (máximo = 1).
        """
        ds = beam.dataset.copy()
        ds["amplitude"] /= ds["amplitude"].max()
        return Beam(ds)

    @staticmethod
    def slice_angle(beam: Beam, amin: float, amax: float) -> Beam:
        """
        Fatia o feixe em um intervalo angular específico.

        Args:
            beam (Beam): Feixe original.
            amin (float): Ângulo mínimo (em graus).
            amax (float): Ângulo máximo (em graus).

        Returns:
            Beam: Feixe fatiado contendo apenas o intervalo angular especificado.
        """
        return Beam(beam.dataset.sel(angle=slice(amin, amax)))

    @staticmethod
    def interpolate_angle(beam: Beam, new_angles: npt.NDArray[np.floating]) -> Beam:
        """
        Interpola o feixe em novos ângulos.

        Args:
            beam (Beam): Feixe original.
            new_angles (npt.NDArray[np.floating]): Array com novos valores angulares.

        Returns:
            Beam: Feixe interpolado nos novos ângulos.
        """
        return Beam(beam.dataset.interp(angle=new_angles))

    @staticmethod
    def symmetrize(beam: Beam) -> Beam:
        """
        Simetriza o feixe fazendo a média com sua versão invertida.

        Útil para corrigir assimetrias em padrões de feixe medidos.

        Args:
            beam (Beam): Feixe a ser simetrizado.

        Returns:
            Beam: Feixe simetrizado.
        """
        ds = beam.dataset.copy()
        a = ds["amplitude"]
        ds["amplitude"] = (a + a.isel(angle=slice(None, None, -1))) / 2
        return Beam(ds)
