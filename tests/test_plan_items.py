"""Testes das mudanças do plano: guards, marcas, baseline e configurações."""

from __future__ import annotations

import numpy as np

from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.controlpanel import (
    ControlPanel,
    _faixa_galactica_hi,
    _titulo_esmeralda,
)


def _payload(subtraindo: bool = False) -> dict:
    freqs = np.linspace(1419.0, 1421.0, 32)
    valores = np.linspace(-48.0, -44.0, 32)
    return {
        "freqs": freqs,
        "valores": valores,
        "baseline_trace": np.full(32, -46.0),
        "stats": {"baseline": -46.0, "min": -48.0, "median": -46.0, "max": -44.0},
        "subtraindo": subtraindo,
        "unidade": "dB",
        "calibrado": False,
    }


def test_diretorio_padrao_das_observacoes(settings_file, monkeypatch):
    """Padrão: ``data/observations`` na raiz do projeto, de qualquer cwd."""
    from radioastro.domain.shared.paths import get_observations_dir, get_project_root
    from radioastro.interfaces.viewer.config import DEFAULT_SETTINGS

    monkeypatch.delenv("MINIHORN_OBSERVATIONS_DIR", raising=False)
    esperado = get_project_root() / "data" / "observations"

    assert DEFAULT_SETTINGS["output"]["directory"] == "data/observations"
    assert get_observations_dir() == esperado

    panel = ControlPanel(settings_path=settings_file)
    try:
        assert panel._output_directory() == esperado
        assert str(esperado) in panel.output_dir.object
    finally:
        panel.close()


def test_destino_relativo_e_resolvido_na_raiz_do_projeto(settings_file, tmp_path, monkeypatch):
    """``data/observations`` não depende do diretório em que o serviço subiu."""
    from radioastro.domain.shared.paths import get_project_root

    monkeypatch.delenv("MINIHORN_OBSERVATIONS_DIR", raising=False)
    caminho = tmp_path / "settings.toml"
    base = load_settings(settings_file)
    base["output"]["directory"] = "data/observations"
    save_settings(base, caminho)

    monkeypatch.chdir(tmp_path)  # roda de outro diretório de propósito
    panel = ControlPanel(settings_path=caminho)
    try:
        assert panel._output_directory() == get_project_root() / "data" / "observations"
    finally:
        panel.close()


def test_guards_de_backend_limitam_frequencia_e_taxa(settings_file):
    """Cada backend expõe faixa de sintonia e taxa máxima; fora dela, recusa."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.selected_kind = lambda: "rtlsdr-host"  # type: ignore[method-assign]
        resumo = panel._apply_backend_guards()
        assert "RTL-SDR" in resumo
        assert panel.freq_input.end == 1766.0
        assert max(panel.srate_select.options) <= 3.2
        assert panel.validated_center_frequency() == float(panel.freq_input.value)

        # taxa acima do teto do dongle é rejeitada na hora de iniciar
        panel.srate_select.options = [1.0, 2.0, 5.0]
        panel.srate_select.value = 5.0
        try:
            panel.validated_sample_rate()
        except ValueError as exc:
            assert "RTL-SDR" in str(exc)
        else:  # pragma: no cover - falha explícita se o guard sumir
            raise AssertionError("taxa acima do teto deveria ser recusada")

        # centro fora da faixa do backend também é recusado
        panel.freq_input.start, panel.freq_input.end = 24.0, 1766.0
        panel.freq_input.value = 1900.0
        try:
            panel.validated_center_frequency()
        except ValueError as exc:
            assert "fora da faixa" in str(exc)
        else:  # pragma: no cover
            raise AssertionError("centro fora da faixa deveria ser recusado")
    finally:
        panel.close()


def test_marcas_de_frequencia_entram_e_saem_do_espectro(settings_file):
    """O toggle acrescenta as linhas de GNSS/ADS-B/HI sem quebrar o overlay."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        sem_marcas = panel._plot_espectro(_payload())
        assert len(sem_marcas) == 5

        panel.chk_freq_marks.value = True
        com_marcas = panel._plot_espectro(_payload())
        # 5 camadas da métrica + GNSS L1/L2 + ADS-B + as duas bordas do HI
        assert len(com_marcas) == 10
        # os traços da métrica continuam presentes
        rotulos = [camada.label for camada in com_marcas if camada.label]
        assert "Métrica (Mediana)" in rotulos

        hi_min, hi_max = _faixa_galactica_hi()
        assert 1418.0 < hi_min < hi_max < 1422.0
    finally:
        panel.close()


