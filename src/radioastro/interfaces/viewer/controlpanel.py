"""Painel de Controle: plano de controle rfstream + gravação SDHDF.

A interface não simula mais nada por conta própria: todo dado exibido ou
gravado vem do ``RFStreamController``, que fala com o ``RFClient`` do rfstream
(``fake://`` por padrão, ``uhd://`` ou um host com ``rfstreamd``).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import holoviews as hv
import numpy as np
import panel as pn
from holoviews.streams import Pipe

from radioastro.application.live_data import LiveDataHub, SpectrumSnapshot
from radioastro.domain.shared.paths import get_observations_dir
from radioastro.infrastructure.adapters.rfstream_adapter import (
    RFStreamConfig,
    RFStreamController,
    RFStreamError,
)
from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder
from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.design_system import apply_plot_theme

pn.extension(notifications=True)
hv.extension("bokeh")

_WATERFALL_ROWS = 100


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

        self.pipe_espectro = Pipe(data=(self._freqs_mhz, np.zeros(self._fft_bins)))
        self.pipe_waterfall = Pipe(
            data=(self._freqs_mhz, np.arange(_WATERFALL_ROWS), self._waterfall)
        )

        # -- widgets ------------------------------------------------------
        self.operator_input = pn.widgets.TextInput(
            name="Operador", value=str(op.get("name", "Raphael"))
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena / Receptor", value=str(op.get("antenna", "Minihorn-01"))
        )
        self.target_input = pn.widgets.TextInput(
            name="Fonte rfstream (target)",
            value=str(rf.get("target", "fake://")),
            placeholder="fake:// | uhd://192.168.10.50 | host-ou-ip",
        )
        self.freq_input = pn.widgets.FloatInput(
            name="Frequência Central (MHz)",
            value=float(inst.get("frequency_mhz", 1420.0)),
            step=0.1,
            start=100.0,
            end=2000.0,
        )
        self.srate_select = pn.widgets.Select(
            name="Taxa de Amostragem (MHz)",
            options=[1.0, 2.0, 2.4, 3.2],
            value=float(inst.get("sample_rate_mhz", 2.0)),
        )
        self.gain_slider = pn.widgets.IntSlider(
            name="Ganho RF (dB)",
            start=0,
            end=50,
            value=int(inst.get("gain_db", 40)),
        )
        self.fft_select = pn.widgets.Select(
            name="Canais FFT",
            options=[256, 512, 1024, 2048, 4096],
            value=self._fft_bins,
        )
        self.integ_input = pn.widgets.FloatInput(
            name="Tempo de Integração (s)",
            value=float(proc.get("integration_time_sec", 1.0)),
            step=0.1,
            start=0.1,
            end=60.0,
        )
        self.calib_select = pn.widgets.Select(
            name="Modo de Calibração",
            options=["SKY", "COLD", "WARM", "HOT"],
            value=str(proc.get("calibration_mode", "SKY")),
        )
        self.window_select = pn.widgets.Select(
            name="Janela FFT",
            options=["hann", "blackman", "hamming", "boxcar"],
            value=str(proc.get("window", "hann")),
        )
        self.output_input = pn.widgets.TextInput(
            name="Prefixo do Arquivo",
            value=str(out.get("filename_prefix", "obs")),
            placeholder="obs",
        )
        self.output_dir = pn.pane.Markdown(
            f"**Destino:** `{self._output_directory()}`", styles={"font-size": "11px"}
        )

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
        self._waterfall = np.roll(self._waterfall, -1, axis=0)
        self._waterfall[-1, :] = snapshot.power_db
        self.pipe_espectro.send((self._freqs_mhz, snapshot.power_db))
        self.pipe_waterfall.send((self._freqs_mhz, np.arange(_WATERFALL_ROWS), self._waterfall))

    def _plot_espectro(self, data):
        freqs, power = data
        return hv.Curve((freqs, power)).opts(
            color="#f59e0b",
            title="Espectro Integrado (dB)",
            xlabel="Frequência (MHz)",
            ylabel="Potência (dB)",
            responsive=True,
            min_height=250,
            show_grid=True,
            hooks=[apply_plot_theme],
        )

    def _plot_waterfall(self, data):
        freqs, times, matrix = data
        return hv.Image(
            matrix,
            bounds=(
                float(freqs[0]),
                float(times[0]),
                float(freqs[-1]),
                float(times[-1]),
            ),
            kdims=["Frequência (MHz)", "Tempo (amostras)"],
            vdims=["Potência (dB)"],
        ).opts(
            cmap="viridis",
            colorbar=True,
            title="Cachoeira (Waterfall)",
            responsive=True,
            min_height=300,
            hooks=[apply_plot_theme],
        )

    # -- commands ----------------------------------------------------------

    def _controller_for_target(self) -> RFStreamController:
        target = self.target_input.value.strip() or "fake://"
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
        lines = [
            f"**Estado:** `{status.get('state')}`",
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
            lines.append(f"<span style='color:#ef4444'>**Erro:** {status['error']}</span>")
        return "  \n".join(lines)

    def _on_checar(self, event=None) -> None:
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
            controller.configure(
                center_frequency_hz=float(self.freq_input.value) * 1e6,
                sample_rate_hz=float(self.srate_select.value) * 1e6,
                gain=float(self.gain_slider.value),
                fft_size=int(self.fft_select.value),
                integration_s=float(self.integ_input.value),
                window=str(self.window_select.value),
            )
            self._fft_bins = int(self.fft_select.value)
            self._freqs_mhz = self._frequency_axis(
                float(self.freq_input.value), float(self.srate_select.value)
            )
            path = self._observation_path()
            self._recorder = SdhdfRecorder(
                path,
                channels=self._fft_bins,
                center_frequency_hz=float(self.freq_input.value) * 1e6,
                sample_rate_hz=float(self.srate_select.value) * 1e6,
                gain=float(self.gain_slider.value),
                metadata={
                    "operador": self.operator_input.value,
                    "antena": self.antenna_input.value,
                    "modo_observacao": self.calib_select.value,
                    "tempo_integracao_sec": float(self.integ_input.value),
                },
            )
            self._recorder.open()
            controller.start(self._recorder)
            self.btn_iniciar.disabled = True
            self.btn_parar.disabled = False
            self.obs_status.object = f"**Gravando:** `{path.name}`  \n" + self._status_markdown()
            self._callback = pn.state.add_periodic_callback(self._poll, period=200)
            if pn.state.notifications:
                pn.state.notifications.success(f"Observação iniciada: {path.name}")
        except (RFStreamError, OSError, ValueError) as exc:
            self._recorder = None
            self.obs_status.object = (
                f"<span style='color:#ef4444'>**Falha ao iniciar:** {exc}</span>"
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
                f"<span style='color:#ef4444'>**Erro de aquisição:** {exc}</span>"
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
            self.obs_status.object = f"<span style='color:#ef4444'>**Erro ao parar:** {exc}</span>"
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
                "window": self.window_select.value,
            },
            "rfstream": {
                **self.settings.get("rfstream", {}),
                "target": self.target_input.value.strip() or "fake://",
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
        def hint(text: str) -> pn.pane.HTML:
            return pn.pane.HTML(
                "<div class='text-[10px] text-slate-400 mt-[-10px] mb-2 leading-tight "
                "pl-1 border-l-2 border-slate-600 ml-1'>" + text + "</div>",
                margin=0,
            )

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
            section("Fonte RF (rfstream)"),
            self.target_input,
            hint("fake:// para bancada; uhd://<ip> para USRP; host para rfstreamd."),
            pn.Spacer(height=12),
            section("Frontend RF"),
            self.freq_input,
            hint("Ponto de sintonia no espectro de RF."),
            self.srate_select,
            hint("Largura de banda capturada."),
            self.gain_slider,
            hint("Amplificação analógica na antena."),
            pn.Spacer(height=12),
            section("Backend Digital"),
            self.fft_select,
            hint("Canais (bins) do espectro."),
            self.integ_input,
            hint("Acúmulo de tempo para mitigar ruído térmico."),
            self.window_select,
            self.calib_select,
            pn.Spacer(height=12),
            section("Registro (SDHDF)"),
            self.output_input,
            self.output_dir,
            pn.Spacer(height=12),
            self.btn_salvar_config,
            css_classes=["science-panel"],
            width=320,
        )

        espectro = hv.DynamicMap(self._plot_espectro, streams=[self.pipe_espectro])
        waterfall = hv.DynamicMap(self._plot_waterfall, streams=[self.pipe_waterfall])
        graficos = pn.pane.HoloViews(
            (waterfall + espectro).cols(1),
            sizing_mode="stretch_both",
            min_height=600,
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
                pn.pane.HTML(
                    "<h3 class='font-display text-slate-300 font-bold tracking-widest "
                    "uppercase text-sm mb-4 border-b border-slate-500/30 pb-2'>Espectro e Cachoeira</h3>",
                    margin=(0, 0, 10, 0),
                ),
                graficos,
                css_classes=["science-panel"],
                sizing_mode="stretch_width",
            ),
            sizing_mode="stretch_width",
        )
        return pn.Row(sidebar, main, sizing_mode="stretch_width")
