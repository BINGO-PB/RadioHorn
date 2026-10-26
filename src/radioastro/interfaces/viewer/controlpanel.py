"""Painel de Controle: plano de controle rfstream + gravação SDHDF.

A interface não simula mais nada por conta própria: todo dado exibido ou
gravado vem do ``RFStreamController``, que fala com o ``RFClient`` do rfstream
(``fake://`` por padrão, ``uhd://`` ou um host com ``rfstreamd``).
"""

from __future__ import annotations

import time
import tomllib
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import holoviews as hv
import numpy as np
import panel as pn
from holoviews.streams import Pipe

from radioastro.application.calibration import (
    Calibracao,
    arpls_baseline,
    baseline_da_janela_mais_quieta,
    baseline_da_selecao,
    calibracao_de_arquivos,
    calibracao_do_arquivo,
    descrever,
    linear_para_db,
)
from radioastro.application.live_data import LiveDataHub, SpectrumSnapshot
from radioastro.domain.shared.paths import get_observations_dir
from radioastro.infrastructure.adapters.rf_sources import (
    RFSource,
    cached_sources,
    refresh_sources,
    source_options,
    source_value,
    sources_version,
)
from radioastro.infrastructure.adapters.rfstream_adapter import (
    RFStreamConfig,
    RFStreamController,
    RFStreamError,
)
from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

if TYPE_CHECKING:  # evita carregar h5py na abertura do console
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder

pn.extension(notifications=True)
hv.extension("bokeh")


def _recorder_class():
    """Classe de gravação SDHDF, importada só quando a observação começa."""
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder

    return SdhdfRecorder


_WATERFALL_ROWS = 100

# Quanto tempo o botão de varredura espera o rfstream publicar um resultado
# antes de parar o polling: uma rede muda não pode deixar o botão girando.
SOURCE_SCAN_TIMEOUT_S = 120.0

# Taxas oferecidas no seletor. O RTL-SDR satura em 3,2 MS/s; o USRP (B210)
# chega a 25 MS/s, então a lista vai até lá e a taxa é validada na fonte
# escolhida ao iniciar a observação.
SAMPLE_RATE_OPTIONS_MHZ = (1.0, 2.0, 2.4, 3.2, 5.0, 10.0, 15.0, 20.0, 25.0)

RTL_SDR_MAX_RATE_MHZ = 3.2
"""Teto prático do R820T2; acima disso o dongle perde amostras."""

# kdims únicos por gráfico: o HoloViews compartilha ranges entre plots do mesmo
# documento quando as dimensões têm o mesmo nome, o que deixava o espectro
# integrado fora da escala do waterfall/dashboard.
_SPECTRUM_KDIMS = [hv.Dimension("freq_integrada_mhz", label="Frequência (MHz)")]
_SPECTRUM_VDIMS = [hv.Dimension("potencia_integrada_db", label="Potência (dB)")]
_WATERFALL_KDIMS = [
    hv.Dimension("freq_waterfall_mhz", label="Frequência (MHz)"),
    hv.Dimension("tempo_waterfall_s", label="Tempo (s)"),
]
_WATERFALL_VDIMS = [hv.Dimension("potencia_waterfall_db", label="Potência (dB)")]
_PLOT_TOOLS = ["hover", "save", "pan", "wheel_zoom", "reset"]


# Quantas espectros ficam retidos para a integração por janela de tempo.
_HISTORY_LIMIT = 4000
_DEFAULT_INTEGRATION_WINDOW_S = 10
# Janela (canais) da suavização Savitzky-Golay sobre a métrica integrada.
_SAVGOL_WINDOW = 31
_SAVGOL_ORDER = 3


def suavizar_savitzky(values: np.ndarray) -> np.ndarray:
    """Métrica suavizada por Savitzky-Golay (janela ímpar limitada ao tamanho).

    Espectros curtos (ou com canais não finitos) voltam sem suavização para não
    quebrar o gráfico ao vivo.
    """
    valores = np.asarray(values, dtype=float)
    if valores.size < 5:
        return valores.copy()
    janela = min(_SAVGOL_WINDOW, valores.size)
    if janela % 2 == 0:
        janela -= 1
    if janela <= _SAVGOL_ORDER or not np.isfinite(valores).any():
        return valores.copy()
    from scipy.signal import savgol_filter

    return savgol_filter(valores, janela, _SAVGOL_ORDER, mode="interp")


