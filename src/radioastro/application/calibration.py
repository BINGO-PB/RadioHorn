"""Calibração de posição (raw → temperatura de antena) e baseline espectral.

O console grava espectros em dB; a calibração usa potência linear. A fórmula é
a clássica de troca de posições com duas cargas de referência::

    T_A = (P_sky - P_cold) / (P_hot - P_cold) * (T_hot - T_cold) + T_cold

Assim o pedestal do receptor e a banda passante saem juntos, sobrando apenas a
temperatura de antena (a linha de 21 cm, no caso do Minihorn).

A baseline é o "chão" do espectro. O console usa uma suavização
Savitzky-Golay com rejeição iterativa das linhas (:func:`savgol_baseline`):
uma janela larga acompanha a banda passante (que o arPLS com ``lam`` alto não
acompanhava) e os canais que formam linha/RFI saem do ajuste antes de a curva
ser recalculada. O arPLS continua disponível em :func:`arpls_baseline`.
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
    valido = np.isfinite(y)
    if not valido.all():
        # Canais mascarados (clipping, bordas da banda) não podem entrar no
        # solver esparso: preenche por interpolação e devolve NaN no lugar.
        y = _preencher_finitos(y)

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
    if not valido.all():
        baseline[~valido] = np.nan
    return baseline


def _preencher_finitos(values: np.ndarray) -> np.ndarray:
    """Interpola os canais não finitos mantendo o valor das pontas."""
    y = np.array(values, dtype=float)
    finitos = np.isfinite(y)
    if not finitos.any():
        return y
    indices = np.arange(y.size)
    y[~finitos] = np.interp(indices[~finitos], indices[finitos], y[finitos])
    return y


SAVGOL_MIN_CHANNELS = 32
"""Abaixo disso a suavização não tem escala: a baseline é o próprio espectro."""

SAVGOL_BASELINE_WINDOW_FRACTION = 8
"""A janela padrão é ``tamanho / 8``: larga o bastante para não seguir linhas."""


def _janela_da_baseline(tamanho: int, janela: int | None) -> int:
    """Janela ímpar e válida para o filtro (limitada ao tamanho do espectro)."""
    alvo = int(janela) if janela else max(21, tamanho // SAVGOL_BASELINE_WINDOW_FRACTION)
    if alvo % 2 == 0:
        alvo += 1
    return min(alvo, tamanho if tamanho % 2 else tamanho - 1)


def _sigma_robusto(residuos: np.ndarray) -> float:
    """Desvio-padrão robusto (MAD): uma linha larga não infla a estimativa."""
    if residuos.size == 0:
        return 0.0
    centro = float(np.median(residuos))
    sigma = 1.4826 * float(np.median(np.abs(residuos - centro)))
    return sigma or float(np.std(residuos)) or 0.0


def savgol_baseline(
    values: np.ndarray,
    window: int | None = None,
    polyorder: int = 3,
    iterations: int = 6,
    clip_sigma: float = 3.0,
) -> np.ndarray:
    """Baseline por Savitzky-Golay com rejeição iterativa das linhas.

    A curva é uma suavização Savitzky-Golay de janela larga (um oitavo da
    banda): ela acompanha a banda passante e o pedestal do receptor, que o
    arPLS com penalidade alta deixava "achatados" — o motivo de a linha de
    21 cm aparecer com amplitude errada no espectro integrado.

    Linhas e RFI não entram no ajuste: em cada passo os canais que ficam mais
    de ``clip_sigma`` desvios acima da curva são trocados pelo valor dela e a
    suavização é refeita (o desvio é medido por MAD, então uma linha larga não
    infla o próprio limite). A máscara só cresce, o que garante convergência.

    Args:
        values: Espectro em dB (``nan`` nos canais mascarados pelo clipping).
        window: Janela do filtro em canais (ímpar; padrão ``tamanho / 8``).
        polyorder: Ordem do polinômio local.
        iterations: Passos de rejeição (para quando a máscara estabiliza).
        clip_sigma: Limite, em desvios, para um canal sair do ajuste.

    Returns:
        Baseline do mesmo tamanho da entrada, com ``nan`` onde a entrada era
        ``nan`` (os canais do clipping também ficam fora da curva).
    """
    y = np.asarray(values, dtype=float)
    valido = np.isfinite(y)
    curtos = y.size < SAVGOL_MIN_CHANNELS
    if curtos or not valido.any():
        # Espectro curto (testes, FFT pequena): não há escala para suavizar.
        return np.where(valido, _preencher_finitos(y), np.nan)

    preenchido = _preencher_finitos(y)
    tamanho = preenchido.size
    janela = _janela_da_baseline(tamanho, window)
    if janela <= polyorder:  # sem pontos para o polinômio: devolve a entrada
        return np.where(valido, preenchido, np.nan)

    from scipy.signal import savgol_filter

    baseline = savgol_filter(preenchido, janela, polyorder, mode="interp")
    limite = clip_sigma * _sigma_robusto(preenchido - baseline)
    if limite <= 0:
        return np.where(valido, baseline, np.nan)

    mascarado = np.zeros(tamanho, dtype=bool)
    for _ in range(max(0, int(iterations))):
        novo = mascarado | ((preenchido - baseline) > limite)
        if novo.sum() == mascarado.sum():
            break
        mascarado = novo
        baseline = savgol_filter(
            np.where(mascarado, baseline, preenchido), janela, polyorder, mode="interp"
        )
    return np.where(valido, baseline, np.nan)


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

        Aceita um espectro ``(canais,)`` ou uma matriz ``(tempo, canais)``; no
        segundo caso a calibração é aplicada linha a linha pelo broadcasting do
        último eixo (é o que o waterfall calibrado usa).

        Canais sem separação entre HOT e COLD (denominador ~0) viram NaN em vez
        de explodir em valores absurdos.
        """
        power = np.asarray(power_db, dtype=float)
        if power.shape[-1:] != (self.canais,):
            recebido = power.shape[-1] if power.ndim else 0
            raise ValueError(f"espectro com {recebido} canais; calibração tem {self.canais}")

        sky = db_para_linear(power)
        hot = db_para_linear(self.hot_db)
        cold = db_para_linear(self.cold_db)
        denominador = hot - cold
        span = self.t_hot_k - self.t_cold_k

        with np.errstate(divide="ignore", invalid="ignore"):
            fracao = (sky - cold) / denominador
        resultado = fracao * span + self.t_cold_k
        resultado = np.asarray(resultado, dtype=float)
        resultado[~np.isfinite(resultado)] = np.nan
        # np.where e não indexação booleana: um espectro 2-D seria indexado por
        # linha se a máscara (1-D) fosse usada direto.
        return np.where(np.abs(denominador) < 1e-12, np.nan, resultado)


