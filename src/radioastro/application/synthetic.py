"""Observações sintéticas para exercitar calibração e baseline sem hardware.

O gerador reproduz o caminho físico do receptor: banda passante suave
multiplicando ``(T_sys + sinal)``, ruído radiométrico e, opcionalmente, uma
linha de 21 cm e um spike de RFI. Como a verdade é conhecida, os testes (e o
exemplo de demonstração) podem comparar o que o pipeline recupera.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from radioastro.application.calibration import db_para_linear


@dataclass(frozen=True)
class VerdadeSintetica:
    """Parâmetros usados para gerar o espectro (o "gabarito" do exemplo)."""

    t_sys_k: float
    t_linha_k: float
    linha_mhz: float
    largura_mhz: float
    rfi_mhz: float
    rfi_db: float


def banda_passante(frequencies_mhz: np.ndarray, ondulacao_db: float = 1.5) -> np.ndarray:
    """Banda passante suave (ganho relativo, 1.0 no centro)."""
    freqs = np.asarray(frequencies_mhz, dtype=float)
    if freqs.size < 2 or freqs.max() == freqs.min():
        return np.ones_like(freqs)
    normalizado = (freqs - freqs.mean()) / (freqs.max() - freqs.min())
    ondulacao = ondulacao_db * np.cos(np.pi * normalizado)
    return db_para_linear(ondulacao - ondulacao_db)


def espectro_sintetico(
    frequencies_mhz: np.ndarray,
    *,
    t_sys_k: float = 80.0,
    t_linha_k: float = 2.0,
    linha_mhz: float = 1420.4,
    largura_mhz: float = 0.05,
    rfi_mhz: float = 1419.3,
    rfi_db: float = 8.0,
    ruido_db: float = 0.05,
    ondulacao_db: float = 1.5,
    seed: int = 7,
) -> tuple[np.ndarray, VerdadeSintetica]:
    """Espectro em dB com banda passante, linha de HI e (opcional) RFI."""
    freqs = np.asarray(frequencies_mhz, dtype=float)
    gerador = np.random.default_rng(seed)

    linha = t_linha_k * np.exp(-0.5 * ((freqs - linha_mhz) / largura_mhz) ** 2)
    potencia = banda_passante(freqs, ondulacao_db) * (t_sys_k + linha)
    potencia = potencia + gerador.normal(scale=ruido_db * t_sys_k / 10.0, size=freqs.size)

    if rfi_db:
        potencia = potencia * db_para_linear(
            rfi_db * np.exp(-0.5 * ((freqs - rfi_mhz) / 0.02) ** 2)
        )

    power_db = 10.0 * np.log10(np.clip(potencia, 1e-6, None))
    verdade = VerdadeSintetica(
        t_sys_k=t_sys_k,
        t_linha_k=t_linha_k,
        linha_mhz=linha_mhz,
        largura_mhz=largura_mhz,
        rfi_mhz=rfi_mhz,
        rfi_db=rfi_db,
    )
    return power_db.astype(np.float32), verdade


def espectro_de_carga(
    frequencies_mhz: np.ndarray,
    temperatura_k: float,
    *,
    seed: int = 11,
    ondulacao_db: float = 1.5,
) -> np.ndarray:
    """Espectro de uma carga de referência (HOT/COLD) em dB."""
    freqs = np.asarray(frequencies_mhz, dtype=float)
    gerador = np.random.default_rng(seed)
    potencia = banda_passante(freqs, ondulacao_db) * temperatura_k
    potencia = potencia + gerador.normal(scale=temperatura_k * 0.002, size=freqs.size)
    return (10.0 * np.log10(np.clip(potencia, 1e-6, None))).astype(np.float32)


def eixo_de_frequencia(
    *, center_mhz: float = 1420.0, rate_mhz: float = 2.0, channels: int = 256
) -> np.ndarray:
    return np.linspace(
        center_mhz - rate_mhz / 2, center_mhz + rate_mhz / 2, channels, dtype=np.float32
    )


def gravar_observacao(
    path: str | Path,
    *,
    mode: str,
    frequencies_mhz: np.ndarray,
    spectra: np.ndarray,
    integration_sec: float = 1.0,
    fonte: str = "sintetico://",
    operator: str = "demo",
) -> Path:
    """Grava uma observação SDHDF a partir de espectros já gerados (em dB).

    O SDHDF guarda potência linear (a unidade que o rfstream entrega); os
    espectros sintéticos nascem em dB e são convertidos aqui, para que a leitura
    de volta devolva exatamente os dB de entrada.
    """
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder

    caminho = Path(path)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    freqs = np.asarray(frequencies_mhz, dtype=float)
    dados = db_para_linear(np.atleast_2d(np.asarray(spectra, dtype=np.float32)))
    agora = time.time()

    with SdhdfRecorder(
        caminho,
        channels=freqs.size,
        center_frequency_hz=float(freqs.mean()) * 1e6,
        sample_rate_hz=float(freqs.max() - freqs.min()) * 1e6,
        metadata={
            "operador": operator,
            "antena": "Sintetica",
            "modo_observacao": mode,
            "tempo_integracao_sec": integration_sec,
            "fonte": fonte,
        },
    ) as recorder:
        recorder.append(
            dados,
            timestamps=[agora + i * integration_sec for i in range(dados.shape[0])],
            frequencies_hz=freqs * 1e6,
        )
    return caminho


def gerar_exemplo(
    diretorio: str | Path,
    *,
    channels: int = 256,
    t_cold_k: float = 10.0,
    t_hot_k: float = 300.0,
    seed: int = 7,
) -> dict[str, Path]:
    """Cria HOT, COLD e SKY sintéticos — a base do exemplo de calibração."""
    pasta = Path(diretorio).expanduser()
    pasta.mkdir(parents=True, exist_ok=True)
    freqs = eixo_de_frequencia(channels=channels)
    agora = time.strftime("%Y%m%d_%H%M%S")

    quente = np.vstack([espectro_de_carga(freqs, t_hot_k, seed=seed + 1) for _ in range(3)])
    frio = np.vstack([espectro_de_carga(freqs, t_cold_k, seed=seed + 2) for _ in range(3)])
    ceu, _ = espectro_sintetico(freqs, seed=seed)
    ceu_bloco = np.vstack([ceu for _ in range(3)])

    caminhos = {
        "hot": gravar_observacao(
            pasta / f"sintetico_hot_{agora}.hdf",
            mode="HOT",
            frequencies_mhz=freqs,
            spectra=quente,
        ),
        "cold": gravar_observacao(
            pasta / f"sintetico_cold_{agora}.hdf",
            mode="COLD",
            frequencies_mhz=freqs,
            spectra=frio,
        ),
        "sky": gravar_observacao(
            pasta / f"sintetico_sky_{agora}.hdf",
            mode="SKY",
            frequencies_mhz=freqs,
            spectra=ceu_bloco,
        ),
    }
    return caminhos
