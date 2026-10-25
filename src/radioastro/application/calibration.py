"""Calibração de posição (raw → temperatura de antena) e baseline espectral.

O console grava espectros em dB; a calibração usa potência linear. A fórmula é
a clássica de troca de posições com duas cargas de referência::

    T_A = (P_sky - P_cold) / (P_hot - P_cold) * (T_hot - T_cold) + T_cold

Assim o pedestal do receptor e a banda passante saem juntos, sobrando apenas a
temperatura de antena (a linha de 21 cm, no caso do Minihorn).

A baseline é o "chão" do espectro: aqui ela é estimada com arPLS (mínimos
quadrados penalizados, Baek et al. 2015), que acompanha a curvatura sem comer
as linhas de emissão.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:  # h5py só entra quando um arquivo é lido
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider


def arpls_baseline(
    values: np.ndarray, lam: float = 1e5, ratio: float = 0.05, max_iter: int = 40
) -> np.ndarray:
    """Baseline por mínimos quadrados penalizados (arPLS, Baek et al. 2015).

    Ajusta uma curva suave por baixo do espectro: o peso de cada canal cai
    quando ele está acima da curva, até sobrar só o pedestal instrumental.
    """
    y = np.asarray(values, dtype=float)
    if y.size < 3 or not np.isfinite(y).any():
        return np.zeros_like(y)

    from scipy.sparse import diags
    from scipy.sparse.linalg import spsolve

    length = y.size
    diff = diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(length - 2, length))
    penalty = lam * (diff.T @ diff)
    weights = np.ones(length)
    baseline = y.copy()

    for _ in range(max_iter):
        matrix = penalty + diags(weights, 0)
        baseline = spsolve(matrix.tocsc(), weights.astype(float) * y)
        residual = y - baseline
        negative = residual[residual < 0]
        if negative.size == 0:
            break
        sigma = np.std(negative)
        if sigma <= 0:
            break
        expoente = np.clip(2.0 * (residual + sigma) / sigma, -50.0, 50.0)
        weights = 1.0 / (1.0 + np.exp(expoente))
        weights[residual < 0] = 1.0
        if np.linalg.norm(residual) / (np.linalg.norm(y) or 1.0) < 1e-3:
            break
    return baseline


def db_para_linear(power_db: np.ndarray) -> np.ndarray:
    """Converte potência em dB para linear (mesma convenção do espectro)."""
    return np.power(10.0, np.asarray(power_db, dtype=float) / 10.0)


def linear_para_db(power_linear: np.ndarray) -> np.ndarray:
    """Converte potência linear em dB preservando NaN e valores não positivos.

    A calibração devolve temperatura de antena em kelvin; o console mostra as
    medidas calibradas em dB (a mesma unidade do espectro cru).
    """
    values = np.asarray(power_linear, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        resultado = 10.0 * np.log10(values)
    resultado[~np.isfinite(values) | (values <= 0)] = np.nan
    return resultado


@dataclass(frozen=True)
class Calibracao:
    """Par de cargas (HOT/COLD) usado para transformar potência em kelvin."""

    frequencies_mhz: np.ndarray
    hot_db: np.ndarray
    cold_db: np.ndarray
    t_hot_k: float = 300.0
    t_cold_k: float = 10.0

    def __post_init__(self) -> None:
        tamanhos = {self.hot_db.size, self.cold_db.size, self.frequencies_mhz.size}
        if len(tamanhos) != 1:
            raise ValueError(
                "HOT, COLD e o eixo de frequência precisam ter o mesmo tamanho "
                f"(recebido {sorted(tamanhos)})"
            )

    @property
    def canais(self) -> int:
        return int(self.frequencies_mhz.size)

    def calibrar(self, power_db: np.ndarray) -> np.ndarray:
        """Temperatura de antena (K) para um espectro em dB.

        Canais sem separação entre HOT e COLD (denominador ~0) viram NaN em vez
        de explodir em valores absurdos.
        """
        power = np.asarray(power_db, dtype=float)
        if power.size != self.canais:
            raise ValueError(
                f"espectro com {power.size} canais; calibração tem {self.canais}"
            )

        sky = db_para_linear(power)
        hot = db_para_linear(self.hot_db)
        cold = db_para_linear(self.cold_db)
        denominador = hot - cold
        span = self.t_hot_k - self.t_cold_k

        with np.errstate(divide="ignore", invalid="ignore"):
            fracao = (sky - cold) / denominador
        resultado = fracao * span + self.t_cold_k
        resultado[~np.isfinite(resultado)] = np.nan
        resultado[np.abs(denominador) < 1e-12] = np.nan
        return resultado


def calibracao_de_arquivos(
    hot_path: str | Path,
    cold_path: str | Path,
    *,
    t_hot_k: float = 300.0,
    t_cold_k: float = 10.0,
    provider: SdhdfProvider | None = None,
) -> Calibracao:
    """Monta a calibração a partir de duas observações gravadas (HOT e COLD)."""
    if provider is None:
        from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider

        provider = SdhdfProvider()

    def espectro(caminho: str | Path) -> tuple[np.ndarray, np.ndarray]:
        dados = provider.carregar(caminho)
        freqs = np.asarray(dados.coords["frequency"].values, dtype=float)
        with np.errstate(invalid="ignore"):
            media = np.nanmedian(np.asarray(dados.values, dtype=float), axis=0)
        return freqs, np.asarray(media, dtype=float)

    freqs_hot, hot = espectro(hot_path)
    freqs_cold, cold = espectro(cold_path)
    if freqs_hot.size != freqs_cold.size:
        raise ValueError(
            "HOT e COLD precisam ter o mesmo número de canais "
            f"({freqs_hot.size} vs {freqs_cold.size})"
        )
    return Calibracao(
        frequencies_mhz=freqs_hot,
        hot_db=hot,
        cold_db=cold,
        t_hot_k=t_hot_k,
        t_cold_k=t_cold_k,
    )


def calibracao_do_arquivo(
    path: str | Path,
    *,
    t_hot_k: float = 300.0,
    t_cold_k: float = 10.0,
    provider: SdhdfProvider | None = None,
) -> Calibracao:
    """Monta a calibração a partir de UM arquivo com blocos HOT e COLD.

    É o caso de quem gravou calibração e astronomy no mesmo HDF: o histórico do
    arquivo diz quais linhas pertencem a cada modo.
    """
    if provider is None:
        from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider

        provider = SdhdfProvider()

    metadados = provider.metadados(path)
    blocos = metadados.get("blocos") or []
    trechos = {
        bloco["modo"]: (int(bloco["inicio"]), int(bloco["fim"]))
        for bloco in blocos
        if bloco.get("modo") in {"HOT", "COLD"}
    }
    if set(trechos) != {"HOT", "COLD"}:
        faltando = {"HOT", "COLD"} - set(trechos)
        raise ValueError(
            f"{Path(path).name}: faltam blocos {'/'.join(sorted(faltando))} no arquivo"
        )

    dados = provider.carregar(path)
    valores = np.asarray(dados.values, dtype=float)
    freqs = np.asarray(dados.coords["frequency"].values, dtype=float)

    def mediana_do_bloco(modo: str) -> np.ndarray:
        inicio, fim = trechos[modo]
        with np.errstate(invalid="ignore"):
            return np.asarray(np.nanmedian(valores[inicio:fim], axis=0), dtype=float)

    return Calibracao(
        frequencies_mhz=freqs,
        hot_db=mediana_do_bloco("HOT"),
        cold_db=mediana_do_bloco("COLD"),
        t_hot_k=t_hot_k,
        t_cold_k=t_cold_k,
    )


def baseline_da_janela_mais_quieta(
    historico: list[tuple[float, np.ndarray]],
    *,
    janela_sec: float = 300.0,
    passo_sec: float = 10.0,
) -> tuple[np.ndarray | None, float]:
    """Baseline arPLS dos ``janela_sec`` mais quietos do histórico.

    "Quieto" é a janela com a menor dispersão entre canais — típico de céu sem
    RFI nem variação de ganho. Devolve a baseline e o início da janela (s).
    """
    if not historico:
        return None, 0.0

    tempos = np.array([instante for instante, _ in historico], dtype=float)
    matriz = np.vstack([espectro for _, espectro in historico])
    if matriz.shape[0] == 1:
        return arpls_baseline(matriz[0]), float(tempos[0])

    duracao = float(tempos[-1] - tempos[0])
    janela = min(float(janela_sec), duracao) if duracao > 0 else 0.0
    passo = max(float(passo_sec), janela / 4.0 or 1.0)

    melhor_inicio = float(tempos[0])
    melhor_dispersao = np.inf
    melhor_baseline: np.ndarray | None = None

    inicio = float(tempos[0])
    while inicio <= float(tempos[-1]):
        selecao = (tempos >= inicio) & (tempos <= inicio + janela)
        if selecao.sum() >= 2:
            bloco = matriz[selecao]
            with np.errstate(invalid="ignore"):
                mediana = np.nanmedian(bloco, axis=0)
                dispersao = float(np.nanstd(mediana - arpls_baseline(mediana)))
            if np.isfinite(dispersao) and dispersao < melhor_dispersao:
                melhor_dispersao = dispersao
                melhor_inicio = inicio
                melhor_baseline = arpls_baseline(mediana)
        if janela <= 0:
            break
        inicio += passo

    if melhor_baseline is None:
        with np.errstate(invalid="ignore"):
            mediana = np.nanmedian(matriz, axis=0)
        melhor_baseline = arpls_baseline(mediana)
        melhor_inicio = float(tempos[0])
    return melhor_baseline, melhor_inicio


def baseline_da_selecao(
    historico: list[tuple[float, np.ndarray]],
    *,
    tempo_min: float,
    tempo_max: float,
    freq_min: float,
    freq_max: float,
    frequencies_mhz: np.ndarray,
) -> np.ndarray | None:
    """Baseline a partir do retângulo escolhido no waterfall (tempo por frequência)."""
    if not historico:
        return None

    freqs = np.asarray(frequencies_mhz, dtype=float)
    canais = (freqs >= min(freq_min, freq_max)) & (freqs <= max(freq_min, freq_max))
    if not canais.any():
        canais = np.ones(freqs.size, dtype=bool)

    linhas = [
        espectro
        for instante, espectro in historico
        if min(tempo_min, tempo_max) <= instante <= max(tempo_min, tempo_max)
    ]
    if not linhas:
        return None

    with np.errstate(invalid="ignore"):
        selecionado = np.vstack(linhas)[:, canais]
        if not np.isfinite(selecionado).any():
            return None
        nivel = float(np.nanmedian(selecionado))
    return np.full(freqs.size, nivel, dtype=float)


def descrever(calibracao: Calibracao | None) -> dict[str, Any]:
    """Resumo curto para a interface (canais, banda e faixa de referência)."""
    if calibracao is None:
        return {"ok": False, "texto": "*Sem calibração carregada.*"}
    freqs = calibracao.frequencies_mhz
    return {
        "ok": True,
        "canais": calibracao.canais,
        "banda_mhz": (float(freqs.min()), float(freqs.max())),
        "t_hot_k": calibracao.t_hot_k,
        "t_cold_k": calibracao.t_cold_k,
        "texto": (
            f"**Calibração:** {calibracao.canais} canais · "
            f"{freqs.min():.2f}–{freqs.max():.2f} MHz · "
            f"T_cold {calibracao.t_cold_k:.0f} K / T_hot {calibracao.t_hot_k:.0f} K"
        ),
    }
