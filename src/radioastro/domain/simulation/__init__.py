"""Simulações de observação: o que a antena veria num dado apontamento.

O modelo de antena é um feixe gaussiano circular com FWHM configurável, e a
primeira fonte simulada é o hidrogênio neutro galáctico (levantamento LAB).
"""

from radioastro.domain.simulation.models import (
    TRIPLETO_HI_MHZ,
    EspectroSimulado,
    FeixeGaussiano,
)
from radioastro.domain.simulation.ports import CuboHI

__all__ = ["TRIPLETO_HI_MHZ", "CuboHI", "EspectroSimulado", "FeixeGaussiano"]
