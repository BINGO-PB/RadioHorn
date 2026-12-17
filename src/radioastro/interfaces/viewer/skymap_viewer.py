"""Visualizador de Apontamento em Coordenadas Galácticas (Sky Map)."""

from datetime import datetime, timedelta
from functools import partial

import astropy.units as u
import holoviews as hv
import numpy as np
import panel as pn
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.time import Time
from holoviews.streams import Pipe

from radioastro.application.hi_simulation import simular_espectro_hi
from radioastro.domain.simulation import EspectroSimulado
from radioastro.domain.simulation.models import (
    TRIPLETO_HI_MHZ,
    VELOCIDADE_DA_LUZ_KM_S,
)
from radioastro.interfaces.viewer.config import (
    load_settings,
    site_settings,
    site_timezone,
    site_window,
)
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

pn.extension(notifications=True)
hv.extension("bokeh")

_TAG_EIXO_VELOCIDADE = "eixo_velocidade"
"""Marca o eixo superior para não ser criado duas vezes no mesmo frame."""

_ALTURA_ESPECTRO = 520
"""Altura reservada para o gráfico do espectro (o plot em si é responsivo)."""


def _faixa_do_elemento(element) -> tuple[float, float] | None:
    """``(f_min, f_max)`` do espectro: a faixa da kdim ou os próprios valores.

    Num ``Overlay`` as ``kdims`` do agregado vêm vazias (e ``dimension_values``
    mistura as camadas por posição), então a primeira camada é a referência.
    """
    alvo = element
    try:
        if isinstance(element, hv.Overlay):
            alvo = element.get(0)
    except Exception:
        alvo = element
    try:
        intervalo = alvo.kdims[0].range
        if intervalo and intervalo[0] is not None and intervalo[1] is not None:
            return float(intervalo[0]), float(intervalo[1])
    except Exception:
        pass
    try:
        amostra = np.asarray(alvo.dimension_values(0), dtype=float)
        finitos = amostra[np.isfinite(amostra)]
        if finitos.size:
            return float(finitos.min()), float(finitos.max())
    except Exception:
        return None
    return None


def _hook_eixo_de_velocidade(plot, element, faixa_dados=None) -> None:
    """Desenha o eixo superior em velocidade LSR, ligado ao eixo de frequência.

    O HoloViews não tem eixo secundário, mas o Bokeh aceita um ``LinearAxis``
    sobre um ``Range1d`` extra. Como ``v = c (1 - f / f0)`` é linear (e
    decrescente), basta manter esse intervalo igual à conversão dos extremos da
    frequência: um ``CustomJS`` refaz a conta sempre que o usuário dá zoom.

    A faixa dos dados vem por ``partial`` (ver :meth:`SkyMapViewer._plot_espectro`):
    deduzi-la do ``element`` não é confiável, porque num ``Overlay`` a dimensão 0
    agregada pode misturar as camadas e devolver algo como ``(0, 1422)`` — foi o
    que esticou o eixo para 0–1400 MHz.
    """
    from bokeh.models import CustomJS, LinearAxis, Range1d

    estado = plot.state
    faixa = estado.x_range
    if not hasattr(faixa, "start") or not hasattr(faixa, "end"):
        return  # DataRange1d: sem extremos explícitos não há como sincronizar

    dados = faixa_dados if faixa_dados is not None else _faixa_do_elemento(element)
    if dados is None:
        return  # estado vazio: sem espectro não há eixo de velocidade

    # A faixa é reaplicada sempre que o intervalo atual difere dos dados: o
    # ``x_range`` pode ser recriado (exportação do Panel, troca de espectro) sem
    # que o modelo do plot mude, e um guard por atributo deixava o eixo em 0..1.
    # Comparar os valores é idempotente: com a faixa já correta nada acontece e
    # o zoom do usuário sobrevive até o próximo espectro.
    atual = (float(faixa.start), float(faixa.end))
    if atual != (float(dados[0]), float(dados[1])):
        faixa.start, faixa.end = dados
    estado._faixa_do_espectro = dados
    if not (faixa.end > faixa.start):
        return

    def em_velocidade(frequencia: float) -> float:
        return VELOCIDADE_DA_LUZ_KM_S * (1.0 - frequencia / TRIPLETO_HI_MHZ)

    extra = estado.extra_x_ranges.get(_TAG_EIXO_VELOCIDADE)
    if extra is None:
        extra = Range1d(start=em_velocidade(faixa.start), end=em_velocidade(faixa.end))
        estado.extra_x_ranges = {**estado.extra_x_ranges, _TAG_EIXO_VELOCIDADE: extra}
        eixo = LinearAxis(
            x_range_name=_TAG_EIXO_VELOCIDADE,
            axis_label="Velocidade LSR (km/s)",
            tags=[_TAG_EIXO_VELOCIDADE],
        )
        estado.add_layout(eixo, "above")
        callback = CustomJS(
            args={"freq": faixa, "vel": extra},
            code=(
                f"const c = {VELOCIDADE_DA_LUZ_KM_S}, f0 = {TRIPLETO_HI_MHZ};"
                "vel.start = c * (1 - freq.start / f0);"
                "vel.end = c * (1 - freq.end / f0);"
            ),
        )
        faixa.js_on_change("start", callback)
        faixa.js_on_change("end", callback)
    else:  # o mesmo plot recebeu outro espectro: acompanha os novos extremos
        extra.start = em_velocidade(faixa.start)
        extra.end = em_velocidade(faixa.end)


