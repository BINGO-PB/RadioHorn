"""Calibração de posição e baseline com dados sintéticos (verdade conhecida)."""

from __future__ import annotations

import numpy as np
import pytest

from radioastro.application import calibration as cal
from radioastro.application import synthetic as syn
from radioastro.interfaces.viewer.controlpanel import ControlPanel


def test_arpls_encontra_o_pedestal():
    x = np.linspace(0.0, 10.0, 512)
    pedestal = -70.0 + 0.5 * np.sin(x)
    linha = 12.0 * np.exp(-((x - 5.0) ** 2) / 0.1)

    baseline = cal.arpls_baseline(pedestal + linha)

    assert abs(np.median(baseline) + 70.0) < 1.0
    fora_do_pico = np.abs(x - 5.0) > 0.5
    assert np.allclose(baseline[fora_do_pico], pedestal[fora_do_pico], atol=1.5)


def test_calibracao_recupera_a_temperatura_de_antena(tmp_path):
    """HOT/COLD sintéticos recuperam T_sys e a amplitude da linha."""
    freqs = syn.eixo_de_frequencia(channels=256)
    ceu, verdade = syn.espectro_sintetico(freqs, seed=7, rfi_db=0.0)
    arquivos = syn.gerar_exemplo(tmp_path, channels=256)

    calibracao = cal.calibracao_de_arquivos(arquivos["hot"], arquivos["cold"])
    temperatura = calibracao.calibrar(ceu)

    # fora da linha a temperatura de antena é o próprio T_sys
    longe_da_linha = np.abs(freqs - verdade.linha_mhz) > 0.3
    assert abs(np.nanmedian(temperatura[longe_da_linha]) - verdade.t_sys_k) < 2.0
    # no centro da linha soma-se T_linha
    no_centro = float(np.interp(verdade.linha_mhz, freqs, temperatura))
    assert no_centro == pytest.approx(verdade.t_sys_k + verdade.t_linha_k, abs=1.0)


def test_calibracao_recusa_canais_incompativeis(tmp_path):
    arquivos = syn.gerar_exemplo(tmp_path, channels=128)
    calibracao = cal.calibracao_de_arquivos(arquivos["hot"], arquivos["cold"])

    with pytest.raises(ValueError, match="canais"):
        calibracao.calibrar(np.zeros(64))


def test_baseline_automatica_escolhe_a_janela_mais_quieta():
    """A janela ruidosa não contamina a baseline capturada."""
    pedestal = np.full(8, -60.0)
    historico = []
    for indice in range(60):
        ruido = 3.0 if 30 <= indice < 40 else 0.1  # rajada de RFI no meio
        historico.append((float(indice), pedestal + ruido))

    baseline, inicio = cal.baseline_da_janela_mais_quieta(historico, janela_sec=20.0, passo_sec=5.0)

    assert baseline is not None
    assert np.allclose(baseline, pedestal, atol=0.5)
    assert not (30.0 <= inicio <= 40.0)


def test_baseline_do_minuto_mais_baixo_usa_o_segmento_de_menor_nivel():
    """Capturar baseline: mediana do minuto mais baixo, não da janela toda."""
    pedestal = np.full(8, -60.0)
    historico = []
    for indice in range(300):  # 5 min de observação
        # dois minutos com o céu mais baixo (120-180 s) e o resto mais alto
        nivel = 0.0 if 120 <= indice < 180 else 6.0
        historico.append((float(indice), pedestal + nivel))

    baseline, inicio = cal.baseline_do_minuto_mais_baixo(
        historico, janela_max_sec=900.0, segmento_sec=60.0
    )

    assert baseline is not None
    assert np.allclose(baseline, pedestal, atol=1e-6)
    # a janela escolhida precisa estar sobre o trecho baixo (120-180 s)
    assert 60.0 <= inicio <= 180.0


def test_baseline_do_minuto_mais_baixo_ignora_o_historico_antigo():
    """O recorte de 15 min olha só o passado recente da observação."""
    pedestal = np.full(4, -50.0)
    historico = [(float(indice), pedestal) for indice in range(60)]
    # trecho muito mais baixo, mas antigo demais para entrar no recorte
    historico += [(1000.0 + indice, pedestal - 30.0) for indice in range(60)]
    historico += [(float(2000 + indice), pedestal + 2.0) for indice in range(60)]

    baseline, _inicio = cal.baseline_do_minuto_mais_baixo(
        historico, janela_max_sec=900.0, segmento_sec=60.0
    )

    assert baseline is not None
    assert np.allclose(baseline, pedestal + 2.0)


