"""Visualizador de Apontamento em Coordenadas Galácticas (Sky Map)."""

from __future__ import annotations

import os
from datetime import datetime, timedelta
import numpy as np
import panel as pn
import holoviews as hv
import astropy.units as u
from astropy.coordinates import EarthLocation, AltAz, SkyCoord
from astropy.time import Time

pn.extension(notifications=True)
hv.extension("bokeh")


def load_toml_config(filepath: str) -> dict:
    """Carrega as configurações do settings.toml para ajustar localizações padrão."""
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


class SkyMapViewer:

    def __init__(self) -> None:
        self.config_file = "settings.toml"
        
        # Fontes de rádio brilhantes fixas (coordenadas ICRS e conversão para galácticas)
        self.fixed_sources = {
            "Sagittarius A* (Centro Galático)": SkyCoord(l=0*u.deg, b=0*u.deg, frame="galactic"),
            "Cassiopeia A (Supernova)": SkyCoord(ra=350.85*u.deg, dec=58.815*u.deg, frame="icrs").transform_to("galactic"),
            "Cygnus A (Galáxia Rádio)": SkyCoord(ra=299.868*u.deg, dec=40.734*u.deg, frame="icrs").transform_to("galactic"),
            "Taurus A (Crab Nebula)": SkyCoord(ra=83.633*u.deg, dec=22.014*u.deg, frame="icrs").transform_to("galactic")
        }

        # Carrega dados padrão
        settings = load_toml_config(self.config_file)
        inst_conf = settings.get("instrument", {})
        
        # Padrões geográficos
        self.default_lat = -7.23
        self.default_lon = -35.88
        self.default_height = 550.0

        # --- Widgets ---
        self.lat_input = pn.widgets.FloatInput(
            name="Latitude (graus)", value=self.default_lat, step=0.01, start=-90.0, end=90.0
        )
        self.lon_input = pn.widgets.FloatInput(
            name="Longitude (graus)", value=self.default_lon, step=0.01, start=-180.0, end=360.0
        )
        self.el_input = pn.widgets.FloatInput(
            name="Altitude (m)", value=self.default_height, step=1.0, start=0.0
        )
        
        self.pointing_el = pn.widgets.FloatInput(
            name="Elevação de Apontamento (graus)", value=90.0, step=0.5, start=10.0, end=90.0
        )
        self.pointing_az = pn.widgets.FloatInput(
            name="Azimute de Apontamento (graus)", value=0.0, step=0.5, start=0.0, end=360.0
        )
        
        self.beam_width_input = pn.widgets.FloatInput(
            name="Abertura do Feixe - FWHM (graus)", value=12.0, step=0.5, start=1.0, end=30.0
        )
        
        self.show_sun = pn.widgets.Toggle(
            name="Exibir Sol", value=True, button_type="light"
        )
        self.show_moon = pn.widgets.Toggle(
            name="Exibir Lua", value=True, button_type="light"
        )
        self.show_sources = pn.widgets.Toggle(
            name="Exibir Fontes Rádio", value=True, button_type="light"
        )
        
        # Painel de coordenadas no menu lateral
        self.coord_display = pn.pane.Markdown(
            self._get_coordinates_markdown(), width=280
        )
        
        # --- Pipe do HoloViews ---
        # Envia dados: (sun_pos, moon_pos, sources_pos, pointing_pos, pointing_circle, track_path)
        self.map_stream = hv.streams.Pipe(data=self._calculate_map_data())

        # --- Plots ---
        self._init_plots()

        # --- Loop de Atualização Automática ---
        self._periodic_cb = None
        self.btn_auto_update = pn.widgets.Button(
            name="Iniciar Rastreamento ao Vivo", button_type="success", width=280
        )
        self.btn_auto_update.on_click(self._on_toggle_update)

        # Atualiza a interface quando parâmetros manuais mudam
        self.lat_input.param.watch(self._on_parameter_change, "value")
        self.lon_input.param.watch(self._on_parameter_change, "value")
        self.el_input.param.watch(self._on_parameter_change, "value")
        self.pointing_el.param.watch(self._on_parameter_change, "value")
        self.pointing_az.param.watch(self._on_parameter_change, "value")
        self.beam_width_input.param.watch(self._on_parameter_change, "value")
        self.show_sun.param.watch(self._on_parameter_change, "value")
        self.show_moon.param.watch(self._on_parameter_change, "value")
        self.show_sources.param.watch(self._on_parameter_change, "value")

    def _init_plots(self) -> None:
        """Inicializa a visualização do mapa celeste galáctico."""
        
        def make_map(data):
            sun_pos, moon_pos, sources, pointing, circle, track = data
            
            # Linha de referência do plano galáctico (b=0)
            galactic_plane = hv.HLine(0).opts(color="gray", line_dash="dashed", line_width=1.5)
            
            plots = [galactic_plane]
            
            # 1. Caminho de varredura (Sweep 24h)
            if len(track[0]) > 0:
                # Plota como pontos pequenos dispersos para lidar melhor com o wrap de longitude
                sweep_plot = hv.Scatter((track[0], track[1]), label="Varredura (24h)").opts(
                    color="cyan", size=2, alpha=0.6
                )
                plots.append(sweep_plot)
                
            # 2. Fontes de Rádio
            if self.show_sources.value and len(sources) > 0:
                l_src, b_src, names = zip(*sources)
                sources_plot = hv.Scatter((l_src, b_src), label="Fontes Rádio").opts(
                    color="orange", size=8, marker="triangle", tools=["hover"]
                )
                # Adiciona etiquetas de texto para as fontes
                labels = hv.Labels((l_src, b_src, names)).opts(
                    text_font_size="8pt", text_color="white", yoffset=4
                )
                plots.append(sources_plot * labels)
                
            # 3. Sol
            if self.show_sun.value and sun_pos is not None:
                sun_plot = hv.Scatter(([sun_pos[0]], [sun_pos[1]]), label="Sol").opts(
                    color="yellow", size=12, marker="circle", line_color="orange", line_width=1.5
                )
                plots.append(sun_plot)
                
            # 4. Lua
            if self.show_moon.value and moon_pos is not None:
                moon_plot = hv.Scatter(([moon_pos[0]], [moon_pos[1]]), label="Lua").opts(
                    color="lightgray", size=10, marker="circle"
                )
                plots.append(moon_plot)
                
            # 5. Feixe da Antena (Apontamento Atual)
            if pointing is not None:
                pointing_center = hv.Scatter(([pointing[0]], [pointing[1]]), label="Centro do Feixe").opts(
                    color="red", size=10, marker="cross"
                )
                # Círculo representativo do feixe (FWHM)
                beam_circle = hv.Path((circle[0], circle[1])).opts(
                    color="red", line_width=2, line_dash="solid"
                )
                plots.append(pointing_center * beam_circle)

            # Combina tudo e configura a visualização
            return hv.Overlay(plots).opts(
                title="Apontamento da Corneta em Coordenadas Galácticas",
                responsive=True,
                height=450,
                xlim=(0, 360),
                ylim=(-90, 90),
                xlabel="Longitude Galáctica l (graus)",
                ylabel="Latitude Galáctica b (graus)",
                show_grid=True,
                gridstyle={"grid_line_color": "#444444"},
                background_fill_color="#1e1e1e"
            )

        self.plot_map = hv.DynamicMap(make_map, streams=[self.map_stream])

    def _calculate_map_data(self) -> tuple:
        """Realiza os cálculos astrométricos de conversão de coordenadas."""
        lat = self.lat_input.value
        lon = self.lon_input.value
        height = self.el_input.value
        alt = self.pointing_el.value
        az = self.pointing_az.value
        beam_radius = self.beam_width_input.value / 2.0
        
        loc = EarthLocation(lat=lat*u.deg, lon=lon*u.deg, height=height*u.m)
        obstime = Time.now()
        
        # 1. Apontamento Atual
        altaz_frame = AltAz(obstime=obstime, location=loc)
        pointing_altaz = SkyCoord(alt=alt*u.deg, az=az*u.deg, frame=altaz_frame)
        pointing_gal = pointing_altaz.transform_to("galactic")
        l_pt = pointing_gal.l.degree
        b_pt = pointing_gal.b.degree
        
        # 2. Círculo do Feixe
        theta = np.linspace(0, 2*np.pi, 100)
        x_circle = l_pt + beam_radius * np.cos(theta)
        y_circle = b_pt + beam_radius * np.sin(theta)
        # Limita latitude aos polos
        y_circle = np.clip(y_circle, -90, 90)
        
        # 3. Varredura de Varimento (Transit Sweep) de 24h
        times = obstime + np.linspace(0, 24, 144) * u.hour
        sweep_altaz = SkyCoord(alt=alt*u.deg, az=az*u.deg, frame=AltAz(obstime=times, location=loc))
        sweep_gal = sweep_altaz.transform_to("galactic")
        l_sweep = sweep_gal.l.degree
        b_sweep = sweep_gal.b.degree
        
        # 4. Sol e Lua
        # Usamos aproximação rápida via Astropy para evitar downloads de efemérides
        from astropy.coordinates import get_sun, get_body
        try:
            sun_gal = get_sun(obstime).transform_to("galactic")
            sun_pos = (sun_gal.l.degree, sun_gal.b.degree)
        except Exception:
            sun_pos = None
            
        try:
            # Moon usa modelo analítico offline interno do astropy
            moon_gal = get_body("moon", obstime).transform_to("galactic")
            moon_pos = (moon_gal.l.degree, moon_gal.b.degree)
        except Exception:
            moon_pos = None
            
        # 5. Fontes de Rádio Brilhantes
        sources_list = []
        if self.show_sources.value:
            for name, coord in self.fixed_sources.items():
                sources_list.append((coord.l.degree, coord.b.degree, name.split(" ")[0]))
                
        return (sun_pos, moon_pos, sources_list, (l_pt, b_pt), (x_circle, y_circle), (l_sweep, b_sweep))

    def _get_coordinates_markdown(self) -> str:
        """Gera a string Markdown com o resumo das coordenadas atuais."""
        lat = self.lat_input.value
        lon = self.lon_input.value
        height = self.el_input.value
        alt = self.pointing_el.value
        az = self.pointing_az.value
        
        loc = EarthLocation(lat=lat*u.deg, lon=lon*u.deg, height=height*u.m)
        obstime = Time.now()
        
        altaz_frame = AltAz(obstime=obstime, location=loc)
        pointing_altaz = SkyCoord(alt=alt*u.deg, az=az*u.deg, frame=altaz_frame)
        
        # Converte para equatorial (ICRS)
        pointing_icrs = pointing_altaz.transform_to("icrs")
        ra_hours = pointing_icrs.ra.hour
        dec_deg = pointing_icrs.dec.degree
        
        # Converte para galáctico
        pointing_gal = pointing_altaz.transform_to("galactic")
        l_deg = pointing_gal.l.degree
        b_deg = pointing_gal.b.degree
        
        return f"""
### Apontamento do Feixe

**Coordenadas Locais (Alt/Az):**
* Elevação: {alt:.2f}°
* Azimute: {az:.2f}°

**Coordenadas Equatoriais (ICRS):**
* Ascensão Reta (RA): {ra_hours:.4f}h
* Declinação (Dec): {dec_deg:.4f}°

**Coordenadas Galácticas:**
* Longitude (l): {l_deg:.4f}°
* Latitude (b): {b_deg:.4f}°

**Tempo da Observação:**
* Local: {datetime.now().strftime('%H:%M:%S')}
* UTC: {obstime.utc.datetime.strftime('%H:%M:%S')}
"""

    def _on_parameter_change(self, event) -> None:
        """Callback acionado ao alterar os parâmetros do formulário."""
        data = self._calculate_map_data()
        self.map_stream.send(data)
        self.coord_display.object = self._get_coordinates_markdown()

    def _on_toggle_update(self, event) -> None:
        """Ativa ou desativa o loop de atualização em tempo real do apontamento celeste."""
        if self._periodic_cb:
            self._periodic_cb.stop()
            self._periodic_cb = None
            self.btn_auto_update.name = "Iniciar Rastreamento ao Vivo"
            self.btn_auto_update.button_type = "success"
            pn.state.notifications.warning("Rastreamento celeste ao vivo pausado.")
        else:
            self.btn_auto_update.name = "Pausar Rastreamento ao Vivo"
            self.btn_auto_update.button_type = "warning"
            # Atualiza a cada 2 segundos (2000ms)
            self._periodic_cb = pn.state.add_periodic_callback(
                self._live_update, period=2000
            )
            pn.state.notifications.success("Rastreamento celeste ao vivo iniciado!")

    def _live_update(self) -> None:
        """Método chamado pelo callback periódico para atualizar o apontamento."""
        data = self._calculate_map_data()
        self.map_stream.send(data)
        self.coord_display.object = self._get_coordinates_markdown()

    def get_layout(self) -> pn.Row:
        """Retorna o layout completo da aba do Sky Map para renderização."""
        sidebar = pn.Card(
            self.btn_auto_update,
            pn.layout.Divider(),
            self.lat_input,
            self.lon_input,
            self.el_input,
            pn.layout.Divider(),
            self.pointing_el,
            self.pointing_az,
            self.beam_width_input,
            pn.layout.Divider(),
            self.show_sun,
            self.show_moon,
            self.show_sources,
            pn.layout.Divider(),
            self.coord_display,
            title="Parâmetros de Apontamento",
            header_background="#2c3e50",
            header_color="white",
            collapsible=False,
            width=320
        )
        
        main_content = pn.Column(
            pn.pane.Markdown("# Projeção Celeste em Coordenadas Galácticas"),
            self.plot_map,
            sizing_mode="stretch_width"
        )
        
        return pn.Row(sidebar, main_content, sizing_mode="stretch_width")
