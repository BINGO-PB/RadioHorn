"""
Módulo: src/minihorn/domain/data/maps/value_objects.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from typing import Any

import healpy as hp
import numpy as np

from .exceptions import InvalidNSideError

try:  # optional dependency
    import xarray as xr
except Exception:  # pragma: no cover - optional
    xr = None

try:  # optional dependency
    import dask.array as da
    from dask.delayed import Delayed
except Exception:  # pragma: no cover - optional
    da = None
    Delayed = None


class NSide:
    __slots__ = ("_value",)

    def __init__(self, value: int):
        self._validate(value)
        self._value = value

    @staticmethod
    def _validate(value: int):
        if not isinstance(value, int):
            msg = "NSide deve ser um inteiro"
            raise InvalidNSideError(msg)

        if value < 1:
            msg = "NSide deve ser >= 1"
            raise InvalidNSideError(msg)

        if not hp.isnsideok(value):
            msg = "NSide deve ser potência de 2 (healpy)"
            raise InvalidNSideError(msg)

        if value > 8192:
            msg = "NSide acima do limite prático (8192)"
            raise InvalidNSideError(msg)

    @property
    def value(self) -> int:
        return self._value

    @property
    def npix(self) -> int:
        return hp.nside2npix(self._value)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, NSide) and self._value == other._value

    def __hash__(self) -> int:
        return hash(self._value)

    def __repr__(self) -> str:
        return f"NSide({self._value})"


class SkyMapDataset:
    """
    Value Object para encapsular datasets de mapas do céu.

    Suporta numpy, xarray (com backend dask) e dask.delayed.
    """

    __slots__ = ("_dataset", "_ndim", "_shape", "_size")

    def __init__(self, dataset: Any):
        self._dataset = dataset
        self._shape = self._infer_shape(dataset)
        self._ndim = self._infer_ndim(dataset)
        self._size = self._infer_size(dataset)
        self._validate(dataset)

    @property
    def dataset(self) -> Any:
        return self._dataset

    @property
    def shape(self) -> tuple[int, ...] | None:
        return self._shape

    @property
    def ndim(self) -> int | None:
        return self._ndim

    @property
    def size(self) -> int | None:
        return self._size

    def to_numpy(self) -> np.ndarray:
        data = self._dataset

        if isinstance(data, np.ndarray):
            return data

        if xr is not None and isinstance(data, xr.DataArray):
            values = data.data
            if da is not None and isinstance(values, da.Array):
                return values.compute()
            return np.asarray(values)

        if da is not None and isinstance(data, da.Array):
            return data.compute()

        if Delayed is not None and isinstance(data, Delayed):
            computed = data.compute()
            return np.asarray(computed)

        return np.asarray(data)

    @staticmethod
    def _infer_shape(dataset: Any) -> tuple[int, ...] | None:
        shape = getattr(dataset, "shape", None)
        if shape is None:
            return None
        if isinstance(shape, tuple):
            return tuple(int(dim) for dim in shape)
        return None

    @staticmethod
    def _infer_ndim(dataset: Any) -> int | None:
        ndim = getattr(dataset, "ndim", None)
        return int(ndim) if ndim is not None else None

    @staticmethod
    def _infer_size(dataset: Any) -> int | None:
        size = getattr(dataset, "size", None)
        return int(size) if size is not None else None

    @staticmethod
    def _validate(dataset: Any) -> None:
        is_numpy = isinstance(dataset, np.ndarray)
        is_xarray = xr is not None and isinstance(dataset, xr.DataArray)
        is_dask_array = da is not None and isinstance(dataset, da.Array)
        is_dask_delayed = Delayed is not None and isinstance(dataset, Delayed)

        if not (is_numpy or is_xarray or is_dask_array or is_dask_delayed):
            msg = (
                "Dataset deve ser numpy.ndarray, xarray.DataArray, "
                "dask.array.Array ou dask.delayed.Delayed"
            )
            raise TypeError(msg)