def test_arpls_convive_com_canais_mascarados():
    """Canal com NaN (clipping) não pode espalhar NaN pela baseline."""
    valores = np.full(64, -40.0)
    valores[10:14] = np.nan

    baseline = cal.arpls_baseline(valores)

    assert np.isnan(baseline[10:14]).all()
    fora = np.ones(64, dtype=bool)
    fora[10:14] = False
    assert np.allclose(baseline[fora], -40.0, atol=1e-6)


def test_baseline_da_selecao_usa_o_retangulo_do_waterfall():
    freqs = np.array([1.0, 2.0, 3.0, 4.0])
    historico = [
        (0.0, np.array([10.0, 10.0, 90.0, 90.0])),
        (5.0, np.array([12.0, 12.0, 90.0, 90.0])),
        (10.0, np.array([90.0, 90.0, 14.0, 14.0])),
    ]

    baseline = cal.baseline_da_selecao(
        historico,
        tempo_min=0.0,
        tempo_max=5.0,
        freq_min=1.0,
        freq_max=2.0,
        frequencies_mhz=freqs,
    )

    assert baseline is not None
    assert np.allclose(baseline, 11.0)


def test_painel_calibra_e_marca_baseline(settings_file, tmp_path, monkeypatch):
    """No painel: carregar HOT/COLD habilita a calibração em dB e a baseline
    vira subtração."""
    panel = ControlPanel(settings_path=settings_file)
    syn.gerar_exemplo(tmp_path, channels=8)
    monkeypatch.setattr(panel, "_output_directory", lambda: tmp_path)
    try:
        panel.calib_select.value = "SKY"
        panel._on_carregar_calibracao()

        assert panel._calibracao is not None
        assert not panel.chk_calibrate.disabled
        assert "Calibração" in panel.calib_pane.object

        freqs = np.asarray(panel._calibracao.frequencies_mhz, dtype=np.float32)
        panel._fft_bins = freqs.size
        panel._freqs_mhz = freqs
        ceu, verdade = syn.espectro_sintetico(freqs, seed=7, rfi_db=0.0)
        panel._history.clear()
        for indice in range(5):
            panel._history.append((float(indice), ceu))

        panel.chk_calibrate.value = True
        panel._push_integrated()
        payload = panel.pipe_espectro.data
        assert payload["unidade"] == "dB"
        assert payload["calibrado"] is True
        longe_da_linha = np.abs(freqs - verdade.linha_mhz) > 0.3
        esperado_db = 10.0 * np.log10(verdade.t_sys_k)
        assert abs(np.nanmedian(payload["valores"][longe_da_linha]) - esperado_db) < 0.5

        # baseline automática passa a ser usada na subtração
        panel._on_capturar_baseline_auto()
        assert panel._baseline is not None
        assert panel.chk_baseline.value is True
        assert "Baseline capturada" in panel.baseline_pane.object

        # modo diferente de SKY desliga a calibração (espectro e waterfall)
        panel.calib_select.value = "HOT"
        assert panel.chk_calibrate.disabled
        assert panel.chk_calibrate.value is False
        assert panel.chk_wf_calibrate.disabled
        assert panel.chk_wf_calibrate.value is False
    finally:
        panel.close()


