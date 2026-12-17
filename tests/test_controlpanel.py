"""Configuração e painel de controle (sem abrir hardware)."""

from __future__ import annotations

import numpy as np

from radioastro.application.live_data import SpectrumSnapshot
from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.controlpanel import ControlPanel


def test_settings_roundtrip(tmp_path):
    path = tmp_path / "settings.toml"
    save_settings(
        {
            "operator": {"name": "TestOp", "antenna": "TestAnt"},
            "instrument": {
                "frequency_mhz": 1420.4,
                "sample_rate_mhz": 2.4,
                "gain_db": 35,
            },
            "rfstream": {"target": "fake://"},
        },
        path,
    )
    loaded = load_settings(path)
    assert loaded["operator"]["name"] == "TestOp"
    assert loaded["instrument"]["frequency_mhz"] == 1420.4
    assert loaded["rfstream"]["target"] == "fake://"
    # defaults preenchem as seções ausentes
    assert loaded["processing"]["fft_bins"] == 4096


def test_control_panel_widgets_and_save(settings_file):
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.operator_input.value = "Arthur"
        panel.antenna_input.value = "RTLSDR-Mock"
        panel.source_select.value = "Simulação (fake)"
        panel.freq_input.value = 1422.5
        panel.srate_select.value = 3.2
        panel.gain_slider.value = 45
        panel.fft_select.value = 2048
        panel.integ_input.value = 2.5
        panel.calib_select.value = "HOT"
        panel.output_input.value = "run_01"

        panel._on_salvar()

        loaded = load_settings(settings_file)
        assert loaded["operator"]["name"] == "Arthur"
        assert loaded["operator"]["antenna"] == "RTLSDR-Mock"
        assert loaded["instrument"]["frequency_mhz"] == 1422.5
        assert loaded["instrument"]["sample_rate_mhz"] == 3.2
        assert loaded["instrument"]["gain_db"] == 45
        assert loaded["processing"]["fft_bins"] == 2048
        assert loaded["processing"]["integration_time_sec"] == 2.5
        assert loaded["processing"]["calibration_mode"] == "HOT"
        assert loaded["output"]["filename_prefix"] == "run_01"
        assert loaded["rfstream"]["target"] == "fake://"
    finally:
        panel.close()


def test_control_panel_starts_disconnected(settings_file):
    panel = ControlPanel(settings_path=settings_file)
    try:
        assert panel.controller is None
        assert panel.btn_iniciar.disabled is True
        assert panel.btn_parar.disabled is True
    finally:
        panel.close()


def test_source_select_lists_detected_sources(settings_file):
    """A caixa de fontes sempre oferece a simulação e guarda o target certo."""
    from radioastro.infrastructure.adapters.rf_sources import FAKE_SOURCE

    panel = ControlPanel(settings_path=settings_file)
    try:
        assert FAKE_SOURCE.label in panel.source_select.options
        panel.source_select.value = FAKE_SOURCE.label
        assert panel.selected_target() == FAKE_SOURCE.target
    finally:
        panel.close()


def test_detect_rf_sources_starts_with_simulation(monkeypatch):
    from radioastro.infrastructure.adapters import rf_sources

    # A varredura real (rede, UHD, sysfs) é do rfstream: aqui só a tradução.
    monkeypatch.setattr(
        rf_sources,
        "discover_sources",
        lambda config, use_cache=True: [
            rf_sources.DiscoveredSource("Simulation (fake)", "fake://", "fake"),
            rf_sources.DiscoveredSource(
                "USRP B210", "uhd://192.168.10.50", "uhd", host="192.168.10.50"
            ),
        ],
    )
    rf_sources.reset_sources()

    sources = rf_sources.detect_rf_sources(use_cache=False)
    assert sources[0] == rf_sources.FAKE_SOURCE
    # alvos sempre utilizáveis pelo rfstream
    for source in sources:
        assert "://" in source.target