def test_titulo_esmeralda_quando_a_baseline_e_subtraida(settings_file):
    """Com a baseline subtraída o título muda de texto e ganha o hook verde."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        normal = panel._plot_espectro(_payload())
        assert _titulo_esmeralda not in normal.opts.get("plot").kwargs["hooks"]

        sub = panel._plot_espectro(_payload(subtraindo=True))
        opcoes = sub.opts.get("plot").kwargs
        assert _titulo_esmeralda in opcoes["hooks"]
        assert "baseline subtraída" in opcoes["title"]
    finally:
        panel.close()


def test_capturar_baseline_le_a_janela_do_settings(settings_file, tmp_path):
    """O recorte máximo vem do settings e aparece na dica do botão."""
    caminho = tmp_path / "settings.toml"
    base = load_settings(settings_file)
    base["processing"]["baseline_window_sec"] = 120.0
    save_settings(base, caminho)

    panel = ControlPanel(settings_path=caminho)
    try:
        assert panel._baseline_window_sec == 120.0
        assert panel.btn_baseline_auto.name == "Capturar baseline"
        assert "2 min" in panel.baseline_hint.object
        assert "2 min" in panel.btn_baseline_auto.description
    finally:
        panel.close()


def test_capturar_baseline_limita_a_janela_a_15_minutos(settings_file, tmp_path):
    """Nada de olhar a observação inteira: o recorte para em 15 min."""
    caminho = tmp_path / "settings.toml"
    base = load_settings(settings_file)
    base["processing"]["baseline_window_sec"] = 7200.0
    save_settings(base, caminho)

    panel = ControlPanel(settings_path=caminho)
    try:
        assert panel._baseline_window_sec == 900.0
        assert "15 min" in panel.baseline_hint.object
    finally:
        panel.close()


def test_baseline_automatica_usa_a_janela_configurada(settings_file, monkeypatch):
    """A captura repassa o recorte e o segmento de 1 minuto ao cálculo."""
    from radioastro.interfaces.viewer import controlpanel as modulo

    panel = ControlPanel(settings_path=settings_file)
    try:
        panel._baseline_window_sec = 90.0
        chamadas = {}

        def fake(historico, *, janela_max_sec=900.0, segmento_sec=60.0):
            chamadas["janela"] = janela_max_sec
            chamadas["segmento"] = segmento_sec
            return np.zeros(3), 0.0

        monkeypatch.setattr(modulo, "baseline_do_minuto_mais_baixo", fake)
        panel._on_capturar_baseline_auto()
        assert chamadas["janela"] == 90.0
        assert chamadas["segmento"] == 60.0
    finally:
        panel.close()


def test_configuracao_nomeada_salva_e_recarrega(settings_file, tmp_path, monkeypatch):
    """Salvar com timestamp cria ``nome__data.toml`` e o carregamento reaplica."""
    monkeypatch.setenv("MINIHORN_DATA_DIR", str(tmp_path / "dados"))
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.freq_input.value = 1420.6
        panel.integ_input.value = 2.0
        panel.config_nome.value = "Bancada HI"
        panel._salvar_config_nomeada()

        arquivos = list((tmp_path / "dados" / "configs").glob("bancada-hi__*.toml"))
        assert len(arquivos) == 1
        salvo = load_settings(arquivos[0])
        assert salvo["instrument"]["frequency_mhz"] == 1420.6
        assert salvo["processing"]["integration_time_sec"] == 2.0

        # muda os widgets e recarrega a configuração do disco
        panel.freq_input.value = 1400.0
        panel.integ_input.value = 1.0
        panel._abrir_configuracoes()
        assert panel.config_overlay.css_classes == ["config-overlay"]
        rotulo = next(iter(panel.configs_select.options))
        panel.configs_select.value = rotulo
        panel._carregar_config_nomeada()

        assert panel.freq_input.value == 1420.6
        assert panel.integ_input.value == 2.0

        panel._fechar_configuracoes()
        assert panel.config_overlay.css_classes == ["config-overlay", "config-hidden"]
    finally:
        panel.close()


def test_rotulos_curtos_preservam_os_targets(settings_file):
    """O seletor mostra rótulos curtos, mas o target completo segue à mão."""
    from radioastro.infrastructure.adapters.rf_sources import RFSource

    panel = ControlPanel(settings_path=settings_file)
    try:
        fontes = [
            RFSource("Simulação (fake)", "fake://", "fake"),
            RFSource(
                "RTL-SDR em 192.168.10.2 com um nome bem comprido — rfstreamd",
                "tcp://192.168.10.2:50001",
                "rtlsdr-host",
            ),
        ]
        opcoes, valor = panel._rotulos_das_fontes(fontes, "tcp://192.168.10.2:50001")
        assert "Simulação (fake)" in opcoes
        assert opcoes[valor] == "tcp://192.168.10.2:50001"
        assert all(len(rotulo) <= 32 for rotulo in opcoes)
        assert "—" not in valor
    finally:
        panel.close()


def test_fft_vai_ate_8192_e_aceita_valor_customizado(settings_file):
    """O seletor oferece até 8192 canais e não recusa um FFT do TOML."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        assert max(panel.fft_select.options) >= 8192

        # um TOML antigo pode trazer 8096: entra nas opções em vez de falhar
        panel._apply_loaded_settings({"processing": {"fft_bins": 8096}}, lock=False)

        assert panel.fft_select.value == 8096
        assert 8096 in panel.fft_select.options
    finally:
        panel.close()


