"""Visualizador em tempo real (espectro, waterfall e perfis marginais).

A aba não gera dados: ela assina o :class:`LiveDataHub` alimentado pelo painel
de controle. Sem aquisição ativa, os gráficos ficam vazios (NaN), em vez de
mostrar um mock que não corresponde ao que está sendo gravado.
"""

from __future__ import annotations

import collections
import warnings
from collections.abc import Callable

import holoviews as hv
import numpy as np
import panel as pn

from radioastro.application.live_data import LiveDataHub, SpectrumSnapshot
from radioastro.interfaces.viewer.config import load_settings
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

pn.extension(notifications=True)
hv.extension("bokeh")

_N_STEPS = 150
_STEP_SECONDS = 0.2

# kdims exclusivos: evita o compartilhamento de ranges entre plots do documento
_DASH_SPECTRUM_KDIMS = [hv.Dimension("freq_dash_mhz", label="Frequência (MHz)")]
_DASH_SPECTRUM_VDIMS = [hv.Dimension("potencia_dash_db", label="Potência (dB)")]
_DASH_WATERFALL_KDIMS = [
    hv.Dimension("freq_dash_wf_mhz", label="Frequência (MHz)"),
    hv.Dimension("tempo_dash_wf_s", label="Tempo (s)"),
]
_DASH_WATERFALL_VDIMS = [hv.Dimension("potencia_dash_wf_db", label="Potência (dB)")]
_DASH_FREQ_PROFILE_KDIMS = [hv.Dimension("freq_perfil_mhz", label="Frequência (MHz)")]
_DASH_FREQ_PROFILE_VDIMS = [hv.Dimension("potencia_perfil_db", label="Potência (dB)")]
_DASH_TIME_PROFILE_KDIMS = [hv.Dimension("tempo_perfil_s", label="Tempo (s)")]
_DASH_TIME_PROFILE_VDIMS = [hv.Dimension("potencia_media_db", label="Potência (dB)")]
_DASH_TOOLS = ["hover", "save"]