def test_scan_button_delegates_without_blocking(settings_file, monkeypatch):
    """Rede, UHD e SSH são do rfstream e rodam fora da thread da UI."""
    from radioastro.infrastructure.adapters import rf_sources
    from radioastro.interfaces.viewer import controlpanel as controlpanel_module

    chamadas = []
    monkeypatch.setattr(
        controlpanel_module,
        "refresh_sources",
        lambda settings: chamadas.append(settings) or True,
    )

    def bloqueante(*args, **kwargs):
        raise AssertionError("a varredura não pode rodar na thread do clique")

    monkeypatch.setattr(rf_sources, "detect_rf_sources", bloqueante)

    panel = ControlPanel(settings_path=settings_file)
    try:
        panel._on_scan_sources()
        assert chamadas, "o clique deve pedir a varredura ao adaptador"
        # sem sessão não há polling: o botão só é liberado quando o resultado vem
        assert panel.btn_scan.loading is True
    finally:
        panel.close()


def test_sync_sources_applies_the_published_result(settings_file, monkeypatch):
    """Quando a thread publica, o seletor ganha as fontes e o botão é liberado."""
    from radioastro.interfaces.viewer import controlpanel as controlpanel_module

    detectadas = [
        controlpanel_module.RFSource("Simulação (fake)", "fake://", "fake"),
        controlpanel_module.RFSource("USRP B210", "uhd://192.168.10.50", "uhd"),
    ]
    monkeypatch.setattr(controlpanel_module, "cached_sources", lambda: detectadas)
    monkeypatch.setattr(controlpanel_module, "sources_version", lambda: 7)

    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.btn_scan.loading = True
        panel._sync_sources()

        assert panel.btn_scan.loading is False
        assert "USRP B210" in panel.source_select.options
        assert panel._sources_version == 7
    finally:
        panel.close()


def test_sync_sources_gives_up_after_the_deadline(settings_file, monkeypatch):
    """Sem resultado, o polling para e o botão não fica girando para sempre."""
    from radioastro.interfaces.viewer import controlpanel as controlpanel_module

    monkeypatch.setattr(controlpanel_module, "cached_sources", lambda: None)
    parados = []

    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.btn_scan.loading = True
        panel._poll_deadline = 0.0  # já venceu
        panel._stop_source_poll = lambda: parados.append(1)  # type: ignore[method-assign]
        panel._sync_sources()

        assert parados == [1]
    finally:
        panel.close()


def test_sample_rate_options_reach_the_usrp_bandwidth(settings_file):
    """O USRP entrega 25 MS/s; o seletor precisa oferecer isso."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        assert max(panel.srate_select.options) == 25.0
        assert 2.4 in panel.srate_select.options
    finally:
        panel.close()


def test_rtl_sdr_rejects_rates_above_the_dongle_limit(settings_file):
    """RTL-SDR satura em 3,2 MS/s: pedir 25 precisa falhar com mensagem clara."""
    import pytest

    from radioastro.infrastructure.adapters.rf_sources import FAKE_SOURCE, RFSource

    panel = ControlPanel(settings_path=settings_file)
    try:
        panel._sources = [
            FAKE_SOURCE,
            RFSource("RTL-SDR em 10.0.0.2", "tcp://10.0.0.2:50001", "rtlsdr-host"),
        ]
        panel._source_targets = {source.label: source.target for source in panel._sources}
        panel.source_select.options = list(panel._source_targets)
        panel.source_select.value = "RTL-SDR em 10.0.0.2"
        panel.srate_select.value = 25.0

        assert panel.selected_kind() == "rtlsdr-host"
        with pytest.raises(ValueError, match=r"no máximo 3\.2 MS/s"):
            panel.validated_sample_rate()

        # a simulação não tem esse limite
        panel.source_select.value = FAKE_SOURCE.label
        assert panel.validated_sample_rate() == 25.0
    finally:
        panel.close()


def test_usrp_accepts_25_mhz(settings_file):
    from radioastro.infrastructure.adapters.rf_sources import FAKE_SOURCE, RFSource

    panel = ControlPanel(settings_path=settings_file)
    try:
        usrp = RFSource("USRP 192.168.10.50", "uhd://192.168.10.50", "uhd")
        panel._sources = [FAKE_SOURCE, usrp]
        panel._source_targets = {source.label: source.target for source in panel._sources}
        panel.source_select.options = list(panel._source_targets)
        panel.source_select.value = usrp.label
        panel.srate_select.value = 25.0

        assert panel.selected_kind() == "uhd"
        assert panel.validated_sample_rate() == 25.0
    finally:
        panel.close()


def test_integrated_spectrum_uses_full_band_and_time_window(settings_file):
    """O espectro integrado cobre a banda inteira e integra a janela temporal."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        freqs = np.array([1.0, 2.0, 3.0, 4.0], dtype=np.float32)
        panel._fft_bins = freqs.size
        panel._freqs_mhz = freqs
        panel._history.clear()
        panel._history.append((0.0, np.array([10.0, 20.0, 30.0, 40.0], dtype=np.float32)))
        panel._history.append((10.0, np.array([20.0, 40.0, 60.0, 80.0], dtype=np.float32)))

        panel.window_slider.value = 30
        band, power = panel.integrated_spectrum()
        np.testing.assert_allclose(band, [1.0, 2.0, 3.0, 4.0])
        np.testing.assert_allclose(power, [15.0, 30.0, 45.0, 60.0])

        # janela curta: só a última amostra entra na integração
        panel.window_slider.value = 5
        band, power = panel.integrated_spectrum()
        np.testing.assert_allclose(band, [1.0, 2.0, 3.0, 4.0])
        np.testing.assert_allclose(power, [20.0, 40.0, 60.0, 80.0])
    finally:
        panel.close()