def calibracao_de_arquivos(
    hot_path: str | Path,
    cold_path: str | Path,
    *,
    t_hot_k: float = 300.0,
    t_cold_k: float = 10.0,
    produto: int = 0,
    provider: SdhdfProvider | None = None,
) -> Calibracao:
    """Monta a calibração a partir de duas observações gravadas (HOT e COLD).

    ``produto`` escolhe o conjunto de dados (eixo 1 de ``astronomy_data/data``)
    quando o arquivo guarda mais de um; arquivos com um único produto usam 0.
    """
    if provider is None:
        from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider

        provider = SdhdfProvider()

    def espectro(caminho: str | Path) -> tuple[np.ndarray, np.ndarray]:
        dados = provider.carregar(caminho, produto=produto)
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
    produto: int = 0,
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

    dados = provider.carregar(path, produto=produto)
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


def baseline_do_minuto_mais_baixo(
    historico: list[tuple[float, np.ndarray]],
    *,
    janela_max_sec: float = 900.0,
    segmento_sec: float = 60.0,
) -> tuple[np.ndarray | None, float]:
    """Baseline do minuto mais baixo dentro de, no máximo, ``janela_max_sec``.

    O botão *Capturar baseline* não pode olhar a observação inteira: ele usa no
    máximo 15 minutos de histórico, divide esse trecho em segmentos de um
    minuto e escolhe o de menor nível mediano (o mais baixo é o que está mais
    livre de RFI e de deriva de ganho). A baseline é a mediana canal a canal
    desse segmento, suavizada por Savitzky-Golay (:func:`savgol_baseline`).

    Args:
        historico: ``(instante_s, espectro_db)`` em ordem cronológica.
        janela_max_sec: Recorte máximo de histórico considerado (15 min).
        segmento_sec: Duração do segmento escolhido (1 min).

    Returns:
        ``(baseline, inicio_do_segmento)``; ``(None, 0.0)`` sem histórico.
    """
    if not historico:
        return None, 0.0

    tempos = np.array([instante for instante, _ in historico], dtype=float)
    matriz = np.vstack([np.asarray(espectro, dtype=float) for _, espectro in historico])
    fim = float(tempos[-1])
    # Recorta o histórico recente antes de procurar o segmento mais baixo.
    recentes = tempos >= fim - float(janela_max_sec)
    tempos, matriz = tempos[recentes], matriz[recentes]
    if matriz.shape[0] == 1:
        return savgol_baseline(matriz[0]), float(tempos[0])

    duracao = float(tempos[-1] - tempos[0])
    segmento = min(float(segmento_sec), duracao) if duracao > 0 else 0.0
    passo = max(segmento / 2.0, 1.0)

    with np.errstate(invalid="ignore"):
        melhor_inicio = float(tempos[0])
        melhor_nivel = np.inf
        melhor_baseline: np.ndarray | None = None
        inicio = float(tempos[0])
        while inicio <= float(tempos[-1]):
            selecao = (tempos >= inicio) & (tempos <= inicio + segmento)
            if selecao.any():
                mediana = np.nanmedian(matriz[selecao], axis=0)
                nivel = float(np.nanmedian(mediana))
                if np.isfinite(nivel) and nivel < melhor_nivel:
                    melhor_nivel = nivel
                    melhor_inicio = inicio
                    melhor_baseline = mediana
            if segmento <= 0:
                break
            inicio += passo

    if melhor_baseline is None:
        with np.errstate(invalid="ignore"):
            melhor_baseline = np.nanmedian(matriz, axis=0)
        melhor_inicio = float(tempos[0])
    return savgol_baseline(melhor_baseline), melhor_inicio


