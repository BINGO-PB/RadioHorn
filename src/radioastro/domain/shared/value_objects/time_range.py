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
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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


class TimeRange(BaseModel):
    """TimeRange stored internally in JD. Accepts astropy Time, skyfield times, strings, floats or config."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    start_jd: float = Field(..., description="Start JD")
    end_jd: float = Field(..., description="End JD")
    resolution_sec: float = Field(..., description="Resolution in seconds")

    @field_validator("start_jd", "end_jd", mode="before")
    @classmethod
    def _convert_to_jd(cls, v):
        Time = _lazy_import_astropy_time()
        if isinstance(v, Time):
            return float(v.jd)
        if isinstance(v, str):
            return float(Time(v).jd)
        return float(v)

    @field_validator("resolution_sec", mode="before")
    @classmethod
    def _convert_resolution(cls, v):
        if isinstance(v, u.Quantity):
            return v.to_value(u.s)
        return float(v)

    @model_validator(mode="after")
    def _ensure_resolution(self) -> TimeRange:
        if self.resolution_sec == 0.0:
            object.__setattr__(self, "resolution_sec", 60.0)
        return self

    @classmethod
    def from_astropy(
        cls, start, end, resolution: float | None = None, unit: u.Unit = u.s
    ):
        return cls(
            start_jd=float(start.jd),
            end_jd=float(end.jd),
            resolution_sec=(resolution * unit).to_value(u.s) if resolution else 0.0,
        )

    @classmethod
    def from_iso(
        cls, start: str, end: str, resolution: float | None = None, unit: u.Unit = u.s
    ):
        Time = _lazy_import_astropy_time()
        return cls.from_astropy(Time(start), Time(end), resolution, unit)

    @classmethod
    def from_jd(
        cls,
        start_jd: float,
        end_jd: float,
        resolution: float | None = None,
        unit: u.Unit = u.s,
    ):
        Time = _lazy_import_astropy_time()
        return cls.from_astropy(
            Time(start_jd, format="jd"), Time(end_jd, format="jd"), resolution, unit
        )

    @classmethod
    def from_config(cls, cfg: dict):
        Time = _lazy_import_astropy_time()
        unit = u.Unit(cfg.get("unit", "s"))
        start = Time(cfg["start"])
        end = Time(cfg["end"])
        resolution = cfg.get("resolution")
        return cls.from_astropy(start, end, resolution, unit)

    @property
    def value(self) -> np.ndarray:
        _res_jd = self.resolution_sec / (24 * 60 * 60)
        if _res_jd <= 0:
            return np.array([self.start_jd, self.end_jd])
        n_steps = int(np.round((self.end_jd - self.start_jd) / _res_jd)) + 1
        return np.linspace(self.start_jd, self.end_jd, n_steps, endpoint=True)

    @property
    def range(self):
        xr = _lazy_import_xarray()
        da = _lazy_import_dask()
        _res_jd = self.resolution_sec / (24 * 60 * 60)
        if _res_jd <= 0:
            _range = np.array([self.start_jd, self.end_jd])
            return xr.DataArray(
                _range, dims="time", name="time", attrs={"units": "TAI seconds"}
            )
        n_steps = int(np.round((self.end_jd - self.start_jd) / _res_jd)) + 1
        _range = da.linspace(self.start_jd, self.end_jd, n_steps, endpoint=True)
        return xr.DataArray(
            _range, dims="time", name="time", attrs={"units": "TAI seconds"}
        )

    @property
    def start_tai(self) -> float:
        """TAI seconds equivalent of start_jd."""
        return self.start_jd

    @property
    def end_tai(self) -> float:
        """TAI seconds equivalent of end_jd."""
        return self.end_jd

    def to_astropy(self):
        Time = _lazy_import_astropy_time()
        return Time(self.value, format="jd")

    def to_numpy(self) -> np.ndarray:
        return self.to_astropy().utc.jd

    def to_pandas(self):
        pd = _lazy_import_pandas()
        return pd.to_datetime(self.to_astropy().to_datetime())

    def to_skyfield(self):
        skyfield_load, _ = _lazy_import_skyfield()
        ts = skyfield_load.timescale()
        # use tt_jd to produce correct skyfield time from JDs
        return ts.tt_jd(self.value)

    def to_tuple(self):
        Time = _lazy_import_astropy_time()
        start = Time(self.start_jd, format="jd")
        end = Time(self.end_jd, format="jd")
        return (start, end, self.resolution_sec)

    def slice(self, interval_days: float) -> list[TimeRange]:
        if interval_days <= 0:
            msg = "Interval must be > 0"
            raise ValueError(msg)
        starts = np.arange(self.start_jd, self.end_jd, interval_days)
        ends = np.append(starts[1:], self.end_jd)
        return [
            TimeRange(
                start_jd=float(s), end_jd=float(e), resolution_sec=self.resolution_sec
            )
            for s, e in zip(starts, ends, strict=False)
        ]

    @property
    def min(self) -> float:
        return self.start_jd

    @property
    def max(self) -> float:
        return self.end_jd

    @property
    def resolution(self) -> float:
        return self.resolution_sec

    def __repr__(self) -> str:
        Time = _lazy_import_astropy_time()
        start_str = Time(self.start_jd, format="jd").iso
        end_str = Time(self.end_jd, format="jd").iso
        return f"<TimeRange {start_str} to {end_str} | resolution={self.resolution_sec:.1f}s>"

    def summary(self) -> dict[str, Any]:
        """Retorna resumo estruturado de conformidade temporal e memória."""
        values = self.value
        return {
            "entity": "TimeRange",
            "units": {"external": "ISO", "internal": "MJD/JD", "resolution": "s"},
            "start_jd": self.start_jd,
            "end_jd": self.end_jd,
            "resolution_sec": self.resolution_sec,
            "num_points": int(values.size),
            "memory_bytes": int(values.nbytes),
            "is_monotonic": bool(np.all(np.diff(values) >= 0))
            if values.size > 1
            else True,
            "chunks": "auto",
            "timezone": "UTC",
        }
