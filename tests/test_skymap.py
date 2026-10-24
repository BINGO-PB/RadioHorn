"""Sky map: astrometria, apontamento e ciclo de atualização."""

from __future__ import annotations

from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer


def test_settings_are_loaded(tmp_path):
    path = tmp_path / "settings.toml"
    save_settings({"instrument": {"frequency_mhz": 1420.4, "sample_rate_mhz": 2.4}}, path)
    settings = load_settings(path)
    assert settings["instrument"]["frequency_mhz"] == 1420.4
    assert settings["instrument"]["sample_rate_mhz"] == 2.4


def test_skymap_calculations(settings_file):
    viewer = SkyMapViewer(settings_path=str(settings_file))
    assert viewer.lat_input.value == -7.23
    assert viewer.lon_input.value == -35.88
    assert viewer.el_input.value == 550.0
    assert viewer.pointing_el.value == 90.0
    assert viewer.pointing_az.value == 0.0

    data = viewer._calculate_map_data()
    assert len(data) == 6
    _sun, _moon, sources, pointing, circle, track = data

    assert pointing is not None
    assert 0 <= pointing[0] <= 360
    assert -90 <= pointing[1] <= 90
    assert len(sources) > 0
    assert "Sag" in sources[0][2] or "Centro" in sources[0][2]
    assert len(circle[0]) == len(circle[1])
    assert len(track[0]) == len(track[1])

    viewer.pointing_el.value = 45.0
    viewer.pointing_az.value = 180.0
    pointing2 = viewer._calculate_map_data()[3]
    assert pointing2 != pointing


def test_live_update_toggle(settings_file):
    viewer = SkyMapViewer(settings_path=str(settings_file))
    viewer._on_toggle_update(None)
    assert viewer._periodic_cb is not None
    viewer._on_toggle_update(None)
    assert viewer._periodic_cb is None
