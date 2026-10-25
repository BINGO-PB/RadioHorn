"""Planejamento de observação com Skyfield (offline, efeméride local)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import astropy.units as u
import cartopy.crs as ccrs
import geoviews as gv
import holoviews as hv
import numpy as np
from astropy.time import Time

from radioastro.domain.shared.paths import get_skyfield_dir
from radioastro.domain.shared.value_objects.observatory import Observatory
from radioastro.domain.shared.value_objects.time_range import TimeRange
from radioastro.infrastructure.adapters.skyfield_adapter import (
    DEFAULT_EPHEMERIS,
    SkyfieldProvider,
    resolve_ephemeris,
)


def test_ephemeris_lives_in_data_skyfield():
    path = resolve_ephemeris()
    assert path.parent == get_skyfield_dir()
    assert path.name == DEFAULT_EPHEMERIS
    assert Path(path).is_file()


def test_skyfield_provider():
    provider = SkyfieldProvider()
    obs = Observatory(lat=-7.23, lon=-35.88, height=550.0)

    local_tz = ZoneInfo("America/Recife")
    start_time = datetime(2026, 3, 8, 12, 0, 0, tzinfo=local_tz)
    end_time = datetime(2026, 3, 8, 13, 0, 0, tzinfo=local_tz)
    time_range = TimeRange.from_astropy(
        Time(start_time), Time(end_time), resolution=30 * 60, unit=u.s
    )

    track = provider.calculate_track(
        target="Sun", observatory=obs, time_range=time_range
    )
    assert len(track) == 3
    for point in track:
        assert isinstance(point["timestamp"], str)
        assert isinstance(point["altitude_deg"], float)
        assert isinstance(point["azimuth_deg"], float)
        assert 0.0 <= point["ra_deg"] < 360.0
        assert -90.0 <= point["dec_deg"] <= 90.0
        assert point["sun_separation_deg"] is None
        assert isinstance(point["is_observable"], bool)
    assert track[0]["altitude_deg"] > 40.0


def test_planning_tab_builds_pointing_plots():
    """A aba monta o polar Alt/Az e o Mollweide RA/Dec com o feixe desenhado."""
    import pandas as pd

    from radioastro.interfaces.viewer.planning_tab import PlanningTab

    tab = PlanningTab()
    tab.pointing_alt.value = 45.0
    tab.pointing_az.value = 180.0
    tab.fwhm_input.value = 10.0

    obstime = Time("2026-03-08T15:00:00", scale="utc")
    df = pd.DataFrame(
        {
            "timestamp": [
                f"2026-03-08T15:{minute:02d}:00Z" for minute in range(0, 60, 15)
            ],
            "altitude_deg": [10.0, 30.0, 50.0, 70.0],
            "azimuth_deg": [80.0, 140.0, 200.0, 260.0],
            "ra_deg": [350.0, 355.0, 5.0, 15.0],
            "dec_deg": [-20.0, -10.0, 0.0, 10.0],
            "sun_separation_deg": [50.0, 50.0, 50.0, 50.0],
            "is_observable": [True, True, True, True],
        }
    )
    tab._render_sky_plots(df, obstime)

    polar = tab.plot_polar_pane.object
    mollweide = tab.plot_mollweide_pane.object
    assert isinstance(polar, hv.Overlay)
    assert isinstance(mollweide, hv.Overlay)
    # rótulos hh:mm espaçados + trajetória + feixe no polar
    assert any(isinstance(layer, hv.Labels) for layer in polar)
    # trajetória equatorial (Mollweide) inclui os pontos do alvo e o footprint
    assert any(isinstance(layer, gv.Points) for layer in mollweide)
    assert any(isinstance(layer, gv.Path) for layer in mollweide)


def test_ra_wrap_splits_track():
    """A trajetória é quebrada quando cruza o meridiano de ±180°."""
    from radioastro.interfaces.viewer.planning_tab import PlanningTab

    ra = PlanningTab._wrap_ra([170.0, 175.0, 180.0, 350.0, 355.0])
    segments = PlanningTab._split_ra_wrap(ra, [0.0] * len(ra))
    assert len(segments) >= 2


def test_polar_plot_is_square_with_full_horizon_grid():
    """O polar tem moldura 1:1, limites simetricos e grade 0-90/0-360."""
    import pandas as pd

    from radioastro.interfaces.viewer import planning_tab
    from radioastro.interfaces.viewer.planning_tab import PlanningTab

    tab = PlanningTab()
    obstime = Time("2026-03-08T15:00:00", scale="utc")
    df = pd.DataFrame(
        {
            "timestamp": ["2026-03-08T15:00:00Z", "2026-03-08T15:30:00Z"],
            "altitude_deg": [10.0, 70.0],
            "azimuth_deg": [80.0, 260.0],
            "ra_deg": [350.0, 15.0],
            "dec_deg": [-20.0, 10.0],
        }
    )
    element = tab._build_polar_plot(tab._with_local_time(df), obstime)

    options = element.opts.get("plot").kwargs
    # largura fixa e altura com a faixa do toolbar: o frame continua quadrado
    assert options["width"] == planning_tab.PLOT_HEIGHT
    assert options["height"] == planning_tab.PLOT_HEIGHT + planning_tab.TOOLBAR_HEIGHT
    assert options["toolbar"] == "above"
    assert "save" in options["tools"]
    extent = planning_tab.POLAR_EXTENT
    assert options["xlim"] == (-extent, extent)
    assert options["ylim"] == (-extent, extent)

    # grade completa: 6 circulos de elevacao (0-75) + 12 raios de azimute (0-330)
    layers = [layer for layer in element if isinstance(layer, hv.Path)]
    assert len(layers) >= 6 + 12
    azimuths = []
    for layer in layers:
        xs = layer.dimension_values(0, expanded=False)[0]
        ys = layer.dimension_values(1, expanded=False)[0]
        # raios de azimute partem do zênite (origem do plano polar)
        if len(xs) == 2 and abs(xs[0]) < 1e-9 and abs(ys[0]) < 1e-9:
            azimuths.append(np.degrees(np.arctan2(xs[-1], ys[-1])) % 360.0)
    assert sorted(round(az) for az in azimuths) == list(range(0, 360, 30))

    figure = hv.renderer("bokeh").get_plot(element).state
    assert figure.width == planning_tab.PLOT_HEIGHT
    assert figure.height == planning_tab.PLOT_HEIGHT + planning_tab.TOOLBAR_HEIGHT
    # a grade cartesiana do Bokeh não deve aparecer sobre o polar
    assert all(not grid.visible for grid in figure.grid)


def test_site_map_centers_on_observatory():
    """O mapa OSM usa tiles e marca exatamente o sítio configurado."""
    from bokeh.models import GlyphRenderer, TileRenderer

    from radioastro.interfaces.viewer.planning_tab import SITE_KDIMS, PlanningTab

    tab = PlanningTab()
    tab.lat_input.value = -7.23
    tab.lon_input.value = -35.88
    element = tab._build_site_map()
    figure = hv.renderer("bokeh").get_plot(element).state

    assert any(isinstance(r, TileRenderer) for r in figure.renderers)
    markers = [
        r
        for r in figure.renderers
        if isinstance(r, GlyphRenderer) and SITE_KDIMS[0] in r.data_source.data
    ]
    assert markers, "o sítio deve ser marcado no mapa"
    east, north = ccrs.GOOGLE_MERCATOR.transform_point(
        -35.88, -7.23, ccrs.PlateCarree()
    )
    data = markers[0].data_source.data
    lon_field = data[SITE_KDIMS[0]][0]
    lat_field = data[SITE_KDIMS[1]][0]
    assert abs(lon_field - east) < 1.0
    assert abs(lat_field - north) < 1.0
    # janela de ~6 km: os tiles não podem ficar num zoom de 5 metros
    assert figure.x_range.end - figure.x_range.start > 1000.0


def test_location_change_rebuilds_site_map():
    """Alterar lat/lon reposiciona o marcador do mapa do sítio."""
    from bokeh.models import GlyphRenderer

    from radioastro.interfaces.viewer.planning_tab import SITE_KDIMS, PlanningTab

    tab = PlanningTab()
    before = tab.plot_site_pane.object
    tab.lat_input.value = -22.5
    tab.lon_input.value = -43.2
    after = tab.plot_site_pane.object
    assert after is not before

    figure = hv.renderer("bokeh").get_plot(after).state
    marker = next(
        r
        for r in figure.renderers
        if isinstance(r, GlyphRenderer) and SITE_KDIMS[0] in r.data_source.data
    )
    east, north = ccrs.GOOGLE_MERCATOR.transform_point(-43.2, -22.5, ccrs.PlateCarree())
    assert abs(marker.data_source.data[SITE_KDIMS[0]][0] - east) < 1.0
    assert abs(marker.data_source.data[SITE_KDIMS[1]][0] - north) < 1.0