class Dashboard:
    """Live spectrum/waterfall view fed by the acquisition hub."""

    def __init__(
        self,
        hub: LiveDataHub | None = None,
        settings_path: str | None = None,
    ) -> None:
        settings = load_settings(settings_path)
        inst = settings.get("instrument", {})
        proc = settings.get("processing", {})

        self.n_channels = int(proc.get("fft_bins", 1024))
        center = float(inst.get("frequency_mhz", 1420.0))
        rate = float(inst.get("sample_rate_mhz", 2.0))
        self.freqs = np.linspace(
            center - rate / 2, center + rate / 2, self.n_channels, dtype=np.float32
        )
        self.n_steps = _N_STEPS
        self.time_step_sec = _STEP_SECONDS
        self.time_stamps = np.arange(self.n_steps) * self.time_step_sec

        self.waterfall_matrix = np.full(
            (self.n_steps, self.n_channels), np.nan, dtype=np.float32
        )
        self.integration_buffer: collections.deque[np.ndarray] = collections.deque(
            maxlen=int(10 / self.time_step_sec)
        )
        self._paused = False
        self._unsubscribe: Callable[[], None] | None = None

        # -- widgets ------------------------------------------------------
        self.window_slider = pn.widgets.IntSlider(
            name="Janela de Integração (s)", start=1, end=60, value=10, step=1
        )
        self.stat_select = pn.widgets.Select(
            name="Métrica de Integração", options=["Média", "Mediana"], value="Média"
        )
        self.cmap_select = pn.widgets.Select(
            name="Mapa de Cores (Cachoeira)",
            options=["viridis", "plasma", "inferno", "magma", "cividis"],
            value="viridis",
        )
        self.btn_limpar = pn.widgets.Button(
            name="Limpar Histórico", button_type="warning", width=220
        )
        self.btn_toggle_stream = pn.widgets.Button(
            name="Pausar Exibição", button_type="success", width=220
        )
        self.connection_status = pn.pane.Markdown(
            "*Aguardando dados da aba Controle SDR...*"
        )

        self.window_slider.param.watch(self._on_window_change, "value")
        self.stat_select.param.watch(self._on_metric_change, "value")
        self.cmap_select.param.watch(self._on_cmap_change, "value")
        self.btn_limpar.on_click(self._on_limpar)
        self.btn_toggle_stream.on_click(self._on_toggle_stream)

        # -- streams ------------------------------------------------------
        empty = np.full(self.n_channels, np.nan, dtype=np.float32)
        self.spectrum_stream = hv.streams.Pipe(data=(self.freqs, empty, empty))
        self.waterfall_stream = hv.streams.Pipe(
            data=(self.freqs, self.time_stamps, self.waterfall_matrix)
        )
        self.freq_profile_stream = hv.streams.Pipe(data=(self.freqs, empty))
        self.time_profile_stream = hv.streams.Pipe(
            data=(np.full(self.n_steps, np.nan, dtype=np.float32), self.time_stamps)
        )

        self._init_plots()

        self.hub = hub or LiveDataHub()
        self._unsubscribe = self.hub.subscribe(self._on_snapshot)
        last = self.hub.last
        if last is not None:
            self._on_snapshot(last)

    # -- data --------------------------------------------------------------

    def _on_snapshot(self, snapshot: SpectrumSnapshot) -> None:
        if self._paused:
            return
        values = np.asarray(snapshot.power_db, dtype=np.float32)
        if values.size != self.n_channels:
            self._resize(values.size, snapshot.frequencies_mhz)
        self.freqs = np.asarray(snapshot.frequencies_mhz, dtype=np.float32)
        self.integration_buffer.append(values)
        self.waterfall_matrix = np.roll(self.waterfall_matrix, -1, axis=0)
        self.waterfall_matrix[-1, :] = values
        self.connection_status.object = (
            f"**{snapshot.status.get('state', 'streaming')}** · "
            f"{snapshot.status.get('center_frequency_mhz', 0):.3f} MHz · "
            f"{values.size} canais"
        )
        self._update_streams(values)

    def _resize(self, n_channels: int, freqs_mhz: np.ndarray) -> None:
        self.n_channels = int(n_channels)
        self.freqs = np.asarray(freqs_mhz, dtype=np.float32)
        self.waterfall_matrix = np.full(
            (self.n_steps, self.n_channels), np.nan, dtype=np.float32
        )
        self.integration_buffer = collections.deque(
            maxlen=max(1, int(self.window_slider.value / self.time_step_sec))
        )

    def _update_streams(self, live: np.ndarray) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            if self.integration_buffer:
                stack = np.vstack(self.integration_buffer)
                averaged = (
                    np.nanmean(stack, axis=0)
                    if self.stat_select.value == "Média"
                    else np.nanmedian(stack, axis=0)
                )
            else:
                averaged = live
            freq_profile = (
                np.nanmean(self.waterfall_matrix, axis=0)
                if self.stat_select.value == "Média"
                else np.nanmedian(self.waterfall_matrix, axis=0)
            )
            time_profile = (
                np.nanmean(self.waterfall_matrix, axis=1)
                if self.stat_select.value == "Média"
                else np.nanmedian(self.waterfall_matrix, axis=1)
            )

        self.spectrum_stream.send((self.freqs, live, averaged))
        self.waterfall_stream.send(
            (self.freqs, self.time_stamps, self.waterfall_matrix)
        )
        self.freq_profile_stream.send((self.freqs, freq_profile))
        self.time_profile_stream.send((time_profile, self.time_stamps))

    # -- callbacks ---------------------------------------------------------

    def _on_window_change(self, event) -> None:
        capacity = max(1, int(event.new / self.time_step_sec))
        self.integration_buffer = collections.deque(
            self.integration_buffer, maxlen=capacity
        )

    def _on_metric_change(self, event) -> None:
        if self.integration_buffer:
            self._update_streams(self.integration_buffer[-1])

    def _on_cmap_change(self, event) -> None:
        self.waterfall_stream.send(
            (self.freqs, self.time_stamps, self.waterfall_matrix)
        )

    def _on_limpar(self, event=None) -> None:
        self.waterfall_matrix.fill(np.nan)
        self.integration_buffer.clear()
        empty = np.full(self.n_channels, np.nan, dtype=np.float32)
        self.spectrum_stream.send((self.freqs, empty, empty))
        self.waterfall_stream.send(
            (self.freqs, self.time_stamps, self.waterfall_matrix)
        )
        self.freq_profile_stream.send((self.freqs, empty))
        self.time_profile_stream.send(
            (np.full(self.n_steps, np.nan, dtype=np.float32), self.time_stamps)
        )
        if pn.state.notifications:
            pn.state.notifications.info("Histórico de exibição limpo.")

    def _on_toggle_stream(self, event=None) -> None:
        self._paused = not self._paused
        if self._paused:
            self.btn_toggle_stream.name = "Retomar Exibição"
            self.btn_toggle_stream.button_type = "warning"
        else:
            self.btn_toggle_stream.name = "Pausar Exibição"
            self.btn_toggle_stream.button_type = "success"
            last = self.hub.last
            if last is not None:
                self._on_snapshot(last)

    # -- plots -------------------------------------------------------------

    def _init_plots(self) -> None:
        def make_spectrum(data):
            freqs, live, avg = data
            curve_live = hv.Curve(
                (freqs, live),
                _DASH_SPECTRUM_KDIMS,
                _DASH_SPECTRUM_VDIMS,
                label="Instantâneo",
            ).opts(
                color="lightskyblue",
                alpha=0.4,
                line_width=1,
                tools=_DASH_TOOLS,
            )
            curve_avg = hv.Curve(
                (freqs, avg),
                _DASH_SPECTRUM_KDIMS,
                _DASH_SPECTRUM_VDIMS,
                label="Integrado",
            ).opts(color=PALETTE["acento_1"], line_width=2.5, tools=_DASH_TOOLS)
            return (curve_live * curve_avg).opts(
                title="Espectro de Potência (Hz)",
                axiswise=True,
                show_legend=True,
                responsive=True,
                height=300,
                show_grid=True,
                hooks=[apply_plot_theme],
            )

        self.plot_spectrum = hv.DynamicMap(
            make_spectrum, streams=[self.spectrum_stream]
        )

        def make_waterfall(data):
            freqs, times, matrix = data
            bounds = (
                float(freqs[0]),
                float(times[0]),
                float(freqs[-1]),
                float(times[-1]),
            )
            return hv.Image(
                matrix,
                bounds=bounds,
                kdims=_DASH_WATERFALL_KDIMS,
                vdims=_DASH_WATERFALL_VDIMS,
            ).opts(
                cmap=self.cmap_select.value,
                colorbar=True,
                tools=_DASH_TOOLS,
                responsive=True,
                height=350,
                title="Cachoeira (Waterfall) ao Vivo",
                axiswise=True,
                clim=(-90, -20),
                xlim=(float(freqs[0]), float(freqs[-1])),
                hooks=[apply_plot_theme],
            )

        self.plot_waterfall = hv.DynamicMap(
            make_waterfall, streams=[self.waterfall_stream]
        )

        def make_freq_profile(data):
            freqs, profile = data
            return hv.Curve(
                (freqs, profile), _DASH_FREQ_PROFILE_KDIMS, _DASH_FREQ_PROFILE_VDIMS
            ).opts(
                color=PALETTE["acento_2"],
                line_width=1.5,
                height=140,
                responsive=True,
                yaxis=None,
                xaxis=None,
                title="Perfil Espectral Médio",
                axiswise=True,
                hooks=[apply_plot_theme],
            )

        self.plot_freq_profile = hv.DynamicMap(
            make_freq_profile, streams=[self.freq_profile_stream]
        )

        def make_time_profile(data):
            profile, times = data
            return hv.Curve(
                (profile, times), _DASH_TIME_PROFILE_KDIMS, _DASH_TIME_PROFILE_VDIMS
            ).opts(
                color=PALETTE["tempo"],
                line_width=1.5,
                width=220,
                height=350,
                xaxis=None,
                yaxis=None,
                title="Média Temporal",
                axiswise=True,
                hooks=[apply_plot_theme],
            )

        self.plot_time_profile = hv.DynamicMap(
            make_time_profile, streams=[self.time_profile_stream]
        )

    def close(self) -> None:
        """Detach from the hub."""
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    def get_layout(self) -> pn.Column:
        controls = pn.Card(
            pn.Row(
                pn.Column(
                    self.btn_toggle_stream, self.btn_limpar, sizing_mode="stretch_width"
                ),
                pn.Column(
                    self.window_slider, self.stat_select, sizing_mode="stretch_width"
                ),
                pn.Column(
                    self.cmap_select,
                    self.connection_status,
                    sizing_mode="stretch_width",
                ),
                sizing_mode="stretch_width",
            ),
            title="Controles de Visualização",
            header_color=PALETTE["superficie"],
            collapsible=True,
            sizing_mode="stretch_width",
        )

        return pn.Column(
            controls,
            self.plot_spectrum,
            pn.layout.Divider(),
            self.plot_freq_profile,
            pn.Row(
                self.plot_waterfall, self.plot_time_profile, sizing_mode="stretch_width"
            ),
            sizing_mode="stretch_width",
        )