def test_waterfall_axis_is_elapsed_seconds(settings_file):
    panel = ControlPanel(settings_path=settings_file)
    try:
        freqs = np.linspace(1419.0, 1421.0, 64, dtype=np.float32)
        panel._on_snapshot(
            SpectrumSnapshot(frequencies_mhz=freqs, power_db=np.zeros(64, dtype=np.float32))
        )
        _, times, matrix = panel.pipe_waterfall.data
        assert times[-1] >= 0.0
        assert np.isnan(matrix[:-1]).all()

        image = panel._plot_waterfall((freqs, times, matrix))
        labels = [dim.label for dim in image.kdims]
        assert labels == ["Frequência (MHz)", "Tempo (s)"]
        assert image.opts.get("plot").kwargs["title"] == "Waterfall"
    finally:
        panel.close()


def test_control_panel_widgets_follow_plan_layout(settings_file):
    """Painel SDR: rótulos, tooltip de integração e barra de banda/tempo."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        assert panel.fft_select.name == "Número de Canais Espectrais"
        assert panel.calib_select.name == "Modo de Observação"
        assert panel.integ_input.description  # tooltip do tempo de integração
        assert not hasattr(panel, "window_select")  # Janela FFT saiu dos parâmetros
        assert not hasattr(panel, "band_slider")  # Banda integrada não tem uso prático
        assert panel.window_slider.name.startswith("Janela de integração")
        assert panel.source_select.name == "Fonte RF"
    finally:
        panel.close()


_OBSERVATION_TOML = """
[operator]
name = "Operadora"
antenna = "Horn 1"

[instrument]
frequency_mhz = 1420.75
sample_rate_mhz = 2.4
gain_db = 40

[processing]
fft_bins = 1024
integration_time_sec = 1.5
window = "blackman"
remove_dc = true
calibration_mode = "COLD"

[rfstream]
target = "uhd://192.168.10.9"

[output]
filename_prefix = "importada"
"""


class _FakeRecorder:
    def __init__(self, path, **kwargs):
        self.path = path
        self.kwargs = kwargs
        self.rows_written = 0

    def open(self):
        pass

    def append(self, *args, **kwargs):
        pass


class _FakeController:
    running = False

    def __init__(self):
        self.configured = None
        self.recorder = None

    def configure(self, **kwargs):
        self.configured = kwargs

    def start(self, recorder):
        self.recorder = recorder

    def close(self):
        pass


def test_load_observation_locks_everything_but_mode(settings_file):
    """TOML carregado preenche os parâmetros e trava tudo menos o modo."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.load_input.value = _OBSERVATION_TOML.encode("utf-8")

        assert panel.operator_input.value == "Operadora"
        assert panel.antenna_input.value == "Horn 1"
        assert panel.selected_target() == "uhd://192.168.10.9"
        assert panel.freq_input.value == 1420.75
        assert panel.srate_select.value == 2.4
        assert panel.gain_slider.value == 40
        assert panel.fft_select.value == 1024
        assert panel.integ_input.value == 1.5
        assert panel.calib_select.value == "COLD"
        assert panel.output_input.value == "importada"

        for widget in (
            panel.source_select,
            panel.btn_scan,
            panel.freq_input,
            panel.srate_select,
            panel.gain_slider,
            panel.fft_select,
            panel.integ_input,
            panel.output_input,
            panel.load_input,
        ):
            assert widget.disabled, (widget, "deveria ficar travado")
        assert not panel.calib_select.disabled
        assert panel.btn_unlock.visible

        panel._on_unlock_observation()
        # a sequência carregada continua valendo (janela/remove_dc), mas edição liberada
        assert panel._loaded_settings is not None
        assert not panel.source_select.disabled
        assert not panel.freq_input.disabled
        assert not panel.btn_unlock.visible
    finally:
        panel.close()


