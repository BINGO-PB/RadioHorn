"""Modelos da simulação de observação (feixe, espectro e conversões de unidade)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

TRIPLETO_HI_MHZ = 1420.405751
"""Frequência de repouso da linha de 21 cm do hidrogênio neutro (MHz)."""

VELOCIDADE_DA_LUZ_KM_S = 299_792.458


def velocidade_para_frequencia(velocidade_km_s: np.ndarray) -> np.ndarray:
    """Converte velocidade radial (convenção de rádio) em frequência observada.

    ``f = f0 * (1 - v/c)``: afastamento (v > 0) desloca a linha para baixo.
    """
    return TRIPLETO_HI_MHZ * (
        1.0 - np.asarray(velocidade_km_s, dtype=float) / VELOCIDADE_DA_LUZ_KM_S
    )


def frequencia_para_velocidade(frequencia_mhz: np.ndarray) -> np.ndarray:
    """Converte frequência observada em velocidade radial (convenção de rádio)."""
    frequencias = np.asarray(frequencia_mhz, dtype=float)
    return VELOCIDADE_DA_LUZ_KM_S * (1.0 - frequencias / TRIPLETO_HI_MHZ)


@dataclass(frozen=True)
class FeixeGaussiano:
    """Feixe circular gaussiano definido pela largura a meia potência.

    A resposta a uma separação angular ``theta`` é
    ``exp(-2.7726 * (theta / fwhm)^2)``, que vale 0,5 exatamente em
    ``theta = fwhm / 2``.
    """

    fwhm_deg: float

    def __post_init__(self) -> None:
        if not np.isfinite(self.fwhm_deg) or self.fwhm_deg <= 0:
            raise ValueError("fwhm_deg deve ser positivo")

    @property
    def sigma_deg(self) -> float:
        """Desvio-padrão da gaussiana equivalente."""
        return float(self.fwhm_deg) / (2.0 * np.sqrt(2.0 * np.log(2.0)))

    @property
    def raio_util_deg(self) -> float:
        """Raio que cobre ~99% da resposta (3 sigma)."""
        return 3.0 * self.sigma_deg

    def resposta(self, separacao_deg: np.ndarray) -> np.ndarray:
        """Ganho (0..1) a uma separação angular do centro do feixe."""
        separacao = np.asarray(separacao_deg, dtype=float)
        return np.exp(-0.5 * (separacao / self.sigma_deg) ** 2)

    def em_markdown(self) -> str:
        return f"FWHM {self.fwhm_deg:.1f}° (σ = {self.sigma_deg:.2f}°)"


@dataclass(frozen=True)
class EspectroSimulado:
    """Espectro entregue pela simulação, com a proveniência do apontamento."""

    velocidades_km_s: np.ndarray
    temperatura_k: np.ndarray
    l_deg: float
    b_deg: float
    feixe: FeixeGaussiano
    origem: str = ""
    frequencias_mhz: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        velocidades = np.asarray(self.velocidades_km_s, dtype=float)
        temperaturas = np.asarray(self.temperatura_k, dtype=float)
        object.__setattr__(self, "velocidades_km_s", velocidades)
        object.__setattr__(self, "temperatura_k", temperaturas)
        object.__setattr__(self, "frequencias_mhz", velocidade_para_frequencia(velocidades))

    @property
    def pico_k(self) -> float:
        """Temperatura máxima do espectro (0 quando não há dados)."""
        finitos = self.temperatura_k[np.isfinite(self.temperatura_k)]
        return float(finitos.max()) if finitos.size else 0.0

    @property
    def velocidade_do_pico_km_s(self) -> float:
        """Velocidade (LSR) do canal mais intenso."""
        finitos = np.isfinite(self.temperatura_k)
        if not finitos.any():
            return 0.0
        return float(self.velocidades_km_s[finitos][np.argmax(self.temperatura_k[finitos])])

    def como_dicionario(self) -> dict[str, object]:
        """Payload pronto para o gráfico (frequência e velocidade no mesmo eixo)."""
        return {
            "velocidades_km_s": self.velocidades_km_s,
            "frequencias_mhz": self.frequencias_mhz,
            "temperatura_k": self.temperatura_k,
            "l_deg": self.l_deg,
            "b_deg": self.b_deg,
            "pico_k": self.pico_k,
            "velocidade_do_pico_km_s": self.velocidade_do_pico_km_s,
            "origem": self.origem,
            "fwhm_deg": self.feixe.fwhm_deg,
        }