class SkyMapViewer:
    def __init__(self, settings_path: str | None = None) -> None:
        self.config_file = settings_path

        # Fontes de rádio brilhantes fixas (coordenadas ICRS e conversão para galácticas)
        self.fixed_sources = {
            "Sagittarius A* (Centro Galático)": SkyCoord(
                l=0 * u.deg, b=0 * u.deg, frame="galactic"
            ),
            "Cassiopeia A (Supernova)": SkyCoord(
                ra=350.85 * u.deg, dec=58.815 * u.deg, frame="icrs"
            ).transform_to("galactic"),
            "Cygnus A (Galáxia Rádio)": SkyCoord(
                ra=299.868 * u.deg, dec=40.734 * u.deg, frame="icrs"
            ).transform_to("galactic"),
            "Taurus A (Crab Nebula)": SkyCoord(
                ra=83.633 * u.deg, dec=22.014 * u.deg, frame="icrs"
            ).transform_to("galactic"),
        }

        # Carrega dados padrão e o sítio/janela do evento (``[site]``): a carta
        # celeste abre na mesma configuração da aba Planejamento.
        self.settings = load_settings(self.config_file)
        site = site_settings(self.settings)
        self.site = site
        self.local_tz = site_timezone(self.settings)
        self.default_lat = float(site["latitude"])
        self.default_lon = float(site["longitude"])
        self.default_height = float(site["elevation_m"])
        inicio, fim = site_window(self.settings)
        # Instante do evento: com rastreamento ao vivo parado o mapa mostra este
        # horário; ligado, ele segue o relógio.
        self.event_time = inicio if str(site.get("start") or "").strip() else None
        self.event_window = (inicio, fim)
        # Janela do slider (passos de 15 min por 4 h): criada já aqui porque o
        # primeiro cálculo de astrometria acontece antes dos widgets existirem.
        self.PASSO_MINUTOS = 15
        self.DURACAO_HORAS = 4
        self._inicio_janela = inicio
        self._passo_atual = 0
        # ``_obstime`` consulta este atributo: precisa existir antes do primeiro
        # cálculo de astrometria (que acontece já no __init__).
        self._periodic_cb = None

        # --- Widgets ---
        self.lat_input = pn.widgets.FloatInput(
            name="Latitude (graus)",
            value=self.default_lat,
            step=0.01,
            start=-90.0,
            end=90.0,
        )
        self.lon_input = pn.widgets.FloatInput(
            name="Longitude (graus)",
            value=self.default_lon,
            step=0.01,
            start=-180.0,
            end=360.0,
        )
        self.el_input = pn.widgets.FloatInput(
            name="Altitude (m)", value=self.default_height, step=1.0, start=0.0
        )

        self.pointing_el = pn.widgets.FloatInput(
            name="Elevação de Apontamento (graus)",
            value=90.0,
            step=0.5,
            start=10.0,
            end=90.0,
        )
        self.pointing_az = pn.widgets.FloatInput(
            name="Azimute de Apontamento (graus)",
            value=0.0,
            step=0.5,
            start=0.0,
            end=360.0,
        )

        self.beam_width_input = pn.widgets.FloatInput(
            name="Abertura do Feixe - FWHM (graus)",
            value=12.0,
            step=0.5,
            start=1.0,
            end=30.0,
        )

        self.show_sun = pn.widgets.Toggle(name="Exibir Sol", value=True, button_type="light")
        self.show_moon = pn.widgets.Toggle(name="Exibir Lua", value=True, button_type="light")
        self.show_sources = pn.widgets.Toggle(
            name="Exibir Fontes Rádio", value=True, button_type="light"
        )

        # Painel de coordenadas no menu lateral
        self.coord_display = pn.pane.Markdown(self._get_coordinates_markdown(), width=280)

        # --- Simulação de HI (catálogo LAB) ----------------------------------
        # Slider em passos de 15 min cobrindo a janela do evento (4 h): mover o
        # horário desloca o apontamento no céu e recalcula o espectro.
        self._espectros: dict[int, EspectroSimulado] = {}
        self._cubo_hi: object | None = None
        total_passos = int(self.DURACAO_HORAS * 60 / self.PASSO_MINUTOS) + 1
        opcoes = {
            (inicio + timedelta(minutes=self.PASSO_MINUTOS * i)).strftime("%d/%m %H:%M"): i
            for i in range(total_passos)
        }
        self.time_slider = pn.widgets.DiscreteSlider(
            name="Horário da simulação",
            options=opcoes,
            value=0,
            width=560,
        )
        self.spec_info = pn.pane.Markdown(
            "*Espectro de HI do apontamento (catálogo LAB).*",
            styles={"font-size": "12px"},
        )
        # ``Pipe`` + ``DynamicMap`` (e não troca de ``.object``): assim o plot é
        # criado uma vez e o novo espectro entra pelo stream. Trocar o ``.object``
        # reaproveitava as faixas do primeiro render (vazio, 0..1) e o eixo de
        # frequência ficava em 0..1400 MHz com a curva espremida na borda.
        self.pipe_espectro: Pipe = Pipe(data=None)
        self.spectrum_pane = pn.pane.HoloViews(
            hv.DynamicMap(self._plot_espectro, streams=[self.pipe_espectro]),
            sizing_mode="stretch_width",
            # ``responsive=True`` no plot faz o Bokeh esticar até o container;
            # é o ``min_height`` que define a altura de fato (como no histórico).
            min_height=_ALTURA_ESPECTRO,
        )
        self.time_slider.param.watch(self._on_time_change, "value")

        # --- Pipe do HoloViews ---
        # Envia dados: (sun_pos, moon_pos, sources_pos, pointing_pos, pointing_circle, track_path)
        self.map_stream = hv.streams.Pipe(data=self._calculate_map_data())

        # --- Plots ---
        self._init_plots()

        # --- Loop de Atualização Automática ---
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

    # -- simulação de HI ---------------------------------------------------

    def _horario_do_passo(self, passo: int) -> datetime:
        """Instante (fuso do sítio) do passo ``passo`` do slider."""
        return self._inicio_janela + timedelta(minutes=self.PASSO_MINUTOS * int(passo))

    def _cubo(self):
        """Catálogo LAB aberto sob demanda (None quando não foi baixado)."""
        if self._cubo_hi is None:
            from radioastro.infrastructure.adapters.lab_hi_adapter import abrir_cubo_lab

            self._cubo_hi = abrir_cubo_lab()
        return self._cubo_hi

    def _espectro_do_passo(self, passo: int) -> EspectroSimulado:
        """Espectro do passo, calculado uma única vez (janela de 4 h em cache)."""
        if passo not in self._espectros:
            self._espectros[passo] = simular_espectro_hi(
                self._cubo(),
                alt_deg=float(self.pointing_el.value),
                az_deg=float(self.pointing_az.value),
                obstime=self._horario_do_passo(passo),
                latitude_deg=float(self.lat_input.value),
                longitude_deg=float(self.lon_input.value),
                elevation_m=float(self.el_input.value),
                fwhm_deg=float(self.beam_width_input.value),
                origem=f"LAB · {self.config_file or 'settings.toml'}",
            )
        return self._espectros[passo]

    def _plot_espectro(self, data: EspectroSimulado | None = None) -> hv.Overlay:
        """Curva de Tb em **frequência** (eixo primário) e velocidade (secundário).

        O eixo de baixo é a frequência observada em MHz; o de cima mostra a
        velocidade LSR correspondente (convenção de rádio), sincronizado com o
        zoom. Como a conversão é linear, um eixo extra ligado ao mesmo intervalo
        basta.

        ``data`` é o parâmetro do ``Pipe`` que alimenta o ``DynamicMap``.
        """
        espectro = data
        kdims = [hv.Dimension("frequencia_sim_mhz", label="Frequência (MHz)")]
        vdims = [hv.Dimension("temperatura_sim_k", label="Tb (K)")]
        if espectro is None:
            vazia = hv.Curve([], kdims=kdims, vdims=vdims, label="HI simulado")
            return hv.Overlay([vazia]).opts(
                title="Espectro de HI simulado",
                xlabel="Frequência (MHz)",
                ylabel="Temperatura de brilho (K)",
                responsive=True,
                show_grid=True,
                tools=["hover", "save"],
                # Sem ``axiswise`` o HoloViews compartilha o eixo com o espectro
                # da aba Observações (mesmo rótulo "Frequência (MHz)").
                axiswise=True,
                framewise=True,
                hooks=[apply_plot_theme, _hook_eixo_de_velocidade],
            )

        frequencias = espectro.frequencias_mhz
        f_min, f_max = float(np.nanmin(frequencias)), float(np.nanmax(frequencias))
        # A faixa fica na **dimensão** (e não só em ``xlim``): assim ela sobrevive
        # à exportação/re-renderização do Panel e o eixo de velocidade sempre tem
        # os extremos certos para converter.
        kdims = [hv.Dimension("frequencia_sim_mhz", label="Frequência (MHz)", range=(f_min, f_max))]
        curva = hv.Curve(
            (frequencias, espectro.temperatura_k),
            kdims=kdims,
            vdims=vdims,
            label="HI simulado",
        ).opts(
            color=PALETTE["acento_1"],
            line_width=1.6,
            # Faixa explícita por camada: o eixo de frequência não pode herdar
            # 0..1 do frame vazio nem se esticar até zero.
            xlim=(f_min, f_max),
            axiswise=True,
        )
        # Marca do pico como curva de 2 pontos: um ``VLine`` tem a kdim ``x`` e,
        # sobreposto, esticava o eixo de frequência para 0..f_pico.
        pico_mhz = float(frequencias[int(np.nanargmax(espectro.temperatura_k))])
        marca = hv.Curve(
            ([pico_mhz, pico_mhz], [0.0, espectro.pico_k]),
            kdims=kdims,
            vdims=vdims,
            label="Pico",
        ).opts(
            color=PALETTE["baseline"],
            line_dash="dotted",
            line_width=1.2,
            xlim=(f_min, f_max),
            axiswise=True,
        )
        return (curva * marca).opts(
            title=(
                f"Espectro de HI · l = {espectro.l_deg:.1f}°, b = {espectro.b_deg:.1f}°"
                f" · pico {espectro.pico_k:.1f} K @ {espectro.velocidade_do_pico_km_s:.0f} km/s"
            ),
            xlabel="Frequência (MHz)",
            ylabel="Temperatura de brilho (K)",
            # ``xlim`` explícito transforma o x_range do Bokeh num Range1d, que é
            # o que o eixo de velocidade precisa observar para acompanhar o zoom.
            xlim=(float(np.nanmin(frequencias)), float(np.nanmax(frequencias))),
            responsive=True,
            show_grid=True,
            tools=["hover", "save"],
            invert_axes=False,
            # Faixas independentes: o espectro da aba Observações usa o mesmo
            # rótulo de dimensão e, sem isto, os dois compartilham o eixo x.
            axiswise=True,
            framewise=True,
            hooks=[
                apply_plot_theme,
                partial(_hook_eixo_de_velocidade, faixa_dados=(f_min, f_max)),
            ],
        )

    def _on_time_change(self, event=None) -> None:
        """Move o apontamento para o horário do slider e refaz o espectro."""
        self._passo_atual = int(self.time_slider.value)
        self.map_stream.send(self._calculate_map_data())
        self.coord_display.object = self._get_coordinates_markdown()
        self._atualizar_espectro()

    def _atualizar_espectro(self) -> None:
        """Calcula (ou reaproveita do cache) e desenha o espectro do passo atual."""
        try:
            espectro = self._espectro_do_passo(self._passo_atual)
        except Exception as exc:  # catálogo ausente/ilegível: avisa sem derrubar a aba
            self.spec_info.object = f"*Simulação indisponível:* `{exc}`"
            self.pipe_espectro.send(None)
            return
        self.pipe_espectro.send(espectro)
        horario = self._horario_do_passo(self._passo_atual)
        self.spec_info.object = (
            f"**{horario.strftime('%d/%m %H:%M')}** · l = {espectro.l_deg:.1f}°, "
            f"b = {espectro.b_deg:.1f}° · pico **{espectro.pico_k:.1f} K** em "
            f"{espectro.velocidade_do_pico_km_s:.0f} km/s · {espectro.feixe.em_markdown()} · "
            f"{espectro.velocidades_km_s.size} canais do LAB"
        )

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
                    color=PALETTE["acento_1"], size=2, alpha=0.6
                )
                plots.append(sweep_plot)

            # 2. Fontes de Rádio
            if self.show_sources.value and len(sources) > 0:
                l_src, b_src, names = zip(*sources, strict=False)
                sources_plot = hv.Scatter((l_src, b_src), label="Fontes Rádio").opts(
                    color=PALETTE["secundaria"],
                    size=8,
                    marker="triangle",
                    tools=["hover"],
                )
                # Adiciona etiquetas de texto para as fontes
                labels = hv.Labels((l_src, b_src, names)).opts(
                    text_font_size="8pt", text_color="white", yoffset=4
                )
                plots.append(sources_plot * labels)

            # 3. Sol
            if self.show_sun.value and sun_pos is not None:
                sun_plot = hv.Scatter(([sun_pos[0]], [sun_pos[1]]), label="Sol").opts(
                    color="yellow",
                    size=12,
                    marker="circle",
                    line_color="orange",
                    line_width=1.5,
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
                pointing_center = hv.Scatter(
                    ([pointing[0]], [pointing[1]]), label="Centro do Feixe"
                ).opts(color=PALETTE["perigo"], size=10, marker="cross")
                # Círculo representativo do feixe (FWHM)
                beam_circle = hv.Path((circle[0], circle[1])).opts(
                    color=PALETTE["perigo"], line_width=2, line_dash="solid"
                )
                plots.append(pointing_center * beam_circle)

            # Combina tudo e configura a visualização
            return hv.Overlay(plots).opts(
                title="Apontamento da Corneta em Coordenadas Galácticas",
                axiswise=True,
                tools=["hover", "save"],
                responsive=True,
                height=450,
                xlim=(0, 360),
                ylim=(-90, 90),
                xlabel="Longitude Galáctica l (graus)",
                ylabel="Latitude Galáctica b (graus)",
                show_grid=True,
                gridstyle={"grid_line_color": PALETTE["superficie_clara"]},
                hooks=[apply_plot_theme],
            )

        self.plot_map = hv.DynamicMap(make_map, streams=[self.map_stream])

    def aplicar_settings(self, settings: dict) -> None:
        """Reaplica sítio, janela e horário do evento de uma configuração."""
        from radioastro.interfaces.viewer.config import site_settings, site_timezone, site_window

        self.settings = settings
        site = site_settings(settings)
        self.site = site
        self.local_tz = site_timezone(settings)
        inicio, fim = site_window(settings)
        self.event_window = (inicio, fim)
        self.event_time = inicio if str(site.get("start") or "").strip() else None
        self.lat_input.value = float(site["latitude"])
        self.lon_input.value = float(site["longitude"])
        self.el_input.value = float(site["elevation_m"])
        self.map_stream.send(self._calculate_map_data())
        self.coord_display.object = self._get_coordinates_markdown()

    def _obstime(self) -> Time:
        """Instante usado na astrometria.

        Com o rastreamento ao vivo ligado, o mapa segue o relógio. Parado, ele
        usa o horário escolhido no slider (janela de 4 h do evento, em passos de
        15 min) — o mesmo instante que alimenta a simulação de HI.
        """
        if self._periodic_cb is not None:
            return Time.now()
        return Time(self._horario_do_passo(self._passo_atual))

    def _calculate_map_data(self) -> tuple:
        """Realiza os cálculos astrométricos de conversão de coordenadas."""
        lat = self.lat_input.value
        lon = self.lon_input.value
        height = self.el_input.value
        alt = self.pointing_el.value
        az = self.pointing_az.value
        beam_radius = self.beam_width_input.value / 2.0

        loc = EarthLocation(lat=lat * u.deg, lon=lon * u.deg, height=height * u.m)
        obstime = self._obstime()
        altaz_frame = AltAz(obstime=obstime, location=loc)
        pointing_altaz = SkyCoord(alt=alt * u.deg, az=az * u.deg, frame=altaz_frame)
        pointing_gal = pointing_altaz.transform_to("galactic")
        l_pt = pointing_gal.l.degree
        b_pt = pointing_gal.b.degree

        # 2. Círculo do Feixe
        theta = np.linspace(0, 2 * np.pi, 100)
        x_circle = l_pt + beam_radius * np.cos(theta)
        y_circle = b_pt + beam_radius * np.sin(theta)
        # Limita latitude aos polos
        y_circle = np.clip(y_circle, -90, 90)

        # 3. Varredura de Varimento (Transit Sweep) de 24h
        times = obstime + np.linspace(0, 24, 144) * u.hour
        sweep_altaz = SkyCoord(
            alt=alt * u.deg, az=az * u.deg, frame=AltAz(obstime=times, location=loc)
        )
        sweep_gal = sweep_altaz.transform_to("galactic")
        l_sweep = sweep_gal.l.degree
        b_sweep = sweep_gal.b.degree

        # 4. Sol e Lua
        # Usamos aproximação rápida via Astropy para evitar downloads de efemérides
        from astropy.coordinates import get_body, get_sun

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

        return (
            sun_pos,
            moon_pos,
            sources_list,
            (l_pt, b_pt),
            (x_circle, y_circle),
            (l_sweep, b_sweep),
        )

    def _get_coordinates_markdown(self) -> str:
        """Gera a string Markdown com o resumo das coordenadas atuais."""
        lat = self.lat_input.value
        lon = self.lon_input.value
        height = self.el_input.value
        alt = self.pointing_el.value
        az = self.pointing_az.value

        loc = EarthLocation(lat=lat * u.deg, lon=lon * u.deg, height=height * u.m)
        obstime = self._obstime()
        horario_local = obstime.to_datetime(timezone=self.local_tz)

        altaz_frame = AltAz(obstime=obstime, location=loc)
        pointing_altaz = SkyCoord(alt=alt * u.deg, az=az * u.deg, frame=altaz_frame)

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
* Local: {horario_local.strftime("%d/%m %H:%M:%S")} ({self.site.get("timezone", "local")})
* UTC: {obstime.utc.datetime.strftime("%d/%m %H:%M:%S")}
* Fonte: {"rastreamento ao vivo" if self._periodic_cb is not None else "janela do evento ([site])"}
"""

    def _on_parameter_change(self, event) -> None:
        """Callback acionado ao alterar os parâmetros do formulário."""
        data = self._calculate_map_data()
        self.map_stream.send(data)
        self.coord_display.object = self._get_coordinates_markdown()

    def _on_toggle_update(self, event) -> None:
        """Ativa ou desativa o loop de atualização em tempo real do apontamento celeste."""
        notifications = pn.state.notifications
        if self._periodic_cb:
            self._periodic_cb.stop()
            self._periodic_cb = None
            self.btn_auto_update.name = "Iniciar Rastreamento ao Vivo"
            self.btn_auto_update.button_type = "success"
            if notifications:
                notifications.warning("Rastreamento celeste ao vivo pausado.")
        else:
            self.btn_auto_update.name = "Pausar Rastreamento ao Vivo"
            self.btn_auto_update.button_type = "warning"
            # Atualiza a cada 2 segundos (2000ms)
            self._periodic_cb = pn.state.add_periodic_callback(self._live_update, period=2000)
            if notifications:
                notifications.success("Rastreamento celeste ao vivo iniciado!")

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
            header_color=PALETTE["superficie"],
            collapsible=False,
            width=320,
        )

        main_content = pn.Column(
            self.plot_map,
            pn.layout.Divider(margin=(6, 0)),
            # Resultado da simulação abaixo do mapa: o slider move o apontamento
            # no tempo e o espectro de HI é recalculado (janela de 4 h em cache).
            pn.Row(self.time_slider, self.spec_info, sizing_mode="stretch_width"),
            self.spectrum_pane,
            sizing_mode="stretch_width",
        )

        # Primeiro espectro do passo inicial: com o cubo degradado em cache isso
        # custa poucos décimos de segundo e a aba já abre com o gráfico.
        if self._passo_atual not in self._espectros:
            self._atualizar_espectro()

        return pn.Row(sidebar, main_content, sizing_mode="stretch_width")