def test_conjuntos_curados_seguem_o_backend(settings_file):
    """Cada fonte tem seu conjunto de frequência/banda, aplicado de uma vez."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        presets = panel.presets_do_backend()
        assert presets, "o backend simulado precisa ter conjuntos curados"
        rotulo, preset = next(iter(presets.items()))

        panel.preset_select.value = rotulo

        assert float(panel.freq_input.value) == preset.frequencia_mhz
        assert float(panel.srate_select.value) == preset.taxa_mhz

        # trocar de backend refaz a lista (e o preset atual deixa de valer)
        panel._select_target("uhd://192.168.10.13")
        assert panel.presets_do_backend() != presets
        assert panel.preset_select.value == ""

        # a taxa do conjunto respeita o teto do backend escolhido
        for preset_uhd in panel.presets_do_backend().values():
            assert preset_uhd.taxa_mhz <= panel._backend_limits()[2]
    finally:
        panel.close()


def test_preset_fora_da_faixa_do_backend_e_recusado(settings_file, monkeypatch):
    """Conjunto que pede o que o backend não entrega volta para "Personalizado"."""
    from radioastro.interfaces.viewer import controlpanel as modulo

    fora = modulo.PresetRF("Banda impossível", 1420.4, 50.0)
    monkeypatch.setitem(modulo._PRESETS, "fake", (fora,))

    panel = ControlPanel(settings_path=settings_file)
    try:
        frequencia = float(panel.freq_input.value)
        panel.preset_select.value = fora.rotulo

        assert panel.preset_select.value == ""
        assert float(panel.freq_input.value) == frequencia
    finally:
        panel.close()


def test_seletor_de_conjuntos_se_chama_preset(settings_file):
    """O antigo "Conjunto curado" aparece como "Preset" no painel."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        assert panel.preset_select.name == "Preset"
        assert "Personalizado" in panel.preset_select.options
    finally:
        panel.close()