class ControlPanel:
    """Aquisição RF: configuração, start/stop e monitoramento."""

    def __init__(
        self,
        hub: LiveDataHub | None = None,
        settings_path: str | Path | None = None,
    ) -> None:
        self.hub = hub or LiveDataHub()
        self._settings_path = settings_path
        self.settings = load_settings(settings_path)

        op = self.settings.get("operator", {})
        inst = self.settings.get("instrument", {})
        proc = self.settings.get("processing", {})
        rf = self.settings.get("rfstream", {})
        out = self.settings.get("output", {})

        self._fft_bins = int(proc.get("fft_bins", 4096))
        self._freqs_mhz = self._frequency_axis(
            float(inst.get("frequency_mhz", 1420.0)),
            float(inst.get("sample_rate_mhz", 2.0)),
        )
        self._waterfall = np.full((_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32)

        self._waterfall_times = np.zeros(_WATERFALL_ROWS, dtype=np.float32)
        self._history: deque[tuple[float, np.ndarray]] = deque(maxlen=_HISTORY_LIMIT)
        self._elapsed_origin = time.monotonic()

        self.pipe_espectro = Pipe(
            data={
                "freqs": self._freqs_mhz,
                "valores": np.zeros(self._fft_bins),
                "stats": {"baseline": 0.0, "min": 0.0, "median": 0.0, "max": 0.0},
                "subtraindo": False,
                "unidade": "dB",
                "calibrado": False,
            }
        )
        self.pipe_waterfall = Pipe(data=(self._freqs_mhz, self._waterfall_times, self._waterfall))

        # -- widgets ------------------------------------------------------
        self.operator_input = pn.widgets.TextInput(
            name="Operador", value=str(op.get("name", "Raphael"))
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena / Receptor", value=str(op.get("antenna", "Minihorn-01"))
        )
        configured_target = str(rf.get("target", "fake://"))
        # A varredura de rede é do rfstream e roda em segundo plano: abrir o
        # console nunca espera por ela. O que já estiver em cache entra agora.
        self._sources: list[RFSource] = cached_sources() or []
        self._source_targets = source_options(self._sources, configured_target)
        self.source_select = pn.widgets.Select(
            name="Fonte RF",
            options=list(self._source_targets),
            value=source_value(self._sources, configured_target),
            description=(
                "Detectadas pelo rfstream: simulação, USRP e RTL-SDR "
                "(local ou num host com rfstreamd)."
            ),
        )
        self.btn_scan = pn.widgets.Button(
            name="",
            icon="refresh",
            width=44,
            button_type="light",
            description="Procurar hardware novamente (rfstream).",
        )
        self.btn_scan.on_click(self._on_scan_sources)
        self._sources_version = sources_version()
        self._sources_callback = None
        self._poll_deadline = 0.0
        if pn.state.curdoc is not None:
            pn.state.onload(self._start_source_scan)
        # Sem sessão (testes/notebook) nada é disparado: a varredura só roda ao
        # clicar na atualização, para que importar o console nunca toque a rede.
        self.freq_input = pn.widgets.FloatInput(
            name="Frequência Central (MHz)",
            value=float(inst.get("frequency_mhz", 1420.0)),
            step=0.1,
            start=100.0,
            end=2000.0,
        )
        self.srate_select = pn.widgets.Select(
            name="Taxa de Amostragem (MHz)",
            options=list(SAMPLE_RATE_OPTIONS_MHZ),
            value=float(inst.get("sample_rate_mhz", 2.0)),
        )
        self.gain_slider = pn.widgets.IntSlider(
            name="Ganho RF (dB)",
            start=0,
            end=50,
            value=int(inst.get("gain_db", 40)),
        )
        self.fft_select = pn.widgets.Select(
            name="Número de Canais Espectrais",
            options=[256, 512, 1024, 2048, 4096],
            value=self._fft_bins,
        )
        self.integ_input = pn.widgets.FloatInput(
            name="Tempo de Integração (s)",
            value=float(proc.get("integration_time_sec", 1.0)),
            step=0.1,
            start=0.1,
            end=60.0,
            description="Acúmulo de tempo para mitigar ruído térmico.",
        )
        # Um front end real entrega um pico de LO no centro da banda; sem remover
        # a média por quadro esse bin domina a escala de cor do waterfall.
        self.chk_remove_dc = pn.widgets.Switch(
            name="Remover DC (pico central)",
            value=bool(proc.get("remove_dc", False)),
        )
        self.calib_select = pn.widgets.Select(
            name="Modo de Observação",
            options=["SKY", "COLD", "WARM", "HOT"],
            value=str(proc.get("calibration_mode", "SKY")),
        )
        # A janela FFT saiu dos parâmetros; o valor salvo segue sendo usado.
        self._window = str(proc.get("window", "hann"))
        # Faixa integrada (f_min..f_max) e janela temporal da integração
        low, high = float(self._freqs_mhz.min()), float(self._freqs_mhz.max())
        self.band_slider = pn.widgets.RangeSlider(
            name="Banda integrada (MHz)",
            start=low,
            end=high,
            value=(low, high),
            step=0.01,
        )
        self.stat_select = pn.widgets.Select(
            name="Estatística",
            options=["Média", "Mediana"],
            value="Média",
            width=140,
        )
        self.chk_baseline = pn.widgets.Switch(
            name="Subtrair baseline (arPLS)",
            value=False,
        )
        self.stats_pane = pn.pane.Markdown(
            "*Aguardando integração...*", styles={"font-size": "11px"}
        )

        # Calibração (HOT/COLD) e captura de baseline
        self._calibracao: Calibracao | None = None
        self._baseline: np.ndarray | None = None
        self._baseline_origem = ""
        # Raster não tem box_select: a "seleção" é a área visível do waterfall
        self.range_stream = hv.streams.RangeXY()
        self.btn_calibracao = pn.widgets.Button(
            name="Carregar calibração HOT/COLD",
            button_type="light",
            width=280,
        )
        self.chk_calibrate = pn.widgets.Switch(name="Calibrado (dB)", value=False, disabled=True)
        # O waterfall também alterna entre cru (raw) e calibrado.
        self.chk_wf_calibrate = pn.widgets.Switch(
            name="Waterfall calibrado", value=False, disabled=True
        )
        self.calib_pane = pn.pane.Markdown(
            "*Sem calibração carregada.*", styles={"font-size": "11px"}
        )
        self.btn_baseline_auto = pn.widgets.Button(
            name="Baseline automática (5 min)",
            button_type="light",
            width=210,
        )
        self.btn_baseline_manual = pn.widgets.Button(
            name="Baseline da área visível",
            button_type="light",
            width=180,
        )
        self.baseline_pane = pn.pane.Markdown(
            "*Sem baseline capturada.*", styles={"font-size": "11px"}
        )
        self.window_slider = pn.widgets.IntSlider(
            name="Janela de integração (s)",
            start=1,
            end=60,
            value=_DEFAULT_INTEGRATION_WINDOW_S,
        )

        self.output_input = pn.widgets.TextInput(
            name="Prefixo do Arquivo",
            value=str(out.get("filename_prefix", "obs")),
            placeholder="obs",
        )
        self.output_dir = pn.pane.Markdown(
            f"**Destino:** `{self._output_directory()}`", styles={"font-size": "11px"}
        )

        # Arquivo HDF que recebe a aquisição: novo (por prefixo) ou existente,
        # o que permite guardar calibração e astronomy no mesmo arquivo.
        self.target_file_select = pn.widgets.Select(
            name="Arquivo HDF da observação",
            options={"Novo arquivo (prefixo abaixo)": ""},
            value="",
            sizing_mode="stretch_width",
        )
        self.btn_atualizar_arquivos = pn.widgets.Button(
            name="Atualizar lista",
            button_type="default",
            icon="refresh",
            width=280,
        )

        # Importa uma observação completa (TOML) e trava os parâmetros
        self.load_input = pn.widgets.FileInput(
            accept=".toml", sizing_mode="stretch_width", margin=(0, 0, 0, 0)
        )
        self.btn_unlock = pn.widgets.Button(
            name="Liberar edição",
            button_type="light",
            width=280,
            visible=False,
        )
        self.chk_lock_import = pn.widgets.Switch(name="Travar parâmetros ao carregar", value=True)
        self._loaded_settings: dict[str, Any] | None = None

        self.btn_checar = pn.widgets.Button(
            name="Verificar Conexão", button_type="light", width=280
        )
        self.btn_iniciar = pn.widgets.Button(
            name="Iniciar Observação",
            button_type="success",
            width=135,
            css_classes=["btn-iniciar"],
            disabled=True,
        )
        self.btn_parar = pn.widgets.Button(
            name="Parar Observação",
            button_type="danger",
            width=135,
            css_classes=["btn-parar"],
            disabled=True,
        )
        self.btn_salvar_config = pn.widgets.Button(
            name="Salvar Configurações",
            button_type="primary",
            width=280,
            css_classes=["btn-salvar"],
        )
        self.hardware_status = pn.pane.Markdown(
            "**Conexão não verificada.** Clique em *Verificar Conexão*."
        )
        self.obs_status = pn.pane.Markdown("**Aguardando início da aquisição.**")

        self.band_slider.param.watch(self._on_integration_change, "value")
        self.window_slider.param.watch(self._on_integration_change, "value")
        self.stat_select.param.watch(self._on_integration_change, "value")
        self.chk_baseline.param.watch(self._on_integration_change, "value")
        self.chk_calibrate.param.watch(self._on_integration_change, "value")
        self.chk_wf_calibrate.param.watch(self._on_waterfall_toggle, "value")
        self.calib_select.param.watch(self._on_calib_mode_change, "value")
        self.btn_calibracao.on_click(self._on_carregar_calibracao)
        self.btn_baseline_auto.on_click(self._on_capturar_baseline_auto)
        self.btn_baseline_manual.on_click(self._on_capturar_baseline_manual)

        self.load_input.param.watch(self._on_load_observation, "value")
        self.btn_atualizar_arquivos.on_click(self._atualizar_arquivos_alvo)
        self.btn_unlock.on_click(self._on_unlock_observation)

        self.btn_checar.on_click(self._on_checar)
        self.btn_iniciar.on_click(self._on_iniciar)
        self.btn_parar.on_click(self._on_parar)
        self.btn_salvar_config.on_click(self._on_salvar)

        self.controller: RFStreamController | None = None
        self._recorder: SdhdfRecorder | None = None
        self._callback = None
        self._unsubscribe = self.hub.subscribe(self._on_snapshot)

    # -- live data ---------------------------------------------------------

    def _frequency_axis(self, center_mhz: float, rate_mhz: float) -> np.ndarray:
        return np.linspace(
            center_mhz - rate_mhz / 2,
            center_mhz + rate_mhz / 2,
            self._fft_bins,
            dtype=np.float32,
        )

    def _on_snapshot(self, snapshot: SpectrumSnapshot) -> None:
        if snapshot.frequencies_mhz.size != self.fft_select.value:
            self._fft_bins = int(snapshot.frequencies_mhz.size)
            self._waterfall = np.full((_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32)
        self._freqs_mhz = np.asarray(snapshot.frequencies_mhz, dtype=np.float32)

        elapsed = time.monotonic() - self._elapsed_origin
        self._waterfall = np.roll(self._waterfall, -1, axis=0)
        self._waterfall[-1, :] = snapshot.power_db
        self._waterfall_times = np.roll(self._waterfall_times, -1)
        self._waterfall_times[-1] = elapsed

        self._history.append((elapsed, np.asarray(snapshot.power_db, dtype=np.float32)))
        self._push_waterfall()
        self._push_integrated()

    def _push_waterfall(self) -> None:
        """Envia o waterfall no modo escolhido (raw ou calibrado)."""
        self.pipe_waterfall.send((self._freqs_mhz, self._waterfall_times, self.waterfall_data()))

    def waterfall_data(self) -> np.ndarray:
        """Matriz do waterfall em dB cru ou calibrado (T_A convertida em dB)."""
        matriz = self._waterfall
        if not bool(self.chk_wf_calibrate.value) or self._calibracao is None:
            return matriz
        if self._calibracao.canais != matriz.shape[1]:
            return matriz
        convertido = np.full(matriz.shape, np.nan, dtype=np.float32)
        for linha, dados in enumerate(matriz):
            if not np.isfinite(dados).any():
                continue
            convertido[linha] = linear_para_db(self._calibracao.calibrar(dados))
        return convertido

    def _on_waterfall_toggle(self, event=None) -> None:
        """Redesenha o waterfall ao alternar raw/calibrado."""
        self._push_waterfall()

    # -- espectro integrado (banda x janela temporal) ----------------------

    def _on_integration_change(self, event=None) -> None:
        """Recalcula o espectro integrado quando os sliders mudam."""
        self._sync_band_limits(keep_value=True)
        self._push_integrated()

    def _sync_band_limits(self, keep_value: bool = False) -> None:
        """Ajusta o slider de banda ao eixo de frequência atual."""
        low, high = float(self._freqs_mhz.min()), float(self._freqs_mhz.max())
        if low == high:
            high = low + 1.0
        self.band_slider.start = low
        self.band_slider.end = high
        if not keep_value:
            self.band_slider.value = (low, high)

    def integrated_spectrum(self) -> tuple[np.ndarray, np.ndarray]:
        """Integra a banda selecionada ao longo da janela temporal escolhida.

        A agregação no tempo segue o seletor *Estatística* (média ou mediana):
        a mediana descarta spikes de RFI, a média preserva o valor esperado.
        """
        freqs = np.asarray(self._freqs_mhz, dtype=float)
        window = float(self.window_slider.value)
        if self._history:
            newest = self._history[-1][0]
            cutoff = newest - window
            rows = [power for stamp, power in self._history if stamp >= cutoff]
        else:
            rows = []
        if not rows:
            rows = [np.zeros(self._fft_bins, dtype=np.float32)]
        matrix = np.vstack(rows)

        low, high = sorted(float(value) for value in self.band_slider.value)
        mask = (freqs >= low) & (freqs <= high)
        if not mask.any():
            mask = np.ones(freqs.size, dtype=bool)
        aggregator = np.nanmedian if self.stat_select.value == "Mediana" else np.nanmean
        return freqs[mask], aggregator(matrix[:, mask], axis=0)

    def spectrum_stats(self, power: np.ndarray) -> dict[str, float]:
        """Baseline (arPLS), mínimo, mediana e máximo do espectro integrado."""
        values = np.asarray(power, dtype=float)
        finite = values[np.isfinite(values)]
        if finite.size == 0:
            return {"baseline": 0.0, "min": 0.0, "median": 0.0, "max": 0.0}
        baseline = arpls_baseline(values)
        finite_baseline = baseline[np.isfinite(baseline)]
        return {
            "baseline": (float(np.median(finite_baseline)) if finite_baseline.size else 0.0),
            "min": float(finite.min()),
            "median": float(np.median(finite)),
            "max": float(finite.max()),
        }

    # -- calibração e baseline ---------------------------------------------

    def _atualizar_arquivos_alvo(self, event=None) -> None:
        """Recarrega a lista de HDF disponíveis para anexar."""
        raiz = Path(self._output_directory()).expanduser()
        opcoes: dict[str, str] = {"Novo arquivo (prefixo abaixo)": ""}
        if raiz.is_dir():
            for caminho in sorted(
                [*raiz.glob("*.hdf"), *raiz.glob("*.h5")],
                key=lambda item: item.stat().st_mtime,
                reverse=True,
            ):
                opcoes[caminho.name] = str(caminho)
        atual = self.target_file_select.value
        self.target_file_select.options = opcoes
        if atual not in opcoes.values():
            self.target_file_select.value = ""

    def _arquivo_da_observacao(self) -> tuple[Path, bool]:
        """Caminho de gravação e se ele deve ser anexado (resume)."""
        alvo = str(self.target_file_select.value or "")
        if alvo and Path(alvo).is_file():
            return Path(alvo), True
        return self._observation_path(), False

    def _provider(self):
        """Leitor SDHDF sob demanda (h5py fora do caminho de abertura)."""
        from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider

        if not hasattr(self, "_sdhdf_provider"):
            self._sdhdf_provider = SdhdfProvider()
        return self._sdhdf_provider

    def _arquivos_por_modo(self, modos: set[str]) -> dict[str, Path]:
        """Arquivos mais recentes do diretório de observações por modo."""
        raiz = Path(self._output_directory()).expanduser()
        if not raiz.is_dir():
            return {}
        achados: dict[str, Path] = {}
        for caminho in sorted(
            [*raiz.glob("*.hdf"), *raiz.glob("*.h5")],
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        ):
            try:
                modo = str(self._provider().metadados(caminho).get("modo_observacao") or "").upper()
            except Exception:  # arquivo em gravação/corrompido
                continue
            if modo in modos and modo not in achados:
                achados[modo] = caminho
            if len(achados) == len(modos):
                break
        return achados

    def _on_carregar_calibracao(self, event=None) -> None:
        """Calibra com um HDF que já tem HOT+COLD, ou com dois arquivos."""
        raiz = Path(self._output_directory()).expanduser()
        arquivos = (
            sorted(
                [*raiz.glob("*.hdf"), *raiz.glob("*.h5")],
                key=lambda item: item.stat().st_mtime,
                reverse=True,
            )
            if raiz.is_dir()
            else []
        )

        calibracao: Calibracao | None = None
        origem = ""
        # 1) um único arquivo com calibração e astronomy juntos
        for caminho in arquivos:
            try:
                metadados = self._provider().metadados(caminho)
            except Exception:
                continue
            modos = set(metadados.get("modos") or [metadados.get("modo_observacao")])
            if {"HOT", "COLD"} <= {str(modo).upper() for modo in modos}:
                try:
                    calibracao = calibracao_do_arquivo(caminho)
                    origem = f"arquivo único `{caminho.name}`"
                    break
                except Exception:
                    continue

        # 2) dois arquivos separados (HOT e COLD mais recentes)
        if calibracao is None:
            por_modo = self._arquivos_por_modo({"HOT", "COLD"})
            if set(por_modo) == {"HOT", "COLD"}:
                try:
                    calibracao = calibracao_de_arquivos(por_modo["HOT"], por_modo["COLD"])
                    origem = f"HOT `{por_modo['HOT'].name}` · COLD `{por_modo['COLD'].name}`"
                except Exception as exc:
                    self.calib_pane.object = f"*Falha ao calibrar:* `{exc}`"

        if calibracao is None:
            self._calibracao = None
            self._sync_calibration_switches()
            if not origem:
                self.calib_pane.object = (
                    "*Grave observações HOT e COLD (podem estar no mesmo HDF) para calibrar.*"
                )
            if pn.state.notifications:
                pn.state.notifications.warning(
                    "Sem calibração: grave HOT e COLD antes de calibrar."
                )
            return

        self._calibracao = calibracao
        resumo = descrever(calibracao)
        self.calib_pane.object = f"{resumo['texto']}  \n{origem}"
        self._sync_calibration_switches()
        self._push_integrated()
        self._push_waterfall()
        if pn.state.notifications:
            pn.state.notifications.success("Calibração carregada.")

    def calibracao_disponivel(self) -> bool:
        """Calibração carregada e modo SKY: habilita raw/calibrado nos gráficos."""
        return self._calibracao is not None and (str(self.calib_select.value).upper() == "SKY")

    def _sync_calibration_switches(self) -> None:
        """Habilita os switches só com calibração carregada em modo SKY."""
        disponivel = self.calibracao_disponivel()
        for widget in (self.chk_calibrate, self.chk_wf_calibrate):
            widget.disabled = not disponivel
            if not disponivel:
                widget.value = False

    def _on_calib_mode_change(self, event=None) -> None:
        """Calibrar só faz sentido em modo SKY (céu) com calibração carregada."""
        self._sync_calibration_switches()
        self._push_integrated()
        self._push_waterfall()

    def _on_capturar_baseline_auto(self, event=None) -> None:
        """Baseline arPLS dos 5 minutos mais quietos da observação."""
        baseline, inicio = baseline_da_janela_mais_quieta(self._history)
        if baseline is None:
            self.baseline_pane.object = "*Sem histórico suficiente para capturar a baseline.*"
            return
        self._baseline = np.asarray(baseline, dtype=float)
        self._baseline_origem = f"automática · janela a partir de {inicio:.0f} s"
        self.baseline_pane.object = (
            f"**Baseline capturada** ({self._baseline_origem}) · "
            f"nível {float(np.nanmedian(self._baseline)):.1f} dB"
        )
        self.chk_baseline.value = True
        self._push_integrated()

    def _on_capturar_baseline_manual(self, event=None) -> None:
        """Baseline a partir da área visível do waterfall (dê zoom no trecho quieto)."""
        x_range = getattr(self.range_stream, "x_range", None)
        y_range = getattr(self.range_stream, "y_range", None)
        if not x_range or not y_range:
            self.baseline_pane.object = (
                "*Aproxime o waterfall na região desejada (zoom/pan) e repita.*"
            )
            return
        x0, x1 = x_range
        y0, y1 = y_range
        baseline = baseline_da_selecao(
            self._history,
            tempo_min=float(y0),
            tempo_max=float(y1),
            freq_min=float(x0),
            freq_max=float(x1),
            frequencies_mhz=self._freqs_mhz,
        )
        if baseline is None:
            self.baseline_pane.object = (
                "*A seleção não tem integrações; escolha um retângulo dentro do waterfall.*"
            )
            return
        self._baseline = np.asarray(baseline, dtype=float)
        self._baseline_origem = f"manual · {x0:.2f}–{x1:.2f} MHz, {y0:.0f}–{y1:.0f} s"
        self.baseline_pane.object = (
            f"**Baseline capturada** ({self._baseline_origem}) · "
            f"nível {float(np.nanmedian(self._baseline)):.1f} dB"
        )
        self.chk_baseline.value = True
        self._push_integrated()

    def _stats_markdown(
        self, stats: dict[str, float], subtraindo: bool, unidade: str = "dB"
    ) -> str:
        cor = PALETTE["texto_suave"]
        sufixo = " *(baseline subtraída)*" if subtraindo else ""
        return (
            f"<span style='color:{cor}'>"
            f"baseline <b>{stats['baseline']:.1f}</b> {unidade} · "
            f"min <b>{stats['min']:.1f}</b> · "
            f"mediana <b>{stats['median']:.1f}</b> · "
            f"max <b>{stats['max']:.1f}</b> {unidade}{sufixo}</span>"
        )

    def _push_integrated(self) -> None:
        """Recalcula baseline, calibração e estatísticas e envia ao gráfico."""
        freqs, power = self.integrated_spectrum()
        subtraindo = bool(self.chk_baseline.value)

        valores = np.asarray(power, dtype=float)
        unidade = "dB"
        calibrado = bool(self.chk_calibrate.value) and self.calibracao_disponivel()
        if calibrado and self._calibracao is not None:
            if self._calibracao.canais != valores.size:
                self.calib_pane.object = (
                    f"*Calibração com {self._calibracao.canais} canais não casa com "
                    f"o espectro atual de {valores.size}; recalibre com a mesma FFT.*"
                )
                calibrado = False
            else:
                try:
                    # T_A em kelvin -> dB, a unidade das medidas no console
                    valores = linear_para_db(self._calibracao.calibrar(valores))
                except ValueError as exc:
                    self.calib_pane.object = f"*Falha ao calibrar:* `{exc}`"
                    calibrado = False

        # A baseline é sempre traçada. A capturada (auto/manual) está em dB cru;
        # no modo calibrado ela não se aplica, então recalculamos o arPLS.
        baseline = self._baseline
        if baseline is not None and baseline.size != valores.size:
            baseline = None
        if baseline is not None and calibrado:
            baseline = None
        if baseline is None:
            baseline = arpls_baseline(valores)

        # Depois de subtrair, o traço da baseline é o zero de referência.
        trace = np.zeros_like(valores) if subtraindo else baseline
        if subtraindo:
            valores = valores - baseline

        stats = self.spectrum_stats(valores)
        self.stats_pane.object = self._stats_markdown(stats, subtraindo, unidade)
        self.pipe_espectro.send(
            {
                "freqs": freqs,
                "valores": valores,
                "baseline_trace": trace,
                "stats": stats,
                "subtraindo": subtraindo,
                "unidade": unidade,
                "calibrado": calibrado,
            }
        )

    def _plot_espectro(self, data):
        dados = data
        if isinstance(dados, tuple):  # payload antigo (testes/retrocompatibilidade)
            freqs, valores = dados[0], dados[1]
            dados = {
                "freqs": freqs,
                "valores": valores,
                "baseline_trace": arpls_baseline(valores),
                "stats": self.spectrum_stats(valores),
                "subtraindo": False,
                "unidade": "dB",
                "calibrado": False,
            }

        freqs = np.asarray(dados["freqs"], dtype=float)
        valores = np.asarray(dados["valores"], dtype=float)
        stats = dados["stats"]
        unidade = dados.get("unidade", "dB")
        subtraindo = bool(dados.get("subtraindo"))

        baseline = dados.get("baseline_trace")
        if baseline is None:
            baseline = np.zeros_like(valores) if subtraindo else arpls_baseline(valores)
        baseline = np.asarray(baseline, dtype=float)
        if baseline.size != valores.size:
            baseline = np.zeros_like(valores) if subtraindo else arpls_baseline(valores)

        suavizada = suavizar_savitzky(valores)

        titulo = "Espectro Integrado"
        if dados.get("calibrado"):
            titulo += " · calibrado (dB)"
        elif subtraindo:
            titulo += " (baseline subtraída)"

        curva = hv.Curve(
            (freqs, valores),
            kdims=_SPECTRUM_KDIMS,
            vdims=_SPECTRUM_VDIMS,
            label="Métrica",
        ).opts(
            color=PALETTE["acento_1"],
            title=titulo,
            xlabel="Frequência (MHz)",
            ylabel=(
                "Potência calibrada (dB)" if dados.get("calibrado") else f"Potência ({unidade})"
            ),
            # axiswise evita o compartilhamento de ranges entre plots do console
            axiswise=True,
            responsive=True,
            min_height=250,
            show_grid=True,
            tools=_PLOT_TOOLS,
            active_tools=["wheel_zoom"],
            hooks=[apply_plot_theme],
            default_tools=["save", "reset"],
        )
        if freqs.size < 2:
            return curva

        def linha(
            altura: float,
            cor: str,
            estilo: str,
            rotulo: str,
            alpha: float = 1.0,
        ):
            return hv.Curve(
                ([float(freqs[0]), float(freqs[-1])], [altura, altura]),
                kdims=_SPECTRUM_KDIMS,
                vdims=_SPECTRUM_VDIMS,
                label=rotulo,
            ).opts(
                color=cor,
                line_dash=estilo,
                alpha=alpha,
                line_width=1.2,
            )

        # Baseline contínua em azul e métrica suavizada (Savitzky-Golay) em um
        # tom mais escuro da cor da métrica.
        traco_baseline = hv.Curve(
            (freqs, baseline),
            kdims=_SPECTRUM_KDIMS,
            vdims=_SPECTRUM_VDIMS,
            label="Baseline",
        ).opts(color=PALETTE["baseline"], line_width=1.6)
        traco_suavizado = hv.Curve(
            (freqs, suavizada),
            kdims=_SPECTRUM_KDIMS,
            vdims=_SPECTRUM_VDIMS,
            label="Suavizada (Savitzky-Golay)",
        ).opts(
            color=PALETTE["suavizada"],
            line_width=1.4,
        )

        camadas = [
            traco_baseline,
            traco_suavizado,
            linha(stats["min"], PALETTE["minimo"], "dotted", "Mínimo", 0.9),
            linha(stats["max"], PALETTE["maximo"], "dotted", "Máximo", 0.9),
            curva,
        ]
        return hv.Overlay(camadas).opts(
            axiswise=True,
            responsive=True,
            min_height=250,
            show_grid=True,
            show_legend=True,
            legend_position="top_right",
            title=titulo,
            xlabel="Frequência (MHz)",
            ylabel=(
                "Potência calibrada (dB)" if dados.get("calibrado") else f"Potência ({unidade})"
            ),
            ylim=self._adaptive_ylim(
                [
                    valores,
                    baseline,
                    suavizada,
                    np.array([stats["min"], stats["max"]], dtype=float),
                ]
            ),
            tools=_PLOT_TOOLS,
            active_tools=["wheel_zoom"],
            hooks=[apply_plot_theme],
            default_tools=["save", "reset"],
        )

    @staticmethod
    def _robust_limits(
        values: Any, *, low_pct: float = 1.0, high_pct: float = 99.0, pad: float = 0.08
    ) -> tuple[float, float] | None:
        """Faixa de cor robusta: ignora NaN e picos isolados.

        Um front end real entrega um pico estreito de LO no centro da banda e
        uma queda suave nas bordas. Escalar pela matriz inteira (como o Bokeh faz
        sem ``clim``) deixa o pico com toda a paleta e o ruído esmagado numa
        faixa estreita — o que parece um gradiente curvo em vez de ruído.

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

    @staticmethod
    def _adaptive_ylim(
        series: list[np.ndarray],
    ) -> tuple[float, float] | None:
        """Faixa vertical adaptativa, robusta a picos isolados.

        Mesma razão do ``clim`` do waterfall: um pico único de DC não pode
        esmagar a escala do espectro, senão a linha inteira parece uma curva
        achatada.
        """
        partes = []
        for serie in series:
            valores = np.asarray(serie, dtype=float)
            finitos = valores[np.isfinite(valores)]
            if finitos.size:
                partes.append(finitos)
        if not partes:
            return None
        return ControlPanel._robust_limits(np.concatenate(partes))

    def _plot_waterfall(self, data, x_range=None, y_range=None):
        freqs, times, matrix = data
        # Eixos degenerados (antes da primeira integração) fariam o hv.Image
        # dividir por zero ao calcular a densidade da grade.
        f_low, f_high = float(freqs[0]), float(freqs[-1])
        t_low, t_high = float(times[0]), float(times[-1])
        if f_high <= f_low:
            f_low, f_high = f_low - 0.5, f_high + 0.5
        if t_high <= t_low:
            t_low, t_high = t_low, t_low + 1.0
        switch = getattr(self, "chk_wf_calibrate", None)
        calibrado = bool(switch and switch.value)
        opcoes: dict[str, Any] = {
            "cmap": "viridis",
            "colorbar": True,
            "title": "Waterfall · calibrado (dB)" if calibrado else "Waterfall",
            "axiswise": True,
            "tools": _PLOT_TOOLS,
            "active_tools": ["wheel_zoom"],
            "responsive": True,
            "min_height": 300,
            "hooks": [apply_plot_theme],
        }
        # Sem ``clim`` o Bokeh escala pela matriz inteira e um único pico de LO no
        # centro achata todo o resto, o que aparece como faixas "curvas" no
        # waterfall. ``clim=None`` não é aceito pelo parâmetro, então só entra
        # quando há dado finito.
        limites = self._robust_limits(matrix)
        if limites is not None:
            opcoes["clim"] = limites
        return hv.Image(
            matrix,
            bounds=(f_low, t_low, f_high, t_high),
            kdims=_WATERFALL_KDIMS,
            vdims=_WATERFALL_VDIMS,
        ).opts(**opcoes)

    # -- commands ----------------------------------------------------------

    def selected_target(self) -> str:
        """Target rfstream correspondente à fonte escolhida na interface."""
        label = str(self.source_select.value or "")
        return self._source_targets.get(label, "fake://")

    def selected_kind(self) -> str:
        """Tipo da fonte escolhida (``fake``, ``uhd``, ``rtlsdr-host``...).

        Olha o target, não o rótulo: um target digitado à mão no
        ``settings.toml`` também precisa ser reconhecido.
        """
        target = self.selected_target()
        for source in self._sources:
            if source.target == target:
                return source.kind
        if target.startswith("uhd://"):
            return "uhd"
        if target.startswith("tcp://"):
            return "rtlsdr-host"
        return "fake" if target.startswith("fake://") else ""

    def validated_sample_rate(self) -> float:
        """Taxa escolhida em MHz, recusando o que a fonte não entrega.

        Returns:
            A taxa em MHz, pronta para virar ``sample_rate_hz``.

        Raises:
            ValueError: Se um RTL-SDR foi escolhido com taxa acima do teto.
        """
        rate = float(self.srate_select.value)
        rtl = self.selected_kind() in {"rtlsdr-local", "rtlsdr-host"}
        if rtl and rate > RTL_SDR_MAX_RATE_MHZ:
            raise ValueError(
                f"RTL-SDR aceita no máximo {RTL_SDR_MAX_RATE_MHZ:.1f} MS/s "
                f"(pedido: {rate:.1f} MHz). Reduza a taxa ou escolha um USRP."
            )
        return rate

    # -- observação importada (TOML) ---------------------------------------

    def _select_target(self, target: str) -> None:
        """Seleciona o rótulo cuja fonte aponta para ``target``."""
        for label, value in self._source_targets.items():
            if value == target:
                self.source_select.value = label
                return
        label = f"Configurado ({target})"
        self._source_targets[label] = target
        self.source_select.options = list(self._source_targets)
        self.source_select.value = label

    def _parse_toml(self, raw) -> dict[str, Any] | None:
        """Decodifica o upload do ``FileInput`` (bytes) em um dicionário."""
        if not raw:
            return None
        try:
            return tomllib.loads(raw.decode("utf-8") if isinstance(raw, bytes) else str(raw))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
            if pn.state.notifications:
                pn.state.notifications.error(f"TOML inválido: {exc}")
            return None

    def _on_load_observation(self, event=None) -> None:
        """Carrega um TOML (observação ou configuração completa).

        Travar os parâmetros é opcional: ligado serve para gravar dados SKY e
        calibração do mesmo experimento, desligado serve para editar/ajustar a
        sequência carregada.
        """
        data = self._parse_toml(getattr(event, "new", None))
        if data is None:
            return
        travar = bool(self.chk_lock_import.value)
        self._apply_loaded_settings(data, lock=travar)
        self.settings = {**self.settings, **data}
        self.output_dir.object = f"**Destino:** `{self._output_directory()}`"
        # o controlador guarda publish_hz/history_rows/timeout: descarta o atual
        # para que a sequência carregada valha na próxima conexão
        if self.controller is not None and not self.controller.running:
            self.controller.close()
            self.controller = None
        if pn.state.notifications:
            pn.state.notifications.success(
                "Observação carregada: parâmetros travados, só o modo é editável."
                if travar
                else "Configuração carregada: sequência completa pronta para aquisição."
            )

    def _apply_loaded_settings(self, data: dict[str, Any], *, lock: bool) -> None:
        """Repassa os valores do TOML para os widgets (sem abrir hardware)."""
        operator = data.get("operator", {})
        instrument = data.get("instrument", {})
        processing = data.get("processing", {})
        rfstream = data.get("rfstream", {})
        output = data.get("output", {})

        if operator.get("name"):
            self.operator_input.value = str(operator["name"])
        if operator.get("antenna"):
            self.antenna_input.value = str(operator["antenna"])
        if rfstream.get("target"):
            self._select_target(str(rfstream["target"]))
        if "frequency_mhz" in instrument:
            self.freq_input.value = float(instrument["frequency_mhz"])
        if "sample_rate_mhz" in instrument:
            self.srate_select.value = float(instrument["sample_rate_mhz"])
        if "gain_db" in instrument:
            self.gain_slider.value = int(instrument["gain_db"])
        if "fft_bins" in processing:
            self.fft_select.value = int(processing["fft_bins"])
        if "integration_time_sec" in processing:
            self.integ_input.value = float(processing["integration_time_sec"])
        if processing.get("window"):
            self._window = str(processing["window"])
        if processing.get("calibration_mode"):
            self.calib_select.value = str(processing["calibration_mode"])
        if output.get("filename_prefix"):
            self.output_input.value = str(output["filename_prefix"])

        self._loaded_settings = data
        self._lock_parameters(locked=lock)

    def _lock_parameters(self, locked: bool) -> None:
        """Trava tudo menos o modo de observação (sky/cold/warm/hot)."""
        for widget in (
            self.source_select,
            self.btn_scan,
            self.freq_input,
            self.srate_select,
            self.gain_slider,
            self.fft_select,
            self.integ_input,
            self.chk_remove_dc,
            self.output_input,
            self.load_input,
        ):
            widget.disabled = locked
        self.calib_select.disabled = False
        self.btn_unlock.visible = locked

    def _on_unlock_observation(self, event=None) -> None:
        """Devolve a edição dos parâmetros sem perder a sequência carregada."""
        self._lock_parameters(locked=False)
        if pn.state.notifications:
            pn.state.notifications.info("Parâmetros liberados para edição.")

    def _start_source_scan(self) -> None:
        """Dispara a varredura do rfstream e arma a coleta do resultado."""
        refresh_sources(self.settings)
        self._arm_source_poll()

    def _arm_source_poll(self) -> None:
        """Cria o polling que aplica o resultado da varredura quando ele chega."""
        if pn.state.curdoc is None:
            return
        self._poll_deadline = time.monotonic() + SOURCE_SCAN_TIMEOUT_S
        if self._sources_callback is not None:
            return
        self._sources_callback = pn.state.add_periodic_callback(self._sync_sources, period=500)

    def _stop_source_poll(self) -> None:
        """Encerra o polling da descoberta e libera o botão de varredura."""
        if self._sources_callback is not None:
            self._sources_callback.stop()
            self._sources_callback = None
        self.btn_scan.loading = False

    def _sync_sources(self) -> None:
        """Aplica o último resultado da descoberta ao seletor de fontes."""
        sources = cached_sources()
        if sources is None or sources_version() == self._sources_version:
            # Nada novo ainda: espera, mas não para sempre — uma varredura
            # travada não pode deixar o botão girando indefinidamente.
            if time.monotonic() < self._poll_deadline:
                return
            self._stop_source_poll()
            return
        configured = self.selected_target()
        self._sources = sources
        self._source_targets = source_options(sources, configured)
        self.source_select.options = list(self._source_targets)
        self.source_select.value = source_value(sources, configured)
        self._sources_version = sources_version()
        self._stop_source_poll()
        if pn.state.notifications:
            remotas = sum(1 for fonte in sources if fonte.kind != "fake")
            pn.state.notifications.info(
                f"{len(sources)} fonte(s) RF disponível(is), {remotas} além da simulação."
            )

    def _on_scan_sources(self, event=None) -> None:
        """Rede, UHD e RTL-SDR: pede uma varredura nova ao rfstream.

        A varredura (rede local, UHD e SSH) roda numa thread do adaptador, então
        o clique responde na hora: o botão fica em ``loading`` e o resultado
        entra por :meth:`_sync_sources` assim que a thread publicar.
        """
        self.btn_scan.loading = True
        refresh_sources(self.settings)
        self._arm_source_poll()

    def _controller_for_target(self) -> RFStreamController:
        target = self.selected_target()
        if self.controller is not None and self.controller.config.target == target:
            return self.controller
        if self.controller is not None:
            self.controller.close()
        rf = self.settings.get("rfstream", {})
        self.controller = RFStreamController(
            RFStreamConfig(
                target=target,
                publish_hz=float(rf.get("publish_hz", 5.0)),
                history_rows=int(rf.get("history_rows", 300)),
                timeout=float(rf.get("control_timeout", 2.0)),
            ),
            hub=self.hub,
        )
        return self.controller

    def _status_markdown(self) -> str:
        if self.controller is None:
            return "**Sem controlador.**"
        status = self.controller.status()
        state = str(status.get("state") or "idle")
        if state.lower() in {"streaming", "running", "acquiring"}:
            # Em aquisição o estado aparece em verde esmeralda
            state_md = f"<span style='color:{PALETTE['sucesso']};font-weight:600'>{state}</span>"
        else:
            state_md = f"`{state}`"
        lines = [
            f"**Estado:** {state_md}",
            f"**Fonte:** `{status.get('source')}`",
        ]
        if "center_frequency_mhz" in status:
            lines.append(
                f"**Centro:** {status['center_frequency_mhz']:.3f} MHz · "
                f"**Taxa:** {status['sample_rate_mhz']:.3f} MS/s · "
                f"**Ganho:** {status.get('gain')}"
            )
            lines.append(
                f"**Amostras:** {status.get('samples_received', 0):,} · "
                f"**Pacotes perdidos:** {status.get('lost_packets', 0)}"
            )
        if status.get("error"):
            lines.append(
                f"<span style='color:{PALETTE['perigo']}'>**Erro:** {status['error']}</span>"
            )
        return "  \n".join(lines)

    def _on_checar(self, event=None) -> None:
        self._sync_sources()
        self._arm_source_poll()
        self.btn_checar.loading = True
        try:
            self._controller_for_target().connect()
            self.hardware_status.object = self._status_markdown()
            self.btn_iniciar.disabled = False
            if pn.state.notifications:
                pn.state.notifications.success("Control plane conectado.")
        except RFStreamError as exc:
            self.hardware_status.object = f"**Falha:** {exc}"
            if pn.state.notifications:
                pn.state.notifications.error(str(exc))
        finally:
            self.btn_checar.loading = False

    def _on_iniciar(self, event=None) -> None:
        if self.controller is not None and self.controller.running:
            return
        self.btn_iniciar.loading = True
        try:
            controller = self._controller_for_target()
            processing = self._effective_processing()
            taxa_mhz = self.validated_sample_rate()
            controller.configure(
                center_frequency_hz=float(self.freq_input.value) * 1e6,
                sample_rate_hz=taxa_mhz * 1e6,
                gain=float(self.gain_slider.value),
                fft_size=int(self.fft_select.value),
                integration_s=float(self.integ_input.value),
                window=str(processing.get("window", self._window)),
                remove_dc=bool(self.chk_remove_dc.value),
            )
            self._fft_bins = int(self.fft_select.value)
            self._freqs_mhz = self._frequency_axis(float(self.freq_input.value), taxa_mhz)
            # Nova observação: zera waterfall/histórico e reajusta a banda
            self._elapsed_origin = time.monotonic()
            self._waterfall_times = np.zeros(_WATERFALL_ROWS, dtype=np.float32)
            self._waterfall = np.full((_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32)
            self._history.clear()
            self._sync_band_limits()
            path, anexando = self._arquivo_da_observacao()
            self._recorder = _recorder_class()(
                path,
                channels=self._fft_bins,
                center_frequency_hz=float(self.freq_input.value) * 1e6,
                sample_rate_hz=taxa_mhz * 1e6,
                gain=float(self.gain_slider.value),
                metadata={
                    "operador": self.operator_input.value,
                    "antena": self.antenna_input.value,
                    "modo_observacao": self.calib_select.value,
                    "tempo_integracao_sec": float(self.integ_input.value),
                    "fonte": self.selected_target(),
                },
                resume=anexando,
            )
            self._recorder.open()
            controller.start(self._recorder)
            self.btn_iniciar.disabled = True
            self.btn_parar.disabled = False
            acao = "Anexando a" if anexando else "Gravando"
            self.obs_status.object = f"**{acao}:** `{path.name}`  \n" + self._status_markdown()
            self._callback = pn.state.add_periodic_callback(self._poll, period=200)
            if pn.state.notifications:
                pn.state.notifications.success(f"Observação iniciada: {path.name}")
        except (RFStreamError, OSError, ValueError) as exc:
            self._recorder = None
            self.obs_status.object = (
                f"<span style='color:{PALETTE['perigo']}'>**Falha ao iniciar:** {exc}</span>"
            )
            if pn.state.notifications:
                pn.state.notifications.error(str(exc))
        finally:
            self.btn_iniciar.loading = False

    def _poll(self) -> None:
        if self.controller is None:
            return
        try:
            self.controller.poll()
        except Exception as exc:
            self.obs_status.object = (
                f"<span style='color:{PALETTE['perigo']}'>**Erro de aquisição:** {exc}</span>"
            )
            self._on_parar()
            return
        self.obs_status.object = self._status_markdown()
        if self.controller.status().get("error"):
            self._on_parar()

    def _on_parar(self, event=None) -> None:
        if self._callback is not None:
            self._callback.stop()
            self._callback = None
        if self.controller is None:
            return
        try:
            self.controller.poll()
            self.controller.stop()
            rows = self._recorder.rows_written if self._recorder else 0
            path = self._recorder.path if self._recorder else None
            self.obs_status.object = f"**Aquisição encerrada.** {rows} integrações gravadas" + (
                f" em `{path.name}`." if path else "."
            )
            if pn.state.notifications:
                pn.state.notifications.success("Arquivo SDHDF finalizado.")
        except Exception as exc:
            self.obs_status.object = (
                f"<span style='color:{PALETTE['perigo']}'>**Erro ao parar:** {exc}</span>"
            )
        finally:
            self._recorder = None
            self.btn_iniciar.disabled = False
            self.btn_parar.disabled = True

    def _on_salvar(self, event=None) -> None:
        settings = {
            "operator": {
                "name": self.operator_input.value,
                "antenna": self.antenna_input.value,
            },
            "instrument": {
                "frequency_mhz": float(self.freq_input.value),
                "sample_rate_mhz": float(self.srate_select.value),
                "gain_db": int(self.gain_slider.value),
            },
            "processing": {
                "fft_bins": int(self.fft_select.value),
                "integration_time_sec": float(self.integ_input.value),
                "calibration_mode": self.calib_select.value,
                "window": self._effective_processing().get("window", self._window),
                "remove_dc": bool(self.chk_remove_dc.value),
            },
            "rfstream": {
                **self.settings.get("rfstream", {}),
                "target": self.selected_target(),
            },
            "output": {
                **self.settings.get("output", {}),
                "filename_prefix": self.output_input.value or "obs",
            },
        }
        target = save_settings(settings, self._settings_path)
        self.settings = load_settings(self._settings_path)
        self.output_dir.object = f"**Destino:** `{self._output_directory()}`"
        if pn.state.notifications:
            pn.state.notifications.success(f"Configurações salvas em {target.name}.")

    # -- helpers -----------------------------------------------------------

    def _effective_processing(self) -> dict[str, Any]:
        """Processamento em vigor: o do TOML carregado, senão o das configurações."""
        if self._loaded_settings:
            return dict(self._loaded_settings.get("processing", {}))
        return dict(self.settings.get("processing", {}))

    def _output_directory(self) -> Path:
        configured = self.settings.get("output", {}).get("directory")
        if configured:
            path = Path(str(configured)).expanduser()
            path.mkdir(parents=True, exist_ok=True)
            return path
        return get_observations_dir()

    def _observation_path(self) -> Path:
        prefix = (self.output_input.value or "obs").strip().strip("/")
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self._output_directory() / f"{prefix}_{stamp}.hdf"

    def close(self) -> None:
        """Release the worker and the hub subscription."""
        if self._callback is not None:
            self._callback.stop()
            self._callback = None
        self._unsubscribe()
        if self.controller is not None:
            self.controller.close()
            self.controller = None

    # -- layout ------------------------------------------------------------

    def get_layout(self) -> pn.Column:
        def section(title: str) -> pn.pane.HTML:
            return pn.pane.HTML(
                "<div class='font-display text-[10px] uppercase font-bold text-slate-500 "
                "tracking-widest mb-1'>" + title + "</div>",
                margin=(0, 0, 0, 0),
            )

        sidebar = pn.Column(
            pn.pane.HTML(
                "<h3 class='font-display text-slate-200 font-bold tracking-widest "
                "uppercase text-sm mb-4 border-b border-white/10 pb-2'>Parâmetros de Aquisição</h3>",
                margin=(0, 0, 10, 0),
            ),
            section("Identificação"),
            self.operator_input,
            self.antenna_input,
            pn.Spacer(height=12),
            section("Fonte RF"),
            pn.Row(self.source_select, self.btn_scan, sizing_mode="stretch_width"),
            pn.Spacer(height=12),
            section("Frontend RF"),
            self.freq_input,
            self.srate_select,
            self.gain_slider,
            pn.Spacer(height=12),
            section("Backend Digital"),
            self.fft_select,
            self.integ_input,
            self.chk_remove_dc,
            self.calib_select,
            pn.Spacer(height=12),
            section("Registro (SDHDF)"),
            self.target_file_select,
            self.btn_atualizar_arquivos,
            self.output_input,
            self.output_dir,
            pn.Spacer(height=12),
            section("Calibração (HOT/COLD)"),
            self.btn_calibracao,
            self.calib_pane,
            pn.Spacer(height=8),
            section("Observação (TOML)"),
            self.load_input,
            self.btn_unlock,
            pn.Spacer(height=8),
            self.chk_lock_import,
            pn.Spacer(height=12),
            self.btn_salvar_config,
            css_classes=["science-panel"],
            width=320,
        )

        espectro = hv.DynamicMap(self._plot_espectro, streams=[self.pipe_espectro])
        waterfall = hv.DynamicMap(
            self._plot_waterfall, streams=[self.pipe_waterfall, self.range_stream]
        )
        graficos = pn.Column(
            pn.pane.HoloViews(waterfall, sizing_mode="stretch_width", min_height=300),
            pn.Row(
                self.band_slider,
                self.window_slider,
                sizing_mode="stretch_width",
            ),
            pn.Row(
                self.stat_select,
                self.chk_baseline,
                self.chk_calibrate,
                self.chk_wf_calibrate,
                sizing_mode="stretch_width",
                align="center",
            ),
            pn.Row(
                self.btn_baseline_auto,
                self.btn_baseline_manual,
                sizing_mode="stretch_width",
            ),
            self.baseline_pane,
            self.stats_pane,
            pn.pane.HoloViews(espectro, sizing_mode="stretch_width", min_height=250),
            sizing_mode="stretch_both",
        )

        main = pn.Column(
            pn.Row(
                pn.Column(
                    pn.pane.HTML(
                        "<h3 class='font-display text-amber-500 font-bold tracking-widest "
                        "uppercase text-sm mb-4 border-b border-amber-500/20 pb-2'>Status do Control Plane</h3>",
                        margin=(0, 0, 10, 0),
                    ),
                    self.hardware_status,
                    self.btn_checar,
                    css_classes=["science-panel"],
                    width=320,
                ),
                pn.Column(
                    pn.pane.HTML(
                        "<h3 class='font-display text-amber-500 font-bold tracking-widest "
                        "uppercase text-sm mb-4 border-b border-amber-500/20 pb-2'>Status da Observação</h3>",
                        margin=(0, 0, 10, 0),
                    ),
                    self.obs_status,
                    pn.Row(self.btn_iniciar, self.btn_parar),
                    css_classes=["science-panel"],
                    width=320,
                ),
            ),
            pn.Column(
                graficos,
                css_classes=["science-panel"],
                sizing_mode="stretch_width",
            ),
            sizing_mode="stretch_width",
        )
        return pn.Row(sidebar, main, sizing_mode="stretch_width")