def baseline_da_janela_mais_quieta(
    historico: list[tuple[float, np.ndarray]],
    *,
    janela_sec: float = 300.0,
    passo_sec: float = 10.0,
) -> tuple[np.ndarray | None, float]:
    """Baseline Savitzky-Golay dos ``janela_sec`` mais quietos do histórico.

    "Quieto" é a janela com a menor dispersão entre canais — típico de céu sem
    RFI nem variação de ganho. Devolve a baseline e o início da janela (s).
    """
    if not historico:
        return None, 0.0

    tempos = np.array([instante for instante, _ in historico], dtype=float)
    matriz = np.vstack([espectro for _, espectro in historico])
    if matriz.shape[0] == 1:
        return savgol_baseline(matriz[0]), float(tempos[0])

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
                dispersao = float(np.nanstd(mediana - savgol_baseline(mediana)))
            if np.isfinite(dispersao) and dispersao < melhor_dispersao:
                melhor_dispersao = dispersao
                melhor_inicio = inicio
                melhor_baseline = savgol_baseline(mediana)
        if janela <= 0:
            break
        inicio += passo

    if melhor_baseline is None:
        with np.errstate(invalid="ignore"):
            mediana = np.nanmedian(matriz, axis=0)
        melhor_baseline = savgol_baseline(mediana)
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