def test_usrp_oferece_larguras_de_banda_em_metades(settings_file):
    """No USRP a escada é 25 / 12,5 / 10 / 5 …; 2,4 e 15 não fazem sentido."""
    from radioastro.interfaces.viewer.controlpanel import USRP_RATE_OPTIONS_MHZ

    panel = ControlPanel(settings_path=settings_file)
    try:
        panel._select_target("uhd://192.168.10.13")

        assert panel.selected_kind() == "uhd"
        opcoes = list(panel.srate_select.options)
        assert set(USRP_RATE_OPTIONS_MHZ) <= set(opcoes)
        assert 12.5 in opcoes
        assert 25.0 in opcoes
        assert 2.4 not in opcoes
        assert 15.0 not in opcoes

        # o RTL-SDR mantém a própria lista (e o teto de 3,2 MS/s)
        panel._select_target("fake://")
        assert 2.4 in panel.srate_select.options
    finally:
        panel.close()


_OBSERVACAO_USRP_TOML = b"""
[instrument]
frequency_mhz = 1420.0
sample_rate_mhz = 12.5
gain_db = 30

[processing]
fft_bins = 2048
integration_time_sec = 1.0
calibration_mode = "SKY"

[rfstream]
target = "uhd://192.168.10.13"

[output]
filename_prefix = "usrp"
directory = "/tmp/observacoes-usrp"
"""


def test_configuracao_carregada_preenche_o_seletor_de_taxa(settings_file, tmp_path):
    """Taxa fora da lista (12,5 MS/s do USRP) precisa aparecer selecionada.

    O guard do backend refazia as opções sem o valor carregado: o seletor ficava
    sem escolha (campo "vazio") e o usuário não via o parâmetro do TOML.
    """
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.load_input.value = _OBSERVACAO_USRP_TOML

        assert panel.selected_kind() == "uhd"
        assert panel.srate_select.value == 12.5
        assert 12.5 in panel.srate_select.options
        assert panel.freq_input.value == 1420.0
        assert panel.fft_select.value == 2048
    finally:
        panel.close()


def test_configuracao_nomeada_atualiza_destino_e_settings(settings_file, tmp_path, monkeypatch):
    """Carregar uma configuração da suíte troca a base usada pelo painel."""
    monkeypatch.setenv("MINIHORN_DATA_DIR", str(tmp_path / "dados"))
    panel = ControlPanel(settings_path=settings_file)
    try:
        pasta = tmp_path / "destino-novo"
        base = load_settings(settings_file)
        base["output"]["directory"] = str(pasta)
        base["processing"]["clip_enabled"] = True
        base["processing"]["clip_db"] = 3.5
        destino = tmp_path / "dados" / "configs" / "carga__20260101-000000.toml"
        destino.parent.mkdir(parents=True, exist_ok=True)
        save_settings(base, destino)

        panel.configs_select.options = panel._config_entries()
        panel.configs_select.value = next(iter(panel.configs_select.options))
        panel._carregar_config_nomeada()

        assert panel.settings["output"]["directory"] == str(pasta)
        assert "destino-novo" in panel.output_dir.object
        assert panel.chk_clipping.value is True
        assert panel._clip_db == 3.5
    finally:
        panel.close()


def _historico_com_pico(panel: ControlPanel, canais: int = 16) -> None:
    """Histórico sintético: banda plana com um pico de LO fixo no canal 8."""
    panel._fft_bins = canais
    panel._freqs_mhz = np.linspace(1419.0, 1421.0, canais, dtype=np.float32)
    panel._waterfall = np.full((4, canais), np.nan, dtype=np.float32)
    panel._history.clear()
    for instante in range(30):
        espectro = np.full(canais, -50.0)
        espectro[8] = -10.0  # pico estreito e forte, tipo LO
        panel._history.append((float(instante), espectro))
        panel._waterfall[instante % 4] = espectro