def test_load_configuration_keeps_widgets_editable(settings_file):
    """Com "travar" desligado o TOML preenche e os parâmetros seguem editáveis."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.chk_lock_import.value = False
        panel.load_input.value = _OBSERVATION_TOML.encode("utf-8")

        assert panel.freq_input.value == 1420.75
        assert panel.selected_target() == "uhd://192.168.10.9"
        assert panel.operator_input.value == "Operadora"
        assert not panel.freq_input.disabled
        assert not panel.source_select.disabled
        assert not panel.btn_unlock.visible
        # a configuração carregada passa a ser a base para salvar/observar
        assert panel.settings["rfstream"]["target"] == "uhd://192.168.10.9"
        assert panel.settings["processing"]["window"] == "blackman"
        assert panel._effective_processing()["remove_dc"] is True
    finally:
        panel.close()


def test_unlock_keeps_loaded_processing(settings_file):
    """Após liberar a edição a janela/remove_dc do TOML ainda vão ao rfstream."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.load_input.value = _OBSERVATION_TOML.encode("utf-8")
        panel._on_unlock_observation()
        panel.freq_input.value = 1419.0

        processing = panel._effective_processing()
        assert processing["window"] == "blackman"
        assert processing["remove_dc"] is True

        panel._on_salvar()
        loaded = load_settings(settings_file)
        assert loaded["instrument"]["frequency_mhz"] == 1419.0
        assert loaded["processing"]["window"] == "blackman"
        assert loaded["processing"]["remove_dc"] is True
    finally:
        panel.close()


def test_loaded_observation_reaches_rfstream(settings_file, monkeypatch):
    """Janela/remove_dc do TOML chegam ao configure da aquisição."""
    from radioastro.interfaces.viewer import controlpanel as cp

    monkeypatch.setattr(cp, "_recorder_class", lambda: _FakeRecorder)

    panel = ControlPanel(settings_path=settings_file)
    controller = _FakeController()
    monkeypatch.setattr(panel, "_controller_for_target", lambda: controller)
    try:
        panel.load_input.value = _OBSERVATION_TOML.encode("utf-8")
        panel._on_iniciar()

        assert controller.configured is not None
        assert controller.configured["window"] == "blackman"
        assert controller.configured["remove_dc"] is True
        assert controller.configured["center_frequency_hz"] == 1420.75e6
        assert controller.recorder.kwargs["metadata"]["modo_observacao"] == "COLD"
    finally:
        panel.close()


def test_waterfall_plot_survives_empty_observation(settings_file):
    """Antes da primeira integração o eixo de tempo é degenerado (sem divisão
    por zero no hv.Image)."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        element = panel._plot_waterfall(
            (panel._freqs_mhz, panel._waterfall_times, panel._waterfall)
        )
        assert element.kdims[1].label == "Tempo (s)"
        left, bottom, right, top = element.bounds.lbrt()
        assert top > bottom and right > left
    finally:
        panel.close()


_FULL_CONFIG_TOML = """
[operator]
name = "Raphael"
antenna = "Minihorn-01"

[instrument]
frequency_mhz = 1420.4
sample_rate_mhz = 2.4
gain_db = 30

[processing]
fft_bins = 8192
integration_time_sec = 0.5
window = "hann"
remove_dc = true
calibration_mode = "SKY"

[rfstream]
target = "fake://"
publish_hz = 12.0
history_rows = 500
control_timeout = 4.0

[output]
filename_prefix = "sequencia"
directory = "./observacoes_teste"
"""


def test_loaded_configuration_reaches_rfstream_controller(settings_file):
    """A sequência carregada define como o rfstream é instanciado."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.chk_lock_import.value = False
        panel.load_input.value = _FULL_CONFIG_TOML.encode("utf-8")

        controller = panel._controller_for_target()
        assert controller.config.target == "fake://"
        assert controller.config.publish_hz == 12.0
        assert controller.config.history_rows == 500
        assert controller.config.timeout == 4.0
        assert panel._effective_processing()["fft_bins"] == 8192
    finally:
        if panel.controller is not None:
            panel.controller.close()
        panel.close()


