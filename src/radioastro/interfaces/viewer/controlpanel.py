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
from typing import Any

import holoviews as hv
import numpy as np
import panel as pn
from holoviews.streams import Pipe

from radioastro.application.live_data import LiveDataHub, SpectrumSnapshot
from radioastro.domain.shared.paths import get_observations_dir
from radioastro.infrastructure.adapters.rf_sources import (
    source_options,
    source_value,
)
from radioastro.infrastructure.adapters.rfstream_adapter import (
    RFStreamConfig,
    RFStreamController,
    RFStreamError,
)
from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder
from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

pn.extension(notifications=True)
hv.extension("bokeh")

_WATERFALL_ROWS = 100
# Quantas espectros ficam retidos para a integração por janela de tempo.
_HISTORY_LIMIT = 4000
_DEFAULT_INTEGRATION_WINDOW_S = 10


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
        self._waterfall = np.full(
            (_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32
        )

        self._waterfall_times = np.zeros(_WATERFALL_ROWS, dtype=np.float32)
        self._history: deque[tuple[float, np.ndarray]] = deque(maxlen=_HISTORY_LIMIT)
        self._elapsed_origin = time.monotonic()

        self.pipe_espectro = Pipe(data=(self._freqs_mhz, np.zeros(self._fft_bins)))
        self.pipe_waterfall = Pipe(
            data=(self._freqs_mhz, self._waterfall_times, self._waterfall)
        )

        # -- widgets ------------------------------------------------------
        self.operator_input = pn.widgets.TextInput(
            name="Operador", value=str(op.get("name", "Raphael"))
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena / Receptor", value=str(op.get("antenna", "Minihorn-01"))
        )
        configured_target = str(rf.get("target", "fake://"))
        self._source_targets = source_options(configured_target)
        self.source_select = pn.widgets.Select(
            name="Fonte RF",
            options=list(self._source_targets),
            value=source_value(configured_target),
            description="Fontes detectadas: simulação, USRPs e RTL-SDR.",
        )
        self.btn_scan = pn.widgets.Button(
            name="",
            icon="refresh",
            width=44,
            button_type="light",
            description="Detectar fontes novamente.",
        )
        self.btn_scan.on_click(self._on_scan_sources)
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
        self.config_input = pn.widgets.FileInput(
            accept=".toml", sizing_mode="stretch_width", margin=(0, 0, 0, 0)
        )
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

        self.load_input.param.watch(self._on_load_observation, "value")
        self.btn_unlock.on_click(self._on_unlock_observation)
        self.config_input.param.watch(self._on_load_config, "value")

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
            self._waterfall = np.full(
                (_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32
            )
        self._freqs_mhz = np.asarray(snapshot.frequencies_mhz, dtype=np.float32)

        elapsed = time.monotonic() - self._elapsed_origin
        self._waterfall = np.roll(self._waterfall, -1, axis=0)
        self._waterfall[-1, :] = snapshot.power_db
        self._waterfall_times = np.roll(self._waterfall_times, -1)
        self._waterfall_times[-1] = elapsed

        self._history.append((elapsed, np.asarray(snapshot.power_db, dtype=np.float32)))
        self.pipe_waterfall.send(
            (self._freqs_mhz, self._waterfall_times, self._waterfall)
        )
        self._push_integrated()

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
        """Integra a banda selecionada ao longo da janela temporal escolhida."""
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
        return freqs[mask], np.nanmean(matrix[:, mask], axis=0)

    def _push_integrated(self) -> None:
        self.pipe_espectro.send(self.integrated_spectrum())

    def _plot_espectro(self, data):
        freqs, power = data
        return hv.Curve((freqs, power)).opts(
            color=PALETTE["secundaria"],
            title="Espectro Integrado",
            xlabel="Frequência (MHz)",
            ylabel="Potência (dB)",
            responsive=True,
            min_height=250,
            show_grid=True,
            hooks=[apply_plot_theme],
        )

    def _plot_waterfall(self, data):
        freqs, times, matrix = data
        # Eixos degenerados (antes da primeira integração) fariam o hv.Image
        # dividir por zero ao calcular a densidade da grade.
        f_low, f_high = float(freqs[0]), float(freqs[-1])
        t_low, t_high = float(times[0]), float(times[-1])
        if f_high <= f_low:
            f_low, f_high = f_low - 0.5, f_high + 0.5
        if t_high <= t_low:
            t_low, t_high = t_low, t_low + 1.0
        return hv.Image(
            matrix,
            bounds=(f_low, t_low, f_high, t_high),
            kdims=["Frequência (MHz)", "Tempo (s)"],
            vdims=["Potência (dB)"],
        ).opts(
            cmap="viridis",
            colorbar=True,
            title="Waterfall",
            responsive=True,
            min_height=300,
            hooks=[apply_plot_theme],
        )

    # -- commands ----------------------------------------------------------

    def selected_target(self) -> str:
        """Target rfstream correspondente à fonte escolhida na interface."""
        label = str(self.source_select.value or "")
        return self._source_targets.get(label, "fake://")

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
            return tomllib.loads(
                raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
            )
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
            if pn.state.notifications:
                pn.state.notifications.error(f"TOML inválido: {exc}")
            return None

    def _on_load_observation(self, event=None) -> None:
        """Observação de calibração: preenche e trava tudo menos o modo."""
        data = self._parse_toml(getattr(event, "new", None))
        if data is None:
            return
        self._apply_loaded_settings(data, lock=True)
        if pn.state.notifications:
            pn.state.notifications.success(
                "Observação carregada: parâmetros travados, só o modo é editável."
            )

    def _on_load_config(self, event=None) -> None:
        """Configuração completa: preenche sem travar e alimenta o rfstream."""
        data = self._parse_toml(getattr(event, "new", None))
        if data is None:
            return
        self._apply_loaded_settings(data, lock=False)
        self.settings = {**self.settings, **data}
        self.output_dir.object = f"**Destino:** `{self._output_directory()}`"
        # o controlador guarda publish_hz/history_rows/timeout: descarta o atual
        # para que a sequência carregada valha na próxima conexão
        if self.controller is not None and not self.controller.running:
            self.controller.close()
            self.controller = None
        if pn.state.notifications:
            pn.state.notifications.success(
                "Configuração carregada: sequência completa pronta para aquisição."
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

    def _on_scan_sources(self, event=None) -> None:
        """Revarre o hardware e atualiza a caixa de fontes."""
        configured = self.selected_target()
        self._source_targets = source_options(configured, use_cache=False)
        self.source_select.options = list(self._source_targets)
        self.source_select.value = source_value(configured, use_cache=False)
        if pn.state.notifications:
            total = len(self._source_targets)
            pn.state.notifications.info(f"{total} fonte(s) disponível(is).")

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
            lines.append(
                f"<span style='color:{PALETTE['perigo']}'>**Erro:** {status['error']}</span>"
            )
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
            processing = self._effective_processing()
            controller.configure(
                center_frequency_hz=float(self.freq_input.value) * 1e6,
                sample_rate_hz=float(self.srate_select.value) * 1e6,
                gain=float(self.gain_slider.value),
                fft_size=int(self.fft_select.value),
                integration_s=float(self.integ_input.value),
                # janela e remove_dc só existem no TOML (não têm widget)
                window=str(processing.get("window", self._window)),
                remove_dc=bool(processing.get("remove_dc", False)),
            )
            self._fft_bins = int(self.fft_select.value)
            self._freqs_mhz = self._frequency_axis(
                float(self.freq_input.value), float(self.srate_select.value)
            )
            # Nova observação: zera waterfall/histórico e reajusta a banda
            self._elapsed_origin = time.monotonic()
            self._waterfall_times = np.zeros(_WATERFALL_ROWS, dtype=np.float32)
            self._waterfall = np.full(
                (_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32
            )
            self._history.clear()
            self._sync_band_limits()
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
            self.obs_status.object = (
                f"**Gravando:** `{path.name}`  \n" + self._status_markdown()
            )
            self._callback = pn.state.add_periodic_callback(self._poll, period=200)
            if pn.state.notifications:
                pn.state.notifications.success(f"Observação iniciada: {path.name}")
        except (RFStreamError, OSError, ValueError) as exc:
            self._recorder = None
            self.obs_status.object = (
                f"<span style='color:{PALETTE['perigo']}'>"
                f"**Falha ao iniciar:** {exc}</span>"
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
                f"<span style='color:{PALETTE['perigo']}'>"
                f"**Erro de aquisição:** {exc}</span>"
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
            self.obs_status.object = (
                f"**Aquisição encerrada.** {rows} integrações gravadas"
                + (f" em `{path.name}`." if path else ".")
            )
            if pn.state.notifications:
                pn.state.notifications.success("Arquivo SDHDF finalizado.")
        except Exception as exc:
            self.obs_status.object = f"<span style='color:{PALETTE['perigo']}'>**Erro ao parar:** {exc}</span>"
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
                "remove_dc": bool(self._effective_processing().get("remove_dc", False)),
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
            self.calib_select,
            pn.Spacer(height=12),
            section("Registro (SDHDF)"),
            self.output_input,
            self.output_dir,
            pn.Spacer(height=12),
            section("Observação (TOML)"),
            self.load_input,
            self.btn_unlock,
            pn.Spacer(height=8),
            section("Carregar configuração"),
            self.config_input,
            pn.Spacer(height=12),
            self.btn_salvar_config,
            css_classes=["science-panel"],
            width=320,
        )

        espectro = hv.DynamicMap(self._plot_espectro, streams=[self.pipe_espectro])
        waterfall = hv.DynamicMap(self._plot_waterfall, streams=[self.pipe_waterfall])
        graficos = pn.Column(
            pn.pane.HoloViews(waterfall, sizing_mode="stretch_width", min_height=300),
            pn.Row(
                self.band_slider,
                self.window_slider,
                sizing_mode="stretch_width",
            ),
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
