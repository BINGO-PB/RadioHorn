"""Faixas de escala compartilhadas pelo console (``application.spectra``)."""

from __future__ import annotations

import numpy as np

from radioastro.application.spectra import limites_do_espectro, suavizar_savitzky


def _espectro_com_linha(*, altura_db: float = 6.0, largura: int = 4) -> np.ndarray:
    """Pedestal de -75 dB com uma linha estreita no centro."""
    base = -75.0 + np.random.default_rng(0).normal(scale=0.3, size=512)
    inicio = 250
    base[inicio : inicio + largura] += altura_db
    return base


def test_linha_estreita_fica_dentro_da_faixa():
    """A linha de 21 cm ocupa poucos canais: o teto não pode cortá-la."""
    valores = _espectro_com_linha(altura_db=6.0)

    limites = limites_do_espectro(valores, suavizada=suavizar_savitzky(valores))

    assert limites is not None
    baixo, alto = limites
    assert alto >= float(np.nanmax(valores))
    assert baixo <= float(np.nanmin(valores))


def test_spike_de_um_canal_nao_achata_a_escala():
    """Um canal 25 dB acima dos vizinhos não pode dominar o eixo vertical."""
    valores = _espectro_com_linha(altura_db=3.0)
    com_rfi = valores.copy()
    com_rfi[100] += 25.0

    limites = limites_do_espectro(com_rfi, suavizada=suavizar_savitzky(com_rfi))

    assert limites is not None
    _, alto = limites
    assert alto < float(np.nanmax(com_rfi))
    # e a linha real continua visível
    assert alto >= float(np.nanmax(valores))


def test_espectro_plano_nao_degenera():
    """Sem variação o eixo precisa de uma faixa mínima para desenhar."""
    limites = limites_do_espectro(np.full(64, -70.0))

    assert limites is not None
    baixo, alto = limites
    assert alto > baixo


def test_sem_dados_finitos_devolve_none():
    assert limites_do_espectro(np.full(32, np.nan)) is None


def test_espectro_curto_nao_quebra():
    """Menos de 5 canais: sem mediana móvel, usa o máximo direto."""
    limites = limites_do_espectro(np.array([-70.0, -60.0, -65.0]))

    assert limites is not None
    baixo, alto = limites
    assert alto >= -60.0
    assert baixo <= -70.0