def test_clipping_mascara_waterfall_espectro_e_baseline(settings_file):
    """O clipping tira o canal fora do bandpass dos dois gráficos."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        _historico_com_pico(panel)

        sem_clipping = panel.waterfall_data()
        assert np.isfinite(sem_clipping[-1, 8])

        panel.chk_clipping.value = True
        mascara = panel.mascara_ativa()
        assert mascara is not None
        assert not mascara[8]  # o pico sai da banda útil
        assert mascara[0]  # a banda plana continua

        com_clipping = panel.waterfall_data()
        assert np.isnan(com_clipping[..., 8]).all()
        assert np.isfinite(com_clipping[-1, 0])

        # o espectro integrado também perde o canal, e a baseline não o usa
        _freqs, power = panel.integrated_spectrum()
        filtrado = panel._com_clipping(power)
        assert np.isnan(filtrado[8])
        assert np.isfinite(filtrado[0])

        # com o clipping desligado nada é mascarado
        panel.chk_clipping.value = False
        assert np.isfinite(panel.waterfall_data()[..., 8]).any()
    finally:
        panel.close()


def test_clipping_le_o_limite_do_settings(settings_file, tmp_path):
    """O limite em dB vem do settings e pode ser ajustado no painel."""
    caminho = tmp_path / "settings.toml"
    base = load_settings(settings_file)
    base["processing"]["clip_db"] = 2.0
    base["processing"]["clip_enabled"] = True
    save_settings(base, caminho)

    panel = ControlPanel(settings_path=caminho)
    try:
        assert panel._clip_db == 2.0
        assert panel.chk_clipping.value is True

        panel.clip_input.value = 4.0
        assert panel._clip_db == 4.0
    finally:
        panel.close()


def test_status_da_observacao_nao_perde_a_mensagem(settings_file):
    """O cartão mistura mensagem, arquivo em gravação e estado atual."""
    panel = ControlPanel(settings_path=settings_file)
    try:

        class _Gravador:
            path = "/tmp/obs_123.hdf"
            rows_written = 42
            channels = 4096
            center_frequency_hz = 1420.4e6
            sample_rate_hz = 2.4e6
            metadata = {"modo_observacao": "SKY"}  # noqa: RUF012
            compression = "gzip"
            utc_start = None

        panel._recorder = _Gravador()
        panel._obs_mensagem = "**Observação iniciada** (gravando `obs_123.hdf`)."
        panel._refresh_status()

        texto = panel.obs_status.object
        assert "Observação iniciada" in texto
        assert "obs_123.hdf" in texto
        assert "42 integrações" in texto
        # o status do control plane ganha marca de hora (prova de que é vivo)
        assert "atualizado" in panel.hardware_status.object
        # a aba Tempo Real mostra o mesmo estado em uma linha
        assert "obs_123.hdf" in panel.rt_status.object
    finally:
        panel._recorder = None
        panel.close()


def _figura_do_espectro(model):
    """Figura Bokeh do espectro integrado dentro da árvore do layout."""
    from bokeh.models import Plot

    if isinstance(model, Plot) and str(model.title.text).startswith("Espectro Integrado"):
        return model
    for attr in ("children", "objects", "center"):
        filhos = getattr(model, attr, None)
        if isinstance(filhos, list):
            for filho in filhos:
                achado = _figura_do_espectro(filho)
                if achado is not None:
                    return achado
    return None


def _payload_com_escala(valores: float, autoescala: bool) -> dict:
    dados = _payload()
    dados["valores"] = np.full(dados["freqs"].size, valores)
    dados["baseline_trace"] = np.full(dados["freqs"].size, valores)
    dados["stats"] = {
        "baseline": valores,
        "min": valores,
        "median": valores,
        "max": valores,
    }
    dados["autoescala"] = autoescala
    return dados


def test_autoescala_e_um_evento_e_nao_um_estado(settings_file):
    """Só o envio que pede reenquadramento reescala; o streaming não."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel._history.append((0.0, np.full(panel._fft_bins, -50.0)))

        # primeiro envio: escala automática (início da medida)
        panel._push_integrated()
        assert panel.pipe_espectro.data["autoescala"] is True

        # integrações seguintes não mexem na escala
        panel._push_integrated()
        assert panel.pipe_espectro.data["autoescala"] is False

        # clicar num toggle volta a enquadrar uma vez
        panel.chk_baseline.value = True
        assert panel.pipe_espectro.data["autoescala"] is True
        panel._push_integrated()
        assert panel.pipe_espectro.data["autoescala"] is False
    finally:
        panel.close()