def test_baseline_manual_usa_a_area_visivel_do_waterfall(settings_file):
    """Zoom/pan no waterfall define a região da baseline manual."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel._fft_bins = 4
        panel._freqs_mhz = np.array([1.0, 2.0, 3.0, 4.0], dtype=np.float32)
        panel._history.clear()
        panel._history.append((0.0, np.array([10.0, 10.0, 90.0, 90.0], dtype=np.float32)))
        panel._history.append((5.0, np.array([12.0, 12.0, 90.0, 90.0], dtype=np.float32)))

        # sem área definida o painel orienta o usuário
        panel._on_capturar_baseline_manual()
        assert "zoom" in panel.baseline_pane.object

        panel.range_stream.event(x_range=(1.0, 2.0), y_range=(0.0, 5.0))
        panel._on_capturar_baseline_manual()

        assert panel._baseline is not None
        assert np.allclose(panel._baseline, 11.0)
        assert "manual" in panel.baseline_pane.object
        assert panel.chk_baseline.value is True
    finally:
        panel.close()


def test_mesmo_hdf_recebe_calibracao_e_astronomy(settings_file, tmp_path):
    """O seletor de HDF anexa aquisições: HOT, COLD e SKY no mesmo arquivo."""
    from radioastro.infrastructure.adapters.sdhdf_adapter import (
        SdhdfProvider,
        SdhdfRecorder,
    )

    syn.gerar_exemplo(tmp_path, channels=8)
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel._output_directory = lambda: tmp_path
        panel._atualizar_arquivos_alvo()

        assert "Novo arquivo (prefixo abaixo)" in panel.target_file_select.options
        existentes = set(panel.target_file_select.options.values()) - {""}
        assert any("sintetico_sky_" in caminho for caminho in existentes)

        # sem seleção: arquivo novo com carimbo de tempo
        panel.target_file_select.value = ""
        panel.output_input.value = "ensaio"
        caminho, anexando = panel._arquivo_da_observacao()
        assert caminho.name.startswith("ensaio_") and not anexando

        # com um HDF escolhido: anexa (resume) ao arquivo existente
        escolhido = next(tmp_path.glob("sintetico_sky_*.hdf"))
        panel.target_file_select.value = str(escolhido)
        caminho, anexando = panel._arquivo_da_observacao()
        assert caminho == escolhido and anexando

        # o mesmo arquivo recebe calibração e astronomy, com os modos no histórico
        multi = tmp_path / "multi.hdf"
        freqs = np.linspace(1419e6, 1421e6, 8)
        for indice, (modo, nivel) in enumerate((("SKY", -60.0), ("COLD", -75.0), ("HOT", -45.0))):
            with SdhdfRecorder(
                multi,
                channels=8,
                center_frequency_hz=1420e6,
                sample_rate_hz=2e6,
                metadata={"modo_observacao": modo, "fonte": "fake://"},
                resume=multi.exists(),
            ) as recorder:
                recorder.append(
                    cal.db_para_linear(np.full((1, 8), nivel)),
                    timestamps=[1000.0 + indice],
                    frequencies_hz=freqs,
                )

        metadados = SdhdfProvider().metadados(multi)
        assert metadados["modos"] == ["SKY", "COLD", "HOT"]
        assert metadados["integracoes"] == 3
    finally:
        panel.close()


def test_calibracao_de_um_unico_arquivo(tmp_path):
    """HOT e COLD no mesmo HDF: o histórico separa os blocos."""
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder

    freqs = syn.eixo_de_frequencia(channels=128)
    multi = tmp_path / "junto.hdf"
    for modo, espectro in (
        ("SKY", syn.espectro_sintetico(freqs, seed=7, rfi_db=0.0)[0]),
        ("COLD", syn.espectro_de_carga(freqs, 10.0)),
        ("HOT", syn.espectro_de_carga(freqs, 300.0)),
    ):
        with SdhdfRecorder(
            multi,
            channels=128,
            center_frequency_hz=1420e6,
            sample_rate_hz=2e6,
            metadata={"modo_observacao": modo, "fonte": "sintetico://"},
            resume=multi.exists(),
        ) as recorder:
            recorder.append(
                cal.db_para_linear(np.vstack([espectro] * 2)),
                timestamps=[1000.0, 1001.0],
                frequencies_hz=freqs * 1e6,
            )

    calibracao = cal.calibracao_do_arquivo(multi)
    temperatura = calibracao.calibrar(syn.espectro_sintetico(freqs, seed=7, rfi_db=0.0)[0])

    longe_da_linha = np.abs(freqs - 1420.4) > 0.3
    assert abs(np.nanmedian(temperatura[longe_da_linha]) - 80.0) < 2.0


def test_calibracao_de_arquivo_sem_os_dois_modos(tmp_path):
    arquivos = syn.gerar_exemplo(tmp_path, channels=32)
    arquivos["hot"].rename(tmp_path / "apagado.hdf")

    with pytest.raises(ValueError, match="HOT"):
        cal.calibracao_do_arquivo(arquivos["cold"])
