"""Planejamento de observação com Skyfield (offline, efeméride local)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import astropy.units as u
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

    track = provider.calculate_track(target="Sun", observatory=obs, time_range=time_range)
    assert len(track) == 3
    for point in track:
        assert isinstance(point["timestamp"], str)
        assert isinstance(point["altitude_deg"], float)
        assert isinstance(point["azimuth_deg"], float)
        assert point["sun_separation_deg"] is None
        assert isinstance(point["is_observable"], bool)
    assert track[0]["altitude_deg"] > 40.0