def test_plot_do_espectro_respeita_a_autoescala(settings_file):
    """Com ``autoescala=False`` nenhuma faixa é pedida; com ``True``, uma só."""
    panel = ControlPanel(settings_path=settings_file)
    try:
        sem_auto = panel._plot_espectro(_payload_com_escala(-20.0, autoescala=False))
        assert panel._ranges_pedidas is None
        # o "reset" do Bokeh saiu: ele voltava para o range do primeiro quadro
        assert "reset" not in sem_auto.opts.get("plot").kwargs["tools"]

        panel._plot_espectro(_payload_com_escala(-50.0, autoescala=True))
        assert panel._ranges_pedidas is not None
        (_x0, _x1), (y0, y1) = panel._ranges_pedidas
        assert y0 < -50.0 < y1
    finally:
        panel.close()


def test_hook_de_autoescala_aplica_e_consome_o_pedido(settings_file):
    """O hook reenquadra uma vez e não mexe mais no range."""

    class _Eixo:
        start = 0.0
        end = 1.0

    class _Estado:
        x_range = _Eixo()
        y_range = _Eixo()

    class _Plot:
        state = _Estado()

    panel = ControlPanel(settings_path=settings_file)
    try:
        plot = _Plot()
        plot.state.x_range.start, plot.state.x_range.end = 1419.5, 1420.5
        plot.state.y_range.start, plot.state.y_range.end = -60.0, -40.0

        # sem pedido pendente o hook não toca nos eixos
        panel._ranges_pedidas = None
        panel._hook_autoescala(plot, None)
        assert (plot.state.y_range.start, plot.state.y_range.end) == (-60.0, -40.0)

        panel._ranges_pedidas = ((1419.0, 1421.0), (-51.0, -49.0))
        panel._hook_autoescala(plot, None)
        assert (plot.state.x_range.start, plot.state.x_range.end) == (1419.0, 1421.0)
        assert (plot.state.y_range.start, plot.state.y_range.end) == (-51.0, -49.0)
        # consumido: o frame seguinte preserva o que acabou de ser aplicado
        assert panel._ranges_pedidas is None
        plot.state.y_range.start, plot.state.y_range.end = -30.0, -10.0
        panel._hook_autoescala(plot, None)
        assert (plot.state.y_range.start, plot.state.y_range.end) == (-30.0, -10.0)
    finally:
        panel.close()


def test_zoom_do_espectro_sobrevive_as_integracoes(settings_file):
    """Depois do primeiro desenho, zoom/pan não são desfeitos pelas atualizações."""
    import panel as pn
    from bokeh.document import Document

    panel = ControlPanel(settings_path=settings_file)
    try:
        root = pn.panel(pn.Column(panel.get_realtime_layout())).get_root(Document())
        figura = _figura_do_espectro(root)
        assert figura is not None, "figura do espectro integrado não encontrada"

        panel.pipe_espectro.send(_payload_com_escala(-50.0, autoescala=True))
        assert figura.y_range.start < -50.0 < figura.y_range.end

        # o usuário aproxima a escala no trecho de interesse
        figura.y_range.start, figura.y_range.end = -60.0, -40.0

        # novas integrações: a escala fica como o usuário deixou
        panel.pipe_espectro.send(_payload_com_escala(-20.0, autoescala=False))
        assert (figura.y_range.start, figura.y_range.end) == (-60.0, -40.0)

        # e o botão Autoescala devolve a enquadramento nos dados atuais
        panel._history.clear()
        panel._history.append((0.0, np.full(panel._fft_bins, -20.0)))
        panel._on_autoescala()
        assert figura.y_range.start < -20.0 < figura.y_range.end
    finally:
        panel.close()
