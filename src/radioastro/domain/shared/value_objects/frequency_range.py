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

class FrequencyRange(BaseModel):
    """Model representing a frequency range (MHz) with resolution."""

    min_mhz: float = Field(..., description="Minimum frequency in MHz")
    max_mhz: float = Field(..., description="Maximum frequency in MHz")
    resolution_mhz: float = Field(..., description="Resolution in MHz")

    @field_validator("min_mhz", "max_mhz", "resolution_mhz", mode="before")
    @classmethod
    def _convert_to_mhz(cls, v):
        if isinstance(v, u.Quantity):
            return v.to(u.MHz).value
        return float(v)

    @model_validator(mode="after")
    def _ensure_resolution(self):
        if self.resolution_mhz == 0.0 and self.min_mhz != self.max_mhz:
            res = (self.max_mhz - self.min_mhz) / 1023
            object.__setattr__(self, "resolution_mhz", res)
        return self

    @classmethod
    def from_floats(
        cls,
        min_val: float,
        max_val: float,
        resolution: float | None = None,
        unit: u.Unit = u.MHz,
    ):
        return cls(
            min_mhz=(min_val * unit).to(u.MHz).value,
            max_mhz=(max_val * unit).to(u.MHz).value,
            resolution_mhz=(resolution * unit).to(u.MHz).value if resolution else 0.0,
        )

    @classmethod
    def from_array(cls, arr: list[float] | np.ndarray | list[u.Quantity]):
        if not isinstance(arr[0], u.Quantity):
            arr = np.asarray(arr) * u.MHz
        else:
            arr = u.Quantity(arr)
            if arr[0].unit != u.MHz:
                arr = arr.to(u.MHz)
        diffs = np.diff(np.sort(arr.value))
        return cls(
            min_mhz=arr.min().value,
            max_mhz=arr.max().value,
            resolution_mhz=float(np.min(diffs)) if len(diffs) > 0 else 0.0,
        )

    @classmethod
    def from_string(cls, s: str, unit: u.Unit = u.MHz):
        parts = list(map(float, s.replace(" ", "").split(",")))
        resolution = parts[2] if len(parts) > 2 else None
        return cls.from_floats(parts[0], parts[1], resolution, unit=unit)

    @classmethod
    def from_config(cls, cfg: dict):
        unit = u.Unit(cfg.get("unit", "MHz"))
        return cls.from_floats(cfg["min"], cfg["max"], cfg.get("resolution"), unit=unit)

    @property
    def value(self) -> np.ndarray:
        if self.resolution_mhz == 0:
            return np.array([self.min_mhz])
        return np.arange(
            self.min_mhz, self.max_mhz + self.resolution_mhz, self.resolution_mhz
        )

    @property
    def range(self):
        xr = _lazy_import_xarray()
        da = _lazy_import_dask()
        return xr.DataArray(
            da.from_array(self.value, chunks="auto"),
            dims="frequency",
            name="frequency",
            attrs={"units": "MHz"},
        )

    @property
    def resolution(self) -> float:
        return self.resolution_mhz

    @property
    def min(self) -> float:
        return self.min_mhz

    @property
    def max(self) -> float:
        return self.max_mhz

    def summary(self) -> dict[str, Any]:
        """Retorna resumo estruturado de conformidade e uso de memória."""
        values = self.value
        return {
            "entity": "FrequencyRange",
            "units": "MHz",
            "min_mhz": self.min_mhz,
            "max_mhz": self.max_mhz,
            "resolution_mhz": self.resolution_mhz,
            "num_points": int(values.size),
            "memory_bytes": int(values.nbytes),
            "is_monotonic": bool(np.all(np.diff(values) >= 0))
            if values.size > 1
            else True,
            "chunks": "auto",
        }