def test_arpls_baseline_acompanha_o_pedestal():
    """O arPLS acha o pedestal sem comer a linha de emissão."""
    from radioastro.interfaces.viewer.controlpanel import arpls_baseline

    x = np.linspace(0.0, 10.0, 512)
    pedestal = -70.0 + 0.5 * np.sin(x)
    linha = 12.0 * np.exp(-((x - 5.0) ** 2) / 0.1)

    baseline = arpls_baseline(pedestal + linha)

    assert abs(np.median(baseline) + 70.0) < 1.0
    no_pico = np.abs(x - 5.0) > 0.5
    assert np.allclose(baseline[no_pico], pedestal[no_pico], atol=1.5)


def test_estatistica_media_ou_mediana_no_espectro_integrado(settings_file):
    """ "Estatística" troca a agregação no tempo e o readout mostra baseline/min/mediana/max."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        freqs = np.array([1.0, 2.0, 3.0], dtype=np.float32)
        panel._fft_bins = freqs.size
        panel._freqs_mhz = freqs
        panel._history.clear()
        panel._history.append((0.0, np.array([10.0, 10.0, 10.0], dtype=np.float32)))
        panel._history.append((10.0, np.array([30.0, 30.0, 30.0], dtype=np.float32)))
        panel.window_slider.value = 30

        _, media = panel.integrated_spectrum()
        np.testing.assert_allclose(media, [20.0, 20.0, 20.0])

        panel.stat_select.value = "Mediana"
        _, mediana = panel.integrated_spectrum()
        np.testing.assert_allclose(mediana, [20.0, 20.0, 20.0])

        # com três amostras a mediana ignora o valor extremo
        panel._history.append((20.0, np.array([100.0, 100.0, 100.0], dtype=np.float32)))
        _, mediana = panel.integrated_spectrum()
        _, media = (
            lambda: (
                panel.stat_select.__setattr__("value", "Média"),
                panel.integrated_spectrum(),
            )[1]
        )()

        np.testing.assert_allclose(mediana, [30.0, 30.0, 30.0])
        assert media[0] > mediana[0]

        stats = panel.spectrum_stats(mediana)
        assert stats["min"] <= stats["median"] <= stats["max"]
        assert "baseline" in panel.stats_pane.object
        assert "mediana" in panel.stats_pane.object
    finally:
        panel.close()


def test_espectro_integrado_desenha_baseline_suavizada_min_max(settings_file):
    """O gráfico do espectro integrado traz baseline, suavizada e limites."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        dados = {
            "freqs": np.array([1.0, 2.0, 3.0]),
            "valores": np.array([10.0, 20.0, 30.0]),
            "baseline_trace": np.array([10.0, 12.0, 11.0]),
            "stats": {"baseline": 10.0, "min": 10.0, "median": 20.0, "max": 30.0},
            "subtraindo": False,
            "unidade": "dB",
            "calibrado": False,
        }
        element = panel._plot_espectro(dados)
        # baseline + suavizada + min + max + métrica
        assert len(element) == 5
        rotulos = [camada.label for camada in element]
        # A métrica padrão do console é a mediana (descarta spikes de RFI).
        assert rotulos == [
            "Baseline",
            "Espectro suavizado",
            "Mínimo",
            "Máximo",
            "Métrica (Mediana)",
        ]
        opcoes = element.opts.get("plot").kwargs
        assert opcoes["show_legend"] is True
        assert opcoes["legend_position"] == "bottom"

        # a métrica carrega o texto da estatística escolhida
        panel.stat_select.value = "Média"
        media = panel._plot_espectro(dados)
        assert media.get(4).label == "Métrica (Média)"

        # valores já subtraídos, com a calibração mostrada em dB (não em kelvin)
        calibrado = {
            **dados,
            "baseline_trace": np.zeros(3),
            "valores": np.array([0.0, 10.0, 20.0]),
            "subtraindo": True,
            "calibrado": True,
        }
        sub = panel._plot_espectro(calibrado)
        curva = sub.get(4)
        np.testing.assert_allclose(curva.dimension_values(1), [0.0, 10.0, 20.0])
        titulo = curva.opts.get("plot").kwargs["title"]
        assert "calibrado (dB)" in titulo
        assert "T_A" not in titulo
    finally:
        panel.close()


