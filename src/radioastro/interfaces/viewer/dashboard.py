"""Visualizador em tempo real (Espectro e Waterfall)."""

from __future__ import annotations

import collections
import os
import random
from datetime import datetime
import numpy as np
import panel as pn
import holoviews as hv
from radioastro.interfaces.viewer.design_system import apply_plot_theme

pn.extension(notifications=True)
hv.extension("bokeh")


def load_toml_config(filepath: str) -> dict:
    """Carrega as configurações do settings.toml para ajustar as frequências."""
    if not os.path.exists(filepath):
        return {}
    settings = {}
    current_section = None
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or line.startswith(";"):
                    continue
                if line.startswith("[") and line.endswith("]"):
                    current_section = line[1:-1].strip()
                    settings[current_section] = {}
                elif "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip()
                    
                    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                        val = val[1:-1]
                    else:
                        try:
                            if "." in val:
                                val = float(val)
                            else:
                                val = int(val)
                        except ValueError:
                            pass
                    
                    if current_section:
                        settings[current_section][key] = val
                    else:
                        settings[key] = val
    except Exception:
        pass
    return settings


class Dashboard:

    def __init__(self) -> None:
        self.config_file = "settings.toml"
        self._load_instrument_settings()

        # --- Buffers Circulares ---
        # Mantém histórico para a cascata
        self.waterfall_matrix = np.full((self.n_steps, self.n_channels), -60.0, dtype=np.float32)
        self.time_stamps = [0.2 * i for i in range(self.n_steps)]
        
        # Histórico deslizante para a integração (média móvel)
        # 10s default com passos de 200ms = 50 amostras
        self.integration_buffer = collections.deque(maxlen=50)

        # --- Widgets ---
        self.window_slider = pn.widgets.IntSlider(
            name="Janela de Integração (s)", start=1, end=60, value=10, step=1
        )
        self.stat_select = pn.widgets.Select(
            name="Métrica de Integração", options=["Média", "Mediana"], value="Média"
        )
        self.cmap_select = pn.widgets.Select(
            name="Mapa de Cores (Cachoeira)",
            options=["viridis", "plasma", "inferno", "magma", "cividis"],
            value="viridis"
        )
        self.rfi_toggle = pn.widgets.Toggle(
            name="Simular RFI (Interferência)", value=True, button_type="danger"
        )
        self.btn_limpar = pn.widgets.Button(
            name="Limpar Histórico", button_type="warning", width=280
        )
        self.btn_toggle_stream = pn.widgets.Button(
            name="Iniciar Visualização", button_type="success", width=280
        )

        # --- Conectar Callbacks ---
        self.window_slider.param.watch(self._on_window_change, "value")
        self.cmap_select.param.watch(self._on_cmap_change, "value")
        self.btn_limpar.on_click(self._on_limpar)
        self.btn_toggle_stream.on_click(self._on_toggle_stream)

        # --- Streams do HoloViews ---
        # Envia dados: (freqs, live_spec, avg_spec)
        self.spectrum_stream = hv.streams.Pipe(data=(self.freqs, self.waterfall_matrix[-1, :], self.waterfall_matrix[-1, :]))
        # Envia dados: (freqs, times_seconds, matrix)
        self.waterfall_stream = hv.streams.Pipe(data=(self.freqs, self.time_stamps, self.waterfall_matrix))
        # Envia dados: (freqs, average_spectrum_profile)
        self.freq_profile_stream = hv.streams.Pipe(data=(self.freqs, self.waterfall_matrix[-1, :]))
        # Envia dados: (times_seconds, average_time_profile)
        self.time_profile_stream = hv.streams.Pipe(data=(self.time_stamps, self.waterfall_matrix[:, 0]))

        # --- Instanciar Plots Dinâmicos ---
        self._init_plots()

        # --- Loop Periódico ---
        self._periodic_cb = None
        self._streaming = False

    def _load_instrument_settings(self) -> None:
        """Carrega definições de frequência central e largura de banda do settings.toml ou usa padrões."""
        settings = load_toml_config(self.config_file)
        inst_conf = settings.get("instrument", {})
        proc_conf = settings.get("processing", {})

        freq_center = inst_conf.get("frequency_mhz", 1420.0)
        srate_mhz = inst_conf.get("sample_rate_mhz", 2.0)
        self.n_channels = int(proc_conf.get("fft_bins", 1024))
        
        # Define os limites do canal de frequência
        freq_min = freq_center - (srate_mhz / 2.0)
        freq_max = freq_center + (srate_mhz / 2.0)
        self.freqs = np.linspace(freq_min, freq_max, self.n_channels, dtype=np.float32)
        
        # Histórico de tempo fixo (150 linhas no Waterfall = 30s a 5Hz)
        self.n_steps = 150
        self.time_step_sec = 0.2

    def _init_plots(self) -> None:
        """Inicializa os objetos gráficos DynamicMap do HoloViews."""
        
        # 1. Espectro
        def make_spectrum(data):
            freqs, live, avg = data
            curve_live = hv.Curve((freqs, live), "Frequência (MHz)", "Potência (dB)", label="Instantâneo").opts(
                color="lightskyblue", alpha=0.4, line_width=1
            )
            curve_avg = hv.Curve((freqs, avg), "Frequência (MHz)", "Potência (dB)", label="Integrado").opts(
                color="#06b6d4", line_width=2.5
            )
            return (curve_live * curve_avg).opts(
                title="Espectro de Potência (Linha de Hidrogênio HI)",
                show_legend=True,
                responsive=True,
                height=300,
                ylim=(-75, -20),
                gridstyle={"grid_line_color": "#ececec"},
                show_grid=True,
                hooks=[apply_plot_theme]
            )

        self.plot_spectrum = hv.DynamicMap(make_spectrum, streams=[self.spectrum_stream])

        # 2. Waterfall Principal
        def make_waterfall(data):
            freqs, times, matrix = data
            bounds = (freqs[0], times[0], freqs[-1], times[-1])
            img = hv.Image(matrix, bounds=bounds, kdims=["Frequência (MHz)", "Tempo (s)"], vdims=["Intensidade (dB)"])
            return img.opts(
                cmap=self.cmap_select.value,
                colorbar=True,
                responsive=True,
                height=350,
                title="Cachoeira (Waterfall) ao Vivo",
                clim=(-70, -35),
                xlim=(freqs[0], freqs[-1]),
                hooks=[apply_plot_theme]
            )

        self.plot_waterfall = hv.DynamicMap(make_waterfall, streams=[self.waterfall_stream])

        # 3. Perfil Marginal de Frequência (Top)
        def make_freq_profile(data):
            freqs, profile = data
            return hv.Curve((freqs, profile), "Frequência (MHz)", "Intensidade Média (dB)").opts(
                color="#2ecc71",
                line_width=1.5,
                height=140,
                responsive=True,
                yaxis=None,
                xaxis=None,
                title="Perfil Espectral Médio",
                ylim=(-75, -20),
                hooks=[apply_plot_theme]
            )

        self.plot_freq_profile = hv.DynamicMap(make_freq_profile, streams=[self.freq_profile_stream])

        # 4. Perfil Marginal de Tempo (Right)
        def make_time_profile(data):
            times, profile = data
            # Plota Intensidade no eixo X e Tempo no eixo Y para alinhar com o Waterfall
            return hv.Curve((profile, times), "Intensidade Média (dB)", "Tempo (s)").opts(
                color="#e74c3c",
                line_width=1.5,
                width=220,
                height=350,
                xaxis=None,
                yaxis=None,
                title="Média Temporal",
                xlim=(-70, -35),
                hooks=[apply_plot_theme]
            )

        self.plot_time_profile = hv.DynamicMap(make_time_profile, streams=[self.time_profile_stream])

    def _on_window_change(self, event) -> None:
        """Recalcula o tamanho máximo do buffer circular de integração."""
        # Ticks a cada 200ms -> n_amostras = tempo_segundos / 0.2
        nova_capacidade = int(event.new / self.time_step_sec)
        # Recria o deque preservando o histórico existente
        self.integration_buffer = collections.deque(self.integration_buffer, maxlen=nova_capacidade)

    def _on_cmap_change(self, event) -> None:
        """Trigger manual de atualização do Waterfall para aplicar o novo colormap."""
        self.waterfall_stream.send((self.freqs, self.time_stamps, self.waterfall_matrix))

    def _on_limpar(self, event) -> None:
        """Zera os buffers históricos."""
        self.waterfall_matrix.fill(-60.0)
        self.integration_buffer.clear()
        self.waterfall_stream.send((self.freqs, self.time_stamps, self.waterfall_matrix))
        self.spectrum_stream.send((self.freqs, self.waterfall_matrix[-1, :], self.waterfall_matrix[-1, :]))
        self.freq_profile_stream.send((self.freqs, self.waterfall_matrix[-1, :]))
        self.time_profile_stream.send((self.time_stamps, self.waterfall_matrix[:, 0]))
        pn.state.notifications.info("Histórico de dados limpo com sucesso!")

    def _on_toggle_stream(self, event) -> None:
        """Inicia ou pausa o loop periódico de atualização."""
        if self._streaming:
            self._streaming = False
            self.btn_toggle_stream.name = "Retomar Visualização"
            self.btn_toggle_stream.button_type = "success"
            if self._periodic_cb:
                self._periodic_cb.stop()
                self._periodic_cb = None
            pn.state.notifications.warning("Streaming de dados pausado.")
        else:
            # Recarrega configurações do settings.toml caso tenham mudado
            self._load_instrument_settings()
            
            self._streaming = True
            self.btn_toggle_stream.name = "Pausar Visualização"
            self.btn_toggle_stream.button_type = "warning"
            
            # Adiciona o callback periódico no Panel (5 Hz)
            self._periodic_cb = pn.state.add_periodic_callback(
                self._update_data, period=int(self.time_step_sec * 1000)
            )
            pn.state.notifications.success("Streaming em tempo real iniciado!")

    def _update_data(self) -> None:
        """Gera espectros simulados (Mock) e atualiza os gráficos."""
        # 1. Simula Ruído de Fundo (Baseline -60 dB com flutuações)
        new_spectrum = np.random.normal(-60.0, 1.2, self.n_channels).astype(np.float32)
        
        # 2. Simula o pico da linha de hidrogênio (HI a 1420.4 MHz)
        # O pico terá intensidade variando de 8 a 15 dB acima do ruído térmico
        # e drift horizontal sutil
        target_hi = 1420.405
        # Encontra o índice da frequência HI
        hi_idx = np.argmin(np.abs(self.freqs - target_hi))
        
        # Se HI está dentro do nosso span de frequências, desenha o pico
        if self.freqs[0] <= target_hi <= self.freqs[-1]:
            # Desvio padrão de ~0.08 MHz para a banda do hidrogênio
            std_hi = 0.08
            amplitude = 12.0 + 2.0 * np.sin(datetime.now().timestamp() / 10.0)
            
            peak = amplitude * np.exp(-((self.freqs - target_hi) ** 2) / (2 * (std_hi ** 2)))
            new_spectrum += peak

        # 3. Simula interferência (RFI) ocasional se o toggle estiver ativo
        if self.rfi_toggle.value and random.random() < 0.08:
            # RFI forte e fina em 1419.5 MHz que dura 1 tick
            rfi_freq = 1419.50
            rfi_idx = np.argmin(np.abs(self.freqs - rfi_freq))
            if 0 <= rfi_idx < self.n_channels:
                new_spectrum[rfi_idx] += 30.0

        # 4. Atualiza os buffers deslizantes
        self.integration_buffer.append(new_spectrum)
        
        # Desloca a matriz do Waterfall para cima e insere o novo espectro na base
        self.waterfall_matrix = np.roll(self.waterfall_matrix, -1, axis=0)
        self.waterfall_matrix[-1, :] = new_spectrum

        # 5. Calcula o espectro médio integrado
        if self.stat_select.value == "Média":
            avg_spectrum = np.mean(self.integration_buffer, axis=0)
        else:
            avg_spectrum = np.median(self.integration_buffer, axis=0)

        # 6. Calcula os perfis marginais
        # Top profile: perfil de potência médio de cada canal de frequência ao longo do tempo do waterfall
        if self.stat_select.value == "Média":
            freq_profile = np.mean(self.waterfall_matrix, axis=0)
            time_profile = np.mean(self.waterfall_matrix, axis=1)
        else:
            freq_profile = np.median(self.waterfall_matrix, axis=0)
            time_profile = np.median(self.waterfall_matrix, axis=1)

        # 7. Dispara eventos de atualização para os streams do HoloViews
        self.spectrum_stream.send((self.freqs, new_spectrum, avg_spectrum))
        self.waterfall_stream.send((self.freqs, self.time_stamps, self.waterfall_matrix))
        self.freq_profile_stream.send((self.freqs, freq_profile))
        self.time_profile_stream.send((self.time_stamps, time_profile))

    def get_layout(self) -> pn.Column:
        """Monta o layout da aba de Gráficos em Tempo Real."""
        # Painel de controle horizontal no topo
        control_panel = pn.Card(
            pn.Row(
                pn.Column(self.btn_toggle_stream, self.btn_limpar, sizing_mode="stretch_width"),
                pn.Column(self.window_slider, self.stat_select, sizing_mode="stretch_width"),
                pn.Column(self.cmap_select, self.rfi_toggle, sizing_mode="stretch_width"),
                sizing_mode="stretch_width"
            ),
            title="Controles de Visualização",
            header_color="#f8fafc",
            collapsible=True,
            sizing_mode="stretch_width"
        )

        waterfall_row = pn.Row(
            self.plot_waterfall,
            self.plot_time_profile,
            sizing_mode="stretch_width"
        )

        layout = pn.Column(
            control_panel,
            self.plot_spectrum,
            pn.layout.Divider(),
            self.plot_freq_profile,
            waterfall_row,
            sizing_mode="stretch_width"
        )

        return layout
