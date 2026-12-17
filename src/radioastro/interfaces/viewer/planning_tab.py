"""Aba de Planejamento de Observação (Interface Panel)."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import astropy.units as u
import holoviews as hv
import numpy as np
import pandas as pd
import panel as pn
import yaml
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.time import Time

from radioastro.domain.shared.value_objects.observatory import Observatory
from radioastro.domain.shared.value_objects.time_range import TimeRange
from radioastro.infrastructure.adapters.skyfield_adapter import SkyfieldProvider
from radioastro.interfaces.viewer.config import (
    load_settings,
    site_settings,
    site_timezone,
    site_window,
)
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

# Inicializar extensões
pn.extension(sizing_mode="stretch_width")
hv.extension("bokeh")


def _geo():
    """Importa geoviews/cartopy só quando um mapa é construído.

    O import arrasta datashader e o catálogo de projeções (~1 s), o que não
    deve ser pago por quem só abre o console ou roda a suíte de testes.
    """
    import cartopy.crs as ccrs
    import geoviews as gv

    gv.extension("bokeh")
    return gv, ccrs


LOCAL_TZ = ZoneInfo("America/Recife")
PLOT_HEIGHT = 340
TIME_LABEL_COUNT = 8
# Meia-largura do frame polar (em graus): horizonte (raio 90) + rótulos externos.
POLAR_EXTENT = 112.0
SITE_MAP_WIDTH = 320
SITE_MAP_HEIGHT = 320
# Tamanho externo do plot do Mollweide (frame 2:1 + moldura)
MOLLWEIDE_WIDTH = 660
MOLLWEIDE_HEIGHT = 360
# Faixa reservada ao toolbar (hover + salvar PNG) acima do gráfico: o frame
# mantém a proporção original porque o toolbar não consome largura.
TOOLBAR_HEIGHT = 28
# Meia-largura do mapa do sítio (~6 km de extensão horizontal).
SITE_MAP_HALF_SPAN_M = 3000.0

# Nomes de dimensão exclusivos por gráfico: o HoloViews compartilha (linka)
# eixos entre plots que usam os mesmos kdims no mesmo documento, o que
# distorcia as escalas do polar e do Mollweide dentro do console.
POLAR_KDIMS = ["polar_u", "polar_v"]
SKY_KDIMS = ["sky_ra", "sky_dec"]
SITE_KDIMS = ["site_lon", "site_lat"]


def _hide_cartesian_grid(plot, element) -> None:
    """Remove a grade cartesiana do Bokeh (polar e mapas têm grade própria)."""
    for grid in plot.state.grid:
        grid.visible = False


def _square_plot_theme(plot, element) -> None:
    """Tema de gráficos com frame fixo e sem eixos cartesianos (polar)."""
    apply_plot_theme(plot, element)
    _hide_cartesian_grid(plot, element)


class PlanningTab:
    """Aba de Planejamento para o dashboard Panel."""

    def __init__(self, settings_path: str | None = None) -> None:
        self.provider = SkyfieldProvider()
        self.settings_path = settings_path
        self.settings = load_settings(settings_path)

        # 1. Componentes de Entrada (Widgets)
        self.observer_input = pn.widgets.TextInput(
            name="Observador", value="Raphael Ramos", placeholder="Seu nome"
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena/Corneta", value="Minihorn-01", placeholder="ID do hardware"
        )
        self.target_select = pn.widgets.Select(
            name="Alvo Astronômico",
            options=["Sun", "Moon", "Galactic Center", "Custom RA/Dec"],
            value="Sun",
        )
        self.custom_coords = pn.widgets.TextInput(
            name="Coordenadas Customizadas (RA:graus, DEC:graus)",
            value="ra:266.40, dec:-28.93",
            visible=False,
        )

        self.lat_input = pn.widgets.FloatInput(name="Latitude (graus)", value=-7.23)
        self.lon_input = pn.widgets.FloatInput(name="Longitude (graus)", value=-35.88)
        self.el_input = pn.widgets.FloatInput(name="Altitude (m)", value=550.0)

        # Datas e Horas: a posição e a janela vêm de ``[site]`` nas configurações
        # (evento atual), com o fuso do sítio.
        site = site_settings(self.settings)
        inicio, fim = site_window(self.settings)
        self.local_tz = site_timezone(self.settings)
        self.lat_input.value = float(site["latitude"])
        self.lon_input.value = float(site["longitude"])
        self.el_input.value = float(site["elevation_m"])
        self.start_date_picker = pn.widgets.DatetimePicker(name="Data/Hora de Início", value=inicio)
        self.end_date_picker = pn.widgets.DatetimePicker(name="Data/Hora de Fim", value=fim)
        self.interval_select = pn.widgets.Select(
            name="Intervalo de Amostragem",
            options={"5 minutos": 5, "15 minutos": 15, "30 minutos": 30, "1 hora": 60},
            value=15,
        )

        # Apontamento da antena: Alt/Az manuais e abertura de feixe (FWHM)
        self.pointing_alt = pn.widgets.FloatInput(
            name="Pointing Alt (graus)",
            value=90.0,
            step=0.5,
            start=0.0,
            end=90.0,
        )
        self.pointing_az = pn.widgets.FloatInput(
            name="Pointing Az (graus)",
            value=0.0,
            step=0.5,
            start=0.0,
            end=360.0,
        )
        self.fwhm_input = pn.widgets.FloatInput(
            name="FWHM do Feixe (graus)",
            value=12.0,
            step=0.5,
            start=0.5,
            end=30.0,
        )

        self.calculate_btn = pn.widgets.Button(name="Calcular Visibilidade", button_type="primary")

        # Configurar interatividade de visibilidade para coordenadas customizadas
        self.target_select.param.watch(self._toggle_custom_coords, "value")

        # 2. Componentes de Saída (Plots e Tabelas)
        self.plot_polar_pane = pn.pane.HoloViews(
            self._placeholder("Apontamento Alt/Az — aguardando cálculo...", square=True),
            sizing_mode="fixed",
            width=PLOT_HEIGHT,
            height=PLOT_HEIGHT,
        )
        self.plot_mollweide_pane = pn.pane.HoloViews(
            self._placeholder("Mapa equatorial (Mollweide) — aguardando cálculo..."),
            sizing_mode="fixed",
            width=MOLLWEIDE_WIDTH,
            height=MOLLWEIDE_HEIGHT + TOOLBAR_HEIGHT,
        )
        self.plot_site_pane = pn.pane.HoloViews(
            self._build_site_map(),
            sizing_mode="fixed",
            width=SITE_MAP_WIDTH,
            height=SITE_MAP_HEIGHT,
        )
        self.data_table = pn.widgets.Tabulator(
            pd.DataFrame(
                columns=[
                    "timestamp",
                    "altitude_deg",
                    "azimuth_deg",
                    "ra_deg",
                    "dec_deg",
                    "sun_separation_deg",
                    "is_observable",
                ]
            ),
            height=250,
            sizing_mode="stretch_width",
            layout="fit_columns",
            theme="default",
            show_index=False,
            disabled=True,
        )

        # Botão de Exportação
        self.export_btn = pn.widgets.FileDownload(
            callback=self._export_plan_yaml,
            filename="observation_plan.yaml",
            button_type="success",
            label="Exportar Plano de Observação (YAML)",
            disabled=True,
        )

        # Bind do clique de calcular
        self.calculate_btn.on_click(self._on_calculate)

        # Re-renderiza o apontamento quando Alt/Az/FWHM mudam
        for widget in (self.pointing_alt, self.pointing_az, self.fwhm_input):
            widget.param.watch(self._on_pointing_change, "value")

        # O sítio define o mapa OSM e a origem do referencial Alt/Az
        for widget in (self.lat_input, self.lon_input, self.el_input):
            widget.param.watch(self._on_location_change, "value")

        # Guardar resultado do último cálculo
        self.last_track = None
        self._last_df: pd.DataFrame | None = None
        self._last_obstime: Time | None = None

    @staticmethod
    def _placeholder(title: str, square: bool = False) -> hv.Scatter:
        """Elemento vazio exibido antes do primeiro cálculo."""
        options = {"title": title, "hooks": [apply_plot_theme], "axiswise": True}
        if square:
            options |= {
                "width": PLOT_HEIGHT,
                "height": PLOT_HEIGHT + TOOLBAR_HEIGHT,
                "tools": ["hover", "save"],
                "toolbar": "above",
                "xlim": (-POLAR_EXTENT, POLAR_EXTENT),
                "ylim": (-POLAR_EXTENT, POLAR_EXTENT),
                "xaxis": None,
                "yaxis": None,
                "hooks": [_square_plot_theme],
            }
        else:
            options |= {
                "width": MOLLWEIDE_WIDTH,
                "height": MOLLWEIDE_HEIGHT + TOOLBAR_HEIGHT,
                "tools": ["hover", "save"],
                "toolbar": "above",
                "xaxis": None,
                "yaxis": None,
            }
        return hv.Scatter([]).opts(**options)

    def _on_pointing_change(self, event: any) -> None:
        """Atualiza apenas os gráficos de apontamento (sem refazer a efeméride)."""
        if self._last_df is None or self._last_obstime is None:
            return
        self._render_sky_plots(self._last_df, self._last_obstime)

    def _on_location_change(self, event: any) -> None:
        """Reposiciona o mapa do sítio e recalcula o apontamento geométrico."""
        self.plot_site_pane.object = self._build_site_map()
        self._on_pointing_change(event)

    def _toggle_custom_coords(self, event: any) -> None:
        """Exibe/Oculta campo de coordenadas se 'Custom RA/Dec' for selecionado."""
        self.custom_coords.visible = event.new == "Custom RA/Dec"

    def _converter_para_utc(self, dt) -> Time:
        # Se vier string, converte para datetime
        if isinstance(dt, str):
            # .fromisoformat() aceita o formato que o Panel retorna, incluindo o offset -03:00
            dt = datetime.fromisoformat(dt)

        # Converte timezone para UTC
        if dt.tzinfo is not None:
            dt = dt.astimezone(UTC).replace(tzinfo=None)

        return Time(dt, scale="utc")

    def _on_calculate(self, event: any) -> None:
        """Callback executado ao clicar no botão Calcular."""
        self.calculate_btn.loading = True
        try:
            target = self.target_select.value
            if target == "Custom RA/Dec":
                target = self.custom_coords.value

            # Cria os objetos de tempo UTC a partir da interface
            start_time_utc = self._converter_para_utc(self.start_date_picker.value.isoformat())
            end_time_utc = self._converter_para_utc(self.end_date_picker.value.isoformat())

            # Calcula a trajetória usando o provedor Skyfield
            track = self.provider.calculate_track(
                target=target,
                observatory=Observatory(
                    lat=self.lat_input.value,
                    lon=self.lon_input.value,
                    height=self.el_input.value,
                ),
                time_range=TimeRange.from_astropy(
                    start=start_time_utc,
                    end=end_time_utc,
                    resolution=self.interval_select.value * 60,
                ),
            )

            self.last_track = track
            df = self._with_local_time(pd.DataFrame(track))

            # 1. e 2. Apontamento Alt/Az (polar) e mapa equatorial (Mollweide)
            self._last_df = df
            self._last_obstime = start_time_utc
            self._render_sky_plots(df, start_time_utc)

            # 3. Atualizar Tabela de Dados
            df_display = df[
                [
                    "timestamp",
                    "altitude_deg",
                    "azimuth_deg",
                    "ra_deg",
                    "dec_deg",
                    "sun_separation_deg",
                    "is_observable",
                ]
            ].copy()

            # Mantemos os numéricos puros como float
            for column in ("altitude_deg", "azimuth_deg", "ra_deg", "dec_deg"):
                df_display[column] = df_display[column].round(2)

            # CORREÇÃO: Transformamos os resultados mistos em Strings formatadas
            df_display["sun_separation_deg"] = df_display["sun_separation_deg"].apply(
                lambda x: f"{x:.2f}" if pd.notnull(x) else "—"
            )

            # Blindagem extra para os dados serem aceitos na tabela
            df_display["timestamp"] = df_display["timestamp"].astype(str)
            df_display["is_observable"] = df_display["is_observable"].apply(
                lambda x: "Sim" if x is True else "Não"
            )

            self.data_table.value = df_display.reset_index(drop=True)

            # Desbloquear Exportação
            self.export_btn.disabled = False

        except Exception as e:
            import traceback

            print("\n--- ERRO NO CÁLCULO DE VISIBILIDADE ---")
            traceback.print_exc()

            erro_titulo = f"Erro no cálculo: {e!s}"
            self.plot_polar_pane.object = self._placeholder(erro_titulo, square=True)
            self.plot_mollweide_pane.object = self._placeholder("Aguardando correção...")

        finally:
            self.calculate_btn.loading = False

    # -- apontamento -------------------------------------------------------

    def aplicar_settings(self, settings: dict) -> None:
        """Reaplica sítio e janela do evento (ao carregar uma configuração).

        Chamado pelo painel de controle quando uma configuração da suíte é
        carregada, para o planejamento e a carta celeste acompanharem sem
        precisar reiniciar o console.
        """
        self.settings = settings
        site = site_settings(settings)
        inicio, fim = site_window(settings)
        self.local_tz = site_timezone(settings)
        self.lat_input.value = float(site["latitude"])
        self.lon_input.value = float(site["longitude"])
        self.el_input.value = float(site["elevation_m"])
        self.start_date_picker.value = inicio
        self.end_date_picker.value = fim

    def _observatory_location(self) -> EarthLocation:
        return EarthLocation(
            lat=self.lat_input.value * u.deg,
            lon=self.lon_input.value * u.deg,
            height=self.el_input.value * u.m,
        )

    def _altaz_frame(self, obstime: Time) -> AltAz:
        return AltAz(obstime=obstime, location=self._observatory_location())

    @staticmethod
    def _polar_xy(altitude_deg, azimuth_deg) -> tuple[np.ndarray, np.ndarray]:
        """Projeta Alt/Az no plano polar: zênite no centro, Norte no topo."""
        radius = 90.0 - np.asarray(altitude_deg, dtype=float)
        theta = np.radians(np.asarray(azimuth_deg, dtype=float))
        return radius * np.sin(theta), radius * np.cos(theta)

    @staticmethod
    def _wrap_ra(ra_deg) -> np.ndarray:
        """Normaliza a RA para [-180, 180), domínio do Mollweide do GeoViews."""
        return (np.asarray(ra_deg, dtype=float) + 180.0) % 360.0 - 180.0

    @staticmethod
    def _split_ra_wrap(ra_deg, dec_deg) -> list[tuple[np.ndarray, np.ndarray]]:
        """Quebra a série em segmentos quando a RA cruza o meridiano de ±180°."""
        ra = np.asarray(ra_deg, dtype=float)
        dec = np.asarray(dec_deg, dtype=float)
        breaks = [*list(np.where(np.abs(np.diff(ra)) > 180.0)[0] + 1), len(ra)]
        segments: list[tuple[np.ndarray, np.ndarray]] = []
        start = 0
        for stop in breaks:
            if stop - start > 1:
                segments.append((ra[start:stop], dec[start:stop]))
            start = stop
        return segments

    def _polar_grid(self) -> list:
        """Grid completo do horizonte: elevacao 0-90 graus e azimute 0-360 graus."""
        angles = np.linspace(0.0, 2.0 * np.pi, 361)
        layers: list = []

        # Círculos de elevação (0° no horizonte, 90° no zênite)
        for altitude in range(0, 90, 15):
            radius = 90.0 - altitude
            major = altitude % 30 == 0
            layers.append(
                hv.Path(
                    (radius * np.sin(angles), radius * np.cos(angles)),
                    kdims=POLAR_KDIMS,
                ).opts(
                    color=PALETTE["grade"] if major else PALETTE["grade_fraca"],
                    line_width=1.3 if major else 0.8,
                )
            )

        # Raios de azimute a cada 30°, do zênite até o horizonte
        for azimuth in range(0, 360, 30):
            theta = np.radians(azimuth)
            major = azimuth % 90 == 0
            layers.append(
                hv.Path(
                    ([0.0, 90.0 * np.sin(theta)], [0.0, 90.0 * np.cos(theta)]),
                    kdims=POLAR_KDIMS,
                ).opts(
                    color=PALETTE["grade"] if major else PALETTE["grade_fraca"],
                    line_width=1.2 if major else 0.8,
                )
            )

        # Rótulos de elevação sobre o raio de 45° de azimute
        ring_x, ring_y, ring_text = [], [], []
        for altitude in (30, 60):
            radius = 90.0 - altitude
            ring_x.append(radius * np.sin(np.pi / 4))
            ring_y.append(radius * np.cos(np.pi / 4))
            ring_text.append(f"{altitude}°")
        layers.append(
            hv.Labels((ring_x, ring_y, ring_text), kdims=POLAR_KDIMS).opts(
                text_color=PALETTE["texto_suave"], text_font_size="7pt"
            )
        )

        # Pontos cardeais (com o azimute correspondente) fora do horizonte
        cardinal = {0: "N", 90: "E", 180: "S", 270: "W"}
        card_x, card_y, card_text = [], [], []
        deg_x, deg_y, deg_text = [], [], []
        for azimuth in range(0, 360, 30):
            theta = np.radians(azimuth)
            if azimuth in cardinal:
                card_x.append(106.0 * np.sin(theta))
                card_y.append(106.0 * np.cos(theta))
                card_text.append(f"{cardinal[azimuth]}\n{azimuth}°")
            else:
                deg_x.append(96.0 * np.sin(theta))
                deg_y.append(96.0 * np.cos(theta))
                deg_text.append(f"{azimuth}°")
        layers.append(
            hv.Labels((deg_x, deg_y, deg_text), kdims=POLAR_KDIMS).opts(
                text_color=PALETTE["texto_suave"],
                text_font_size="7pt",
                text_align="center",
            )
        )
        layers.append(
            hv.Labels((card_x, card_y, card_text), kdims=POLAR_KDIMS).opts(
                text_color=PALETTE["texto_suave"],
                text_font_size="9pt",
                text_font_style="bold",
                text_align="center",
            )
        )
        return layers

    def _pointing_altaz_ring(self, obstime: Time) -> tuple[np.ndarray, np.ndarray]:
        """Círculo do feixe (raio = FWHM/2) em torno do apontamento, em Alt/Az."""
        center = SkyCoord(
            alt=self.pointing_alt.value * u.deg,
            az=self.pointing_az.value * u.deg,
            frame=self._altaz_frame(obstime),
        )
        position_angle = np.linspace(0.0, 360.0, 145) * u.deg
        ring = center.directional_offset_by(position_angle, self.fwhm_input.value / 2.0 * u.deg)
        return ring.alt.deg, ring.az.deg

    def _pointing_radec(self, obstime: Time) -> tuple[float, float]:
        """Converte o apontamento Alt/Az para RA/Dec no instante de referência."""
        pointing = SkyCoord(
            alt=self.pointing_alt.value * u.deg,
            az=self.pointing_az.value * u.deg,
            frame=self._altaz_frame(obstime),
        ).transform_to("icrs")
        return float(pointing.ra.deg), float(pointing.dec.deg)

    def _pointing_radec_ring(self, ra_deg: float, dec_deg: float) -> tuple[np.ndarray, np.ndarray]:
        """Footprint do feixe (raio = FWHM/2) em torno do centro equatorial."""
        center = SkyCoord(ra=ra_deg * u.deg, dec=dec_deg * u.deg, frame="icrs")
        position_angle = np.linspace(0.0, 360.0, 145) * u.deg
        ring = center.directional_offset_by(position_angle, self.fwhm_input.value / 2.0 * u.deg)
        return ring.ra.deg, ring.dec.deg

    def _build_polar_plot(self, df: pd.DataFrame, obstime: Time) -> hv.Overlay:
        """Apontamento em projeção polar Alt/Az com horários locais hh:mm."""
        x, y = self._polar_xy(df["altitude_deg"], df["azimuth_deg"])
        df_polar = pd.DataFrame(
            {
                POLAR_KDIMS[0]: x,
                POLAR_KDIMS[1]: y,
                "hora": df["hora_local"].to_numpy(),
                "altitude": df["altitude_deg"].to_numpy(),
                "azimuth": df["azimuth_deg"].to_numpy(),
            }
        )

        layers = self._polar_grid()
        layers.append(
            hv.Path((x, y), kdims=POLAR_KDIMS).opts(
                color=PALETTE["acento_1"], line_width=1.5, alpha=0.45
            )
        )
        layers.append(
            hv.Points(df_polar, kdims=POLAR_KDIMS, vdims=["hora", "altitude", "azimuth"]).opts(
                color=PALETTE["acento_1"],
                size=6,
                tools=["hover"],
                hover_tooltips=[
                    ("Hora", "@hora"),
                    ("Alt", "@altitude{0.0} deg"),
                    ("Az", "@azimuth{0.0} deg"),
                ],
            )
        )

        step = max(1, int(np.ceil(len(df_polar) / TIME_LABEL_COUNT)))
        label_idx = np.arange(0, len(df_polar), step)
        layers.append(
            hv.Labels(
                (x[label_idx], y[label_idx], df_polar["hora"].to_numpy()[label_idx]),
                kdims=POLAR_KDIMS,
            ).opts(
                text_color=PALETTE["texto_suave"],
                text_font_size="8pt",
                text_align="center",
                yoffset=10,
            )
        )

        beam_alt, beam_az = self._pointing_altaz_ring(obstime)
        beam_x, beam_y = self._polar_xy(beam_alt, beam_az)
        center_x, center_y = self._polar_xy([self.pointing_alt.value], [self.pointing_az.value])
        layers.append(
            hv.Path((beam_x, beam_y), kdims=POLAR_KDIMS).opts(
                color=PALETTE["secundaria"], line_width=2.0, line_dash="dashed"
            )
        )
        layers.append(
            hv.Points((center_x, center_y), kdims=POLAR_KDIMS).opts(
                color=PALETTE["secundaria"], size=10, marker="cross"
            )
        )

        return hv.Overlay(layers).opts(
            # Não compartilhar eixos com os outros gráficos do console
            axiswise=True,
            # Limites simétricos + moldura quadrada garantem 1:1 sem distorção
            xlim=(-POLAR_EXTENT, POLAR_EXTENT),
            ylim=(-POLAR_EXTENT, POLAR_EXTENT),
            xaxis=None,
            yaxis=None,
            width=PLOT_HEIGHT,
            height=PLOT_HEIGHT + TOOLBAR_HEIGHT,
            tools=["hover", "save"],
            toolbar="above",
            # Moldura quadrada + limites simétricos => aspect 1:1
            hooks=[_square_plot_theme],
        )

    def _build_site_map(self) -> hv.Overlay:
        gv, ccrs = _geo()
        """Mapa OSM do sítio do radiotelescópio, centrado nas coordenadas atuais."""
        lon = float(self.lon_input.value)
        lat = float(self.lat_input.value)
        mercator = ccrs.GOOGLE_MERCATOR
        east, north = mercator.transform_point(lon, lat, ccrs.PlateCarree())
        # Mantém a mesma escala nos dois eixos (tiles não podem ser esticados)
        half_east = SITE_MAP_HALF_SPAN_M
        half_north = half_east * SITE_MAP_HEIGHT / SITE_MAP_WIDTH

        site = pd.DataFrame(
            {
                SITE_KDIMS[0]: [lon],
                SITE_KDIMS[1]: [lat],
                "Sitio": [f"{lat:+.4f}°, {lon:+.4f}°"],
            }
        )
        tiles = gv.tile_sources.OSM.opts(
            xaxis=None,
            yaxis=None,
            tools=["pan", "wheel_zoom", "reset"],
        )
        marker = gv.Points(site, kdims=SITE_KDIMS, vdims=["Sitio"]).opts(
            color=PALETTE["secundaria"],
            line_color=PALETTE["texto"],
            line_width=1.5,
            size=14,
            marker="triangle",
            tools=["hover"],
            hover_tooltips=[("Sítio", "@Sitio")],
        )
        halo = gv.Points(site, kdims=SITE_KDIMS).opts(
            color=PALETTE["secundaria"],
            alpha=0.25,
            size=36,
            marker="circle",
        )

        return (tiles * halo * marker).opts(
            axiswise=True,
            width=SITE_MAP_WIDTH,
            height=SITE_MAP_HEIGHT,
            toolbar=None,
            xlim=(east - half_east, east + half_east),
            ylim=(north - half_north, north + half_north),
            hooks=[apply_plot_theme, _hide_cartesian_grid],
        )

    def _build_mollweide_plot(self, df: pd.DataFrame, obstime: Time) -> hv.Overlay:
        gv, ccrs = _geo()
        """Trajetória equatorial em projeção Mollweide (GeoViews)."""
        projection = ccrs.Mollweide()
        ra = self._wrap_ra(df["ra_deg"])
        dec = df["dec_deg"].to_numpy()

        layers = [
            gv.feature.grid().opts(
                projection=projection,
                color=PALETTE["grade_fraca"],
                line_width=1,
            )
        ]
        for seg_ra, seg_dec in self._split_ra_wrap(ra, dec):
            layers.append(
                gv.Path((seg_ra, seg_dec), kdims=SKY_KDIMS).opts(
                    projection=projection,
                    color=PALETTE["acento_1"],
                    line_width=2.0,
                    alpha=0.75,
                )
            )

        df_equatorial = pd.DataFrame(
            {SKY_KDIMS[0]: ra, SKY_KDIMS[1]: dec, "hora": df["hora_local"].to_numpy()}
        )
        layers.append(
            gv.Points(df_equatorial, kdims=SKY_KDIMS, vdims=["hora"]).opts(
                projection=projection,
                color=PALETTE["acento_1"],
                line_color=PALETTE["texto"],
                line_width=1,
                size=8,
                tools=["hover"],
                hover_tooltips=[
                    ("Hora", "@hora"),
                    ("RA", "@ra{0.00} deg"),
                    ("Dec", "@dec{0.00} deg"),
                ],
            )
        )

        # Horários (hh:mm) espaçados junto aos pontos do alvo
        step = max(1, int(np.ceil(len(df_equatorial) / TIME_LABEL_COUNT)))
        label_idx = np.arange(0, len(df_equatorial), step)
        layers.append(
            gv.Labels(
                pd.DataFrame(
                    {
                        SKY_KDIMS[0]: ra[label_idx],
                        SKY_KDIMS[1]: dec[label_idx],
                        "hora": df_equatorial["hora"].to_numpy()[label_idx],
                    }
                ),
                kdims=SKY_KDIMS,
                vdims=["hora"],
            ).opts(
                projection=projection,
                text_color=PALETTE["texto_suave"],
                text_font_size="7pt",
                text_align="center",
                yoffset=10,
            )
        )

        beam_ra, beam_dec = self._pointing_radec(obstime)
        ring_ra, ring_dec = self._pointing_radec_ring(beam_ra, beam_dec)
        for seg_ra, seg_dec in self._split_ra_wrap(self._wrap_ra(ring_ra), ring_dec):
            layers.append(
                gv.Path((seg_ra, seg_dec), kdims=SKY_KDIMS).opts(
                    projection=projection,
                    color=PALETTE["secundaria"],
                    line_width=2.0,
                )
            )
        layers.append(
            gv.Points((self._wrap_ra([beam_ra]), [beam_dec]), kdims=SKY_KDIMS).opts(
                projection=projection,
                color=PALETTE["secundaria"],
                size=10,
                marker="cross",
            )
        )

        return hv.Overlay(layers).opts(
            projection=projection,
            global_extent=True,
            width=MOLLWEIDE_WIDTH,
            height=MOLLWEIDE_HEIGHT + TOOLBAR_HEIGHT,
            # Limites da projeção (elipse 2:1) fixam a escala dos dois eixos;
            # data_aspect desligado porque o GeoViews expande as faixas sozinho
            xlim=tuple(projection.x_limits),
            ylim=tuple(projection.y_limits),
            tools=["hover", "save"],
            toolbar="above",
            data_aspect=None,
            # Não compartilha eixos com outros gráficos do console
            axiswise=True,
            shared_axes=False,
            # Sem eixos/moldura: nenhuma margem extra pode esmagar a elipse
            xaxis=None,
            yaxis=None,
            border=0,
            hooks=[apply_plot_theme, _hide_cartesian_grid],
        )

    def _with_local_time(self, df: pd.DataFrame) -> pd.DataFrame:
        """Garante a coluna ``hora_local`` (hh:mm) usada nos rótulos dos gráficos."""
        if "hora_local" in df.columns:
            return df
        df = df.copy()
        timestamp = pd.to_datetime(df["timestamp"], utc=True)
        fuso = getattr(self, "local_tz", LOCAL_TZ)
        df["hora_local"] = timestamp.dt.tz_convert(fuso).dt.strftime("%H:%M")
        return df

    def _render_sky_plots(self, df: pd.DataFrame, obstime: Time) -> None:
        """Atualiza os painéis de apontamento polar e equatorial."""
        df = self._with_local_time(df)
        self.plot_polar_pane.object = self._build_polar_plot(df, obstime)
        self.plot_mollweide_pane.object = self._build_mollweide_plot(df, obstime)

    def _export_plan_yaml(self) -> bytes:
        """Gera o arquivo YAML do plano de observação para download."""
        if not self.last_track:
            return io.BytesIO(b"")

        # Converte tipos numpy para Python nativo
        def converter(obj):
            if hasattr(obj, "item"):  # numpy scalar
                return obj.item()
            return obj

        track_limpo = [{k: converter(v) for k, v in ponto.items()} for ponto in self.last_track]

        plan_data = {
            "plan_id": f"plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "target": (
                self.target_select.value
                if self.target_select.value != "Custom RA/Dec"
                else self.custom_coords.value
            ),
            "observer": self.observer_input.value,
            "antenna": self.antenna_input.value,
            "start_time": self.start_date_picker.value.isoformat(),
            "end_time": self.end_date_picker.value.isoformat(),
            "frequency_hz": 1420405751.78,  # Linha de 21cm de HI por padrão
            "location": {
                "latitude": self.lat_input.value,
                "longitude": self.lon_input.value,
                "elevation": self.el_input.value,
            },
            "pointing": {
                "altitude_deg": self.pointing_alt.value,
                "azimuth_deg": self.pointing_az.value,
                "fwhm_deg": self.fwhm_input.value,
            },
            "track": track_limpo,
        }

        yaml_str = yaml.dump(plan_data, default_flow_style=False, allow_unicode=True)
        return io.BytesIO(yaml_str.encode("utf-8"))

    def get_layout(self) -> pn.Row:
        """Retorna o layout completo da aba de planejamento para renderização."""
        sidebar = pn.Card(
            self.observer_input,
            self.antenna_input,
            self.target_select,
            self.custom_coords,
            pn.layout.Divider(),
            self.lat_input,
            self.lon_input,
            self.el_input,
            pn.layout.Divider(),
            pn.pane.Markdown("##### Apontamento"),
            self.pointing_alt,
            self.pointing_az,
            self.fwhm_input,
            pn.layout.Divider(),
            self.start_date_picker,
            self.end_date_picker,
            self.interval_select,
            self.calculate_btn,
            self.export_btn,
            title="Parâmetros de Entrada",
            header_color=PALETTE["superficie"],
            collapsible=True,
            collapsed=False,
            width=320,
        )

        # Mapa do sítio e polar lado a lado (cabe na coluna sem esmagar)
        pointing_row = pn.Row(
            self.plot_site_pane,
            self.plot_polar_pane,
            align="center",
        )

        mollweide_row = pn.Row(self.plot_mollweide_pane)

        main_content = pn.Column(
            pn.pane.Markdown("### Sítio e Apontamento Alt/Az"),
            pointing_row,
            pn.pane.Markdown("### Mapa Equatorial (Mollweide RA/Dec)"),
            mollweide_row,
            pn.pane.Markdown("### Tabela de Posições Calculadas"),
            self.data_table,
            sizing_mode="stretch_width",
        )

        return pn.Row(sidebar, main_content, sizing_mode="stretch_width")
