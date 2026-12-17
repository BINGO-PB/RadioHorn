"""Porta do catálogo de hidrogênio neutro usado pela simulação."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np

from radioastro.domain.simulation.models import FeixeGaussiano


@runtime_checkable
class CuboHI(Protocol):
    """Cubo espectral de HI (posição x posição x velocidade).

    Qualquer implementação — o levantamento LAB em FITS ou um cubo sintético de
    teste — serve para a simulação, desde que devolva o espectro já suavizado
    pelo feixe da antena.
    """

    @property
    def resolucao_deg(self) -> float:
        """Tamanho do pixel do cubo em graus (menor eixo celeste)."""
        ...

    def espectro(
        self,
        *,
        l_deg: float,
        b_deg: float,
        feixe: FeixeGaussiano,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Espectro convoluído com o feixe no ponto galáctico ``(l, b)``.

        Returns:
            ``(velocidades_km_s, temperatura_k)`` com o mesmo número de canais
            do cubo. ``NaN`` marca canais sem dado.
        """
        ...
