"""Utilidades espectrais compartilhadas pelo console e pela análise offline.

O gráfico ao vivo (Controle SDR) e a leitura de observações gravadas (aba
Observações) precisam das mesmas duas coisas: suavizar a métrica sem comer as
linhas e escalar eixos/colormap de forma robusta a picos isolados. Ficam aqui
para não existirem duas versões do mesmo cálculo.
"""

from __future__ import annotations

from typing import Any

import numpy as np

SAVGOL_WINDOW = 31
"""Janela padrão da suavização Savitzky-Golay (canais)."""

SAVGOL_ORDER = 3
"""Ordem do polinômio da suavização."""


def suavizar_savitzky(
    values: np.ndarray,
    janela: int = SAVGOL_WINDOW,
    ordem: int = SAVGOL_ORDER,
) -> np.ndarray:
    """Métrica suavizada por Savitzky-Golay (janela ímpar limitada ao tamanho).

    Espectros curtos (ou com canais não finitos) voltam sem suavização para não
    quebrar o gráfico.
    """
    valores = np.asarray(values, dtype=float)
    if valores.size < 5:
        return valores.copy()
    tamanho = min(int(janela), valores.size)
    if tamanho % 2 == 0:
        tamanho -= 1
    if tamanho <= ordem or not np.isfinite(valores).any():
        return valores.copy()
    from scipy.signal import savgol_filter

    # Canais mascarados (clipping) viram NaN: sem interpolar antes, o filtro
    # espalharia o NaN por toda a curva.
    valido = np.isfinite(valores)
    entrada = valores
    if not valido.all():
        indices = np.arange(valores.size)
        entrada = np.array(valores, dtype=float)
        entrada[~valido] = np.interp(indices[~valido], indices[valido], valores[valido])

    suave = savgol_filter(entrada, tamanho, ordem, mode="interp")
    if not valido.all():
        suave[~valido] = np.nan
    return suave


def limites_robustos(
    values: Any,
    *,
    low_pct: float = 1.0,
    high_pct: float = 99.0,
    pad: float = 0.08,
) -> tuple[float, float] | None:
    """Faixa de cor robusta: ignora NaN e picos isolados.

    Um front end real entrega um pico estreito de LO no centro da banda e uma
    queda suave nas bordas. Escalar pela matriz inteira deixa o pico com toda a
    paleta e o ruído esmagado numa faixa estreita — o que parece um gradiente
    curvo em vez de ruído.

    Args:
        values: Matriz de potências em dB.
        low_pct: Percentil inferior usado como piso.
        high_pct: Percentil superior usado como teto.
        pad: Folga relativa aplicada nas duas pontas.

    Returns:
        ``(baixo, alto)`` ou ``None`` quando não há nenhum valor finito.
    """
    dados = np.asarray(values, dtype=float)
    finitos = dados[np.isfinite(dados)]
    if finitos.size == 0:
        return None
    low, high = np.percentile(finitos, [low_pct, high_pct])
    if high <= low:
        high = low + 1.0
    folga = pad * (high - low)
    return (float(low - folga), float(high + folga))


def _teto_sem_spike_isolado(valores: np.ndarray, limite_db: float) -> float:
    """Máximo do espectro ignorando canais que saltam sozinhos.

    Um canal de RFI estreita pode estar 20 dB acima dos vizinhos e, se entrar no
    teto da escala, achata a banda inteira. A vizinhança vem de uma mediana
    móvel de 5 canais: um salto maior que ``limite_db`` acima dela é tratado
    como canal isolado e descartado, enquanto uma linha com 3 canais ou mais
    passa (o salto medido é pequeno).
    """
    dados = np.asarray(valores, dtype=float)
    finitos = dados[np.isfinite(dados)]
    if finitos.size == 0:
        return float("nan")
    if dados.size < 5:
        return float(finitos.max())

    from scipy.ndimage import median_filter

    valido = np.isfinite(dados)
    if valido.all():
        entrada = dados
    else:
        # NaN não pode entrar no filtro (espalharia por toda a janela).
        indices = np.arange(dados.size)
        entrada = dados.copy()
        entrada[~valido] = np.interp(indices[~valido], indices[valido], dados[valido])
    vizinhanca = median_filter(entrada, size=5, mode="nearest")
    sozinho = valido & ((dados - vizinhanca) > abs(float(limite_db)))
    limpos = dados[~sozinho]
    limpos = limpos[np.isfinite(limpos)]
    return float(limpos.max()) if limpos.size else float(finitos.max())


