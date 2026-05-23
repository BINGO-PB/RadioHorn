# src/minihorn/domain/skymap/mask.py
"""
Módulo: src/minihorn/domain/data/maps/mask.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

import numpy as np


class SkyMask:
    """
    Domain Service para aplicação de máscaras HEALPix.
    """

    @staticmethod
    def apply(map_data: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """
        Aplica máscara aos dados do mapa.

        Args:
            map_data: Dados do mapa (array NumPy).
            mask: Máscara a aplicar (array NumPy com mesma shape).

        Returns:
            Mapa com máscara aplicada.

        Raises:
            TypeError: Se map_data ou mask não forem numpy.ndarray.
            ValueError: Se shape de map_data e mask forem diferentes.

        Exemplo:
            >>> import numpy as np
            >>> map_data = np.ones(12)
            >>> mask = np.array([1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0])
            >>> result = SkyMask.apply(map_data, mask)
            >>> result.sum()
            8.0
        """
        if not isinstance(map_data, np.ndarray):
            msg = "Mapa deve ser numpy.ndarray"
            raise TypeError(msg)

        if not isinstance(mask, np.ndarray):
            msg = "Máscara deve ser numpy.ndarray"
            raise TypeError(msg)

        if map_data.shape != mask.shape:
            msg = "Mapa e máscara devem ter o mesmo shape"
            raise ValueError(msg)

        return map_data * mask
