"""
Módulo: src/radioastro/domain/shared/value_objects/frequency_range.py

Descrição:

Copyright BINGO Collaboration
Last modified:
"""

from __future__ import annotations

import importlib
import importlib.util
from typing import TYPE_CHECKING, Any

# Lightweight imports used immediately
import astropy.units as u
import numpy as np
from astropy.coordinates import Angle
from pydantic import BaseModel, Field, field_validator, model_validator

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


# -----------------------
# Models
# -----------------------
class AngularRange(BaseModel):
    """Model representing angular range in radians."""

    min_rad: float = Field(..., description="Minimum angle in radians")
    max_rad: float = Field(..., description="Maximum angle in radians")
    resolution_rad: float = Field(..., description="Resolution in radians")

    @field_validator("min_rad", "max_rad", "resolution_rad", mode="before")
    @classmethod
    def _convert_to_rad(cls, v):
        if isinstance(v, u.Quantity):
            return v.to(u.rad).value
        return float(v)

    @model_validator(mode="after")
    def _ensure_resolution(self):
        if self.resolution_rad == 0.0 and self.min_rad != self.max_rad:
            res = (1 * u.deg).to(u.rad).value
            object.__setattr__(self, "resolution_rad", res)
        return self

    @classmethod
    def from_floats(
        cls,
        min_val: float,
        max_val: float,
        resolution: float | None = None,
        unit: u.Unit = u.deg,
    ):
        return cls(
            min_rad=(min_val * unit).to(u.rad).value,
            max_rad=(max_val * unit).to(u.rad).value,
            resolution_rad=(resolution * unit).to(u.rad).value if resolution else 0.0,
        )

    @classmethod
    def from_array(cls, arr: list[float] | np.ndarray | list[u.Quantity]):
        if not isinstance(arr[0], u.Quantity):
            arr = np.asarray(arr) * u.deg
        else:
            arr = u.Quantity(arr)
            if arr[0].unit != u.deg:
                arr = arr.to(u.deg)
        arr = arr.to(u.rad)
        diffs = np.diff(np.sort(arr.value))
        return cls(
            min_rad=arr.min().value,
            max_rad=arr.max().value,
            resolution_rad=float(np.min(diffs)) if len(diffs) > 0 else 0.0,
        )

    @classmethod
    def from_string(cls, s: str, unit: u.Unit = u.deg):
        parts = list(map(float, s.replace(" ", "").split(",")))
        resolution = parts[2] if len(parts) > 2 else None
        return cls.from_floats(parts[0], parts[1], resolution, unit=unit)

    @classmethod
    def from_degrees(
        cls, min_val: float, max_val: float, resolution: float | None = None
    ):
        return cls.from_floats(min_val, max_val, resolution, unit=u.deg)

    @classmethod
    def from_hours(
        cls, min_val: float, max_val: float, resolution: float | None = None
    ):
        return cls.from_floats(min_val, max_val, resolution, unit=u.hourangle)

    @classmethod
    def from_config(cls, cfg: dict):
        unit = u.Unit(cfg.get("unit", "deg"))
        return cls.from_floats(cfg["min"], cfg["max"], cfg.get("resolution"), unit=unit)

    @property
    def value(self) -> np.ndarray:
        if self.resolution_rad == 0:
            return np.array([self.min_rad])
        return np.arange(
            self.min_rad, self.max_rad + self.resolution_rad / 2, self.resolution_rad
        )

    @property
    def range(self):
        xr = _lazy_import_xarray()
        da = _lazy_import_dask()
        values = self.value
        return xr.DataArray(
            da.from_array(values, chunks="auto"),
            dims="angle",
            name="angle",
            attrs={
                "units": "rad",
                "min_deg": Angle(self.min_rad * u.rad).degree,
                "max_deg": Angle(self.max_rad * u.rad).degree,
                "resolution_deg": Angle(self.resolution_rad * u.rad).degree,
                "min_hms": Angle(self.min_rad * u.rad).to_string(
                    unit=u.hourangle, sep=":", precision=2
                ),
                "max_hms": Angle(self.max_rad * u.rad).to_string(
                    unit=u.hourangle, sep=":", precision=2
                ),
            },
        )

    @property
    def angle(self) -> Angle:
        return Angle(self.value * u.rad)

    @property
    def resolution(self) -> float:
        return self.resolution_rad

    @property
    def min(self) -> float:
        return self.min_rad

    @property
    def max(self) -> float:
        return self.max_rad

    def __repr__(self) -> str:
        min_deg = Angle(self.min_rad * u.rad).degree
        max_deg = Angle(self.max_rad * u.rad).degree
        res_deg = Angle(self.resolution_rad * u.rad).degree
        return f"AngularRange({min_deg:.2f}° → {max_deg:.2f}°, Δ = {res_deg:.2f}°)"

    def summary(self) -> dict[str, Any]:
        """Retorna resumo estruturado de conformidade e uso de memória."""
        values = self.value
        return {
            "entity": "AngularRange",
            "units": {"external": "deg", "internal": "rad"},
            "min_rad": self.min_rad,
            "max_rad": self.max_rad,
            "resolution_rad": self.resolution_rad,
            "min_deg": float(Angle(self.min_rad * u.rad).degree),
            "max_deg": float(Angle(self.max_rad * u.rad).degree),
            "num_points": int(values.size),
            "memory_bytes": int(values.nbytes),
            "is_monotonic": bool(np.all(np.diff(values) >= 0))
            if values.size > 1
            else True,
            "chunks": "auto",
        }