def test_calibracao_publica_medidas_em_db(settings_file):
    """Com calibração carregada o espectro vai ao gráfico em dB, não em K."""
    from radioastro.application.calibration import Calibracao

    panel = ControlPanel(settings_path=settings_file)
    try:
        freqs = np.array([1.0, 2.0], dtype=np.float32)
        panel._fft_bins = freqs.size
        panel._freqs_mhz = freqs
        panel._history.clear()
        panel._history.append((0.0, np.array([0.0, 0.0], dtype=np.float32)))
        panel.window_slider.value = 10

        panel._calibracao = Calibracao(
            frequencies_mhz=freqs,
            hot_db=np.zeros(freqs.size),
            cold_db=np.full(freqs.size, -10.0),
        )
        panel.chk_calibrate.disabled = False
        panel.chk_calibrate.value = True
        panel._push_integrated()

        payload = panel.pipe_espectro.data
        assert payload["unidade"] == "dB"
        assert payload["calibrado"] is True
        # 0 dB (T_A = 300 K) -> 10*log10(300) ~= 24.8 dB
        np.testing.assert_allclose(payload["valores"], 10 * np.log10(300.0), rtol=1e-6)
    finally:
        panel.close()


def test_waterfall_alterna_raw_e_calibrado(settings_file):
    """O switch do waterfall troca entre dB cru e calibrado (T_A em dB)."""
    from radioastro.application.calibration import Calibracao

    panel = ControlPanel(settings_path=settings_file)
    try:
        freqs = np.linspace(1419.0, 1421.0, 8, dtype=np.float32)
        panel._fft_bins = freqs.size
        panel._freqs_mhz = freqs
        panel._waterfall = np.full((3, freqs.size), -5.0, dtype=np.float32)
        panel._calibracao = Calibracao(
            frequencies_mhz=freqs,
            hot_db=np.zeros(freqs.size),
            cold_db=np.full(freqs.size, -10.0),
        )
        panel.chk_wf_calibrate.disabled = False
        panel.chk_wf_calibrate.value = True

        calibrado = panel.waterfall_data()
        assert calibrado.shape == panel._waterfall.shape
        assert np.isfinite(calibrado).all()
        assert not np.allclose(calibrado, panel._waterfall)

        imagem = panel._plot_waterfall((freqs, panel._waterfall_times, calibrado))
        assert imagem.opts.get("plot").kwargs["title"] == "Waterfall · calibrado (dB)"

        panel.chk_wf_calibrate.value = False
        np.testing.assert_allclose(panel.waterfall_data(), panel._waterfall)
        cru = panel._plot_waterfall((freqs, panel._waterfall_times, panel.waterfall_data()))
        assert cru.opts.get("plot").kwargs["title"] == "Waterfall"
    finally:
        panel.close()


# -- escala de cor / remoção de DC ------------------------------------------


def test_robust_limits_ignore_an_isolated_dc_spike():
    """Um pico único de LO não pode definir o teto da escala de cor."""
    linha = np.concatenate([np.full(1024, -80.0), [-42.0]])

    low, high = ControlPanel._robust_limits(linha)

    assert high < -70.0  # o pico ficou de fora
    assert low <= -80.0


def test_robust_limits_without_data_is_none():
    assert ControlPanel._robust_limits(np.full((4, 4), np.nan)) is None


def test_waterfall_survives_an_empty_matrix(settings_file):
    """Antes da primeira integração a matriz é só NaN: ``clim`` não aceita None."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        vazio = np.full((10, 64), np.nan, dtype=np.float32)
        freqs = np.linspace(1415.0, 1425.0, 64)
        imagem = panel._plot_waterfall((freqs, np.arange(10.0), vazio))
        assert imagem is not None
    finally:
        panel.close()


def test_remove_dc_switch_follows_the_settings(settings_file, tmp_path):
    from radioastro.interfaces.viewer.config import load_settings, save_settings

    caminho = tmp_path / "settings.toml"
    base = load_settings(settings_file)
    base["processing"]["remove_dc"] = True
    save_settings(base, caminho)

    panel = ControlPanel(settings_path=caminho)
    try:
        assert panel.chk_remove_dc.value is True
        panel.chk_remove_dc.value = False
        panel._on_salvar()
        assert load_settings(caminho)["processing"]["remove_dc"] is False
    finally:
        panel.close()
