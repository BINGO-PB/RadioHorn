"""
Módulo: src/radioastro/domain/shared/value_objects/frequency_range.py

Descrição:

Copyright BINGO Collaboration
Last modified:
"""

from __future__ import annotations

import importlib
import importlib.util
from typing import TYPE_CHECKING, Any, Union, Optional

# Lightweight imports used immediately
import astropy.units as u
from astropy.coordinates import Angle
from pydantic import BaseModel, ConfigDict, field_validator

# Type hints only for static checking
if TYPE_CHECKING:
    pass  # pragma: no cover

# -----------------------
# Lazy import helpers
# -----------------------
_LAZY_IMPORTS_CACHE: dict[str, Any] = {}


def _module_available(name: str) -> bool:
    """Return True if module `name` can be imported (without importing it)."""
    return importlib.util.find_spec(name) is not None


def _lazy_import_xarray():
    if "xarray" not in _LAZY_IMPORTS_CACHE:
        if not _module_available("xarray"):
            msg = "xarray is required. Install with: pip install xarray"
            raise ImportError(msg)
        _LAZY_IMPORTS_CACHE["xarray"] = importlib.import_module("xarray")
    return _LAZY_IMPORTS_CACHE["xarray"]


def _lazy_import_dask():
    if "dask.array" not in _LAZY_IMPORTS_CACHE:
        if not _module_available("dask"):
            msg = "dask is required. Install with: pip install dask"
            raise ImportError(msg)
        _LAZY_IMPORTS_CACHE["dask.array"] = importlib.import_module("dask.array")
    return _LAZY_IMPORTS_CACHE["dask.array"]


def _lazy_import_astropy_time():
    if "astropy.time" not in _LAZY_IMPORTS_CACHE:
        if not _module_available("astropy.time"):
            msg = "astropy is required. Install with: pip install astropy"
            raise ImportError(msg)
        mod = importlib.import_module("astropy.time")
        _LAZY_IMPORTS_CACHE["astropy.time"] = mod.Time
    return _LAZY_IMPORTS_CACHE["astropy.time"]


def _lazy_import_astropy_location():
    if "astropy.coordinates.EarthLocation" not in _LAZY_IMPORTS_CACHE:
        if not _module_available("astropy.coordinates"):
            msg = "astropy is required. Install with: pip install astropy"
            raise ImportError(msg)
        coords = importlib.import_module("astropy.coordinates")
        _LAZY_IMPORTS_CACHE["astropy.coordinates.EarthLocation"] = coords.EarthLocation
    return _LAZY_IMPORTS_CACHE["astropy.coordinates.EarthLocation"]


def _lazy_import_skyfield():
    """Return tuple (skyfield.load, wgs84, Time class)"""
    if "skyfield" not in _LAZY_IMPORTS_CACHE:
        if not _module_available("skyfield"):
            msg = "skyfield is required. Install with: pip install skyfield"
            raise ImportError(msg)
        sf = importlib.import_module("skyfield.api")
        # skyfield.api exposes load() and wgs84; Time object is created through load().timescale()
        _LAZY_IMPORTS_CACHE["skyfield"] = (sf.load, getattr(sf, "wgs84", None))
    return _LAZY_IMPORTS_CACHE["skyfield"]


def _lazy_import_pandas():
    if "pandas" not in _LAZY_IMPORTS_CACHE:
        if not _module_available("pandas"):
            msg = "pandas is required. Install with: pip install pandas"
            raise ImportError(msg)
        _LAZY_IMPORTS_CACHE["pandas"] = importlib.import_module("pandas")
    return _LAZY_IMPORTS_CACHE["pandas"]


AngleInput = Union[str, tuple, list, float, int, u.Quantity, Angle]


def parse_angle(value: AngleInput, default_unit=u.deg) -> Angle:
    """Convert input into an astropy.coordinates.Angle object."""
    if isinstance(value, Angle):
        return value
    if isinstance(value, u.Quantity):
        return Angle(value)
    if isinstance(value, (int, float)):
        return Angle(value, unit=default_unit)
    if isinstance(value, (tuple, list)):
        # accepts (deg, min, sec) or (deg, min) or (deg,)
        sign = -1 if value[0] < 0 else 1
        abs_values = [abs(v) for v in value]
        if len(abs_values) == 3:
            angle = abs_values[0] + abs_values[1] / 60 + abs_values[2] / 3600
        elif len(abs_values) == 2:
            angle = abs_values[0] + abs_values[1] / 60
        elif len(abs_values) == 1:
            angle = abs_values[0]
        else:
            msg = "Tuple/list angle must have up to 3 elements"
            raise ValueError(msg)
        return Angle(sign * angle, unit=default_unit)
    if isinstance(value, str):
        try:
            return Angle(value)
        except Exception as e:
            msg = f"Invalid angle string: {value}"
            raise ValueError(msg) from e
    msg = f"Invalid angle format: {value}"
    raise TypeError(msg)


class Observatory(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    lat: AngleInput
    lon: AngleInput
    height: Optional[Union[float, u.Quantity]] = 0.0  # meters

    @field_validator("lat")
    @classmethod
    def validate_lat(cls, v):
        angle = parse_angle(v, default_unit=u.deg)
        deg = angle.to_value(u.deg)
        if not -90 <= deg <= 90:
            msg = "Latitude must be between -90 and 90 degrees"
            raise ValueError(msg)
        return angle.to(u.deg)

    @field_validator("lon")
    @classmethod
    def validate_lon(cls, v):
        angle = parse_angle(v, default_unit=u.deg)
        deg = angle.to_value(u.deg)
        if not -180 <= deg <= 360:
            msg = "Longitude must be between -180 and 360 degrees"
            raise ValueError(msg)
        return angle.to(u.deg)

    @field_validator("height")
    @classmethod
    def validate_height(cls, v):
        if isinstance(v, u.Quantity):
            return v.to(u.m)
        return v * u.m

    def to_astropy(self):
        EarthLocation = _lazy_import_astropy_location()
        return EarthLocation(lat=self.lat, lon=self.lon, height=self.height)

    def to_skyfield(self):
        _, wgs84 = _lazy_import_skyfield()
        location = wgs84.latlon(
            latitude_degrees=self.lat.to_value(u.deg),
            longitude_degrees=self.lon.to_value(u.deg),
            elevation_m=self.height.to_value(u.m),
        )
        return location

    def summary(self) -> dict[str, Any]:
        """Retorna resumo estruturado do observador e da janela temporal."""
        return {
            "entity": "Observer",
            "lat_deg": float(self.lat.to_value(u.deg)),
            "lon_deg": float(self.lon.to_value(u.deg)),
            "height_m": float(self.height.to_value(u.m)),
            "units": {
                "angles_external": "deg",
                "angles_internal": "rad",
            },
        }