def limites_do_espectro(
    valores: Any,
    *,
    suavizada: Any | None = None,
    low_pct: float = 0.5,
    pad: float = 0.10,
    spike_db: float = 6.0,
) -> tuple[float, float] | None:
    """Faixa vertical de um espectro **preservando as linhas**.

    Percentis de 1/99 servem para o ``clim`` de uma imagem, mas num espectro a
    linha de 21 cm ocupa menos de 0,5% dos canais: cortar pelos percentis
    decapita justamente o sinal (o pico ficava ~2 dB fora do topo e 4 canais
    sumiam da tela).

    O piso continua robusto (percentil baixo, para a queda de borda não achatar
    a escala) e o teto é o máximo real do espectro **sem** canais que saltam
    sozinhos (ver :func:`_teto_sem_spike_isolado`). A curva suavizada entra como
    reforço para o teto, mas não como fonte única: um Savitzky-Golay de 31
    canais reduzia o pico de uma linha estreita em ~1,7 dB.

    Args:
        valores: Espectro exibido (dB).
        suavizada: Espectro suavizado (opcional).
        low_pct: Percentil do piso.
        pad: Folga relativa aplicada nas duas pontas.
        spike_db: Salto acima da vizinhança que caracteriza um canal isolado.

    Returns:
        ``(baixo, alto)`` ou ``None`` quando não há valor finito.
    """
    dados = np.asarray(valores, dtype=float)
    finitos = dados[np.isfinite(dados)]
    if finitos.size == 0:
        return None
    baixo = float(np.percentile(finitos, low_pct))
    alto = _teto_sem_spike_isolado(dados, spike_db)
    if suavizada is not None:
        suave = np.asarray(suavizada, dtype=float)
        suave = suave[np.isfinite(suave)]
        if suave.size:
            baixo = min(baixo, float(suave.min()))
            alto = max(alto, float(suave.max()))
    if not np.isfinite(baixo) or not np.isfinite(alto):
        return None
    if alto <= baixo:
        alto = baixo + 1.0
    folga = pad * (alto - baixo)
    return (baixo - folga, alto + folga)


def mascara_de_clipping(
    referencia: Any,
    *,
    limite_db: float = 6.0,
) -> np.ndarray:
    """Canais aceitos como banda útil, a partir de uma referência (bandpass).

    O ``clipping`` do console tira do waterfall, do espectro integrado e da
    determinação de baseline os canais que não pertencem à banda: quedas de
    resposta nas bordas, notches e o pico de LO no centro. A referência é o
    bandpass medido no primeiro minuto da observação; um canal entra na máscara
    quando está a menos de ``limite_db`` da mediana dessa referência.

    Args:
        referencia: Espectro de referência em dB (``nan`` é ignorado).
        limite_db: Distância máxima, em dB, em relação à mediana da referência.

    Returns:
        Máscara booleana com os canais aceitos (``True`` = manter).
    """
    valores = np.asarray(referencia, dtype=float)
    finitos = np.isfinite(valores)
    if not finitos.any():
        return np.ones(valores.size, dtype=bool)
    nivel = float(np.nanmedian(valores))
    with np.errstate(invalid="ignore"):
        return np.abs(valores - nivel) <= abs(float(limite_db))
