"""
Módulo: src/minihorn/domain/data/maps/models.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

import healpy as hp
import numpy as np

from radioskysims.domain.skymap.exceptions import InvalidDatasetError
from radioskysims.domain.skymap.value_objects import NSide, SkyMapDataset


class SkyMap:
    """
    Entidade de domínio que representa um mapa do céu em HEALPix.
    """

    def __init__(
        self,
        dataset: SkyMapDataset | np.ndarray,
        nside: NSide | int,
        unit: str,
        frame: str = "galactic",
        freq_ghz: float | None = None,
        field: str = "I",
    ):
        # Permitir que callers forneçam um inteiro nside ou o Value Object NSide
        if not isinstance(nside, NSide):
            nside = NSide(nside)

        dataset_vo = (
            dataset if isinstance(dataset, SkyMapDataset) else SkyMapDataset(dataset)
        )
        self._validate(dataset_vo, nside, unit, frame, field)

        # 🔒 atributos internos (imutáveis externamente)
        self._dataset: SkyMapDataset = dataset_vo
        self._nside: NSide = nside

        # 🧾 metadados
        self.unit: str = unit
        self.frame: str = frame
        self.freq_ghz: float | None = freq_ghz
        self.field: str = field

    # --------------------------------------------------
    # Validação de domínio
    # --------------------------------------------------
    @staticmethod
    def _validate(
        data: SkyMapDataset,
        nside: NSide,
        unit: str,
        frame: str,
        field: str,
    ) -> None:
        if not isinstance(data, SkyMapDataset):
            msg = "SkyMap data must be a SkyMapDataset"
            raise InvalidDatasetError(msg)

        if data.ndim is not None and data.ndim != 1:
            msg = "SkyMap must be a 1D HEALPix map"
            raise InvalidDatasetError(msg)

        if data.size is not None and hp.npix2nside(data.size) != nside.value:
            msg = "Data size is inconsistent with nside"
            raise InvalidDatasetError(msg)

        if not unit:
            msg = "Unit must be a non-empty string"
            raise InvalidDatasetError(msg)

        if frame not in {"galactic", "equatorial", "ecliptic"}:
            msg = f"Invalid frame: {frame}"
            raise InvalidDatasetError(msg)

        if field not in {"I", "Q", "U"}:
            msg = "Field must be I, Q or U"
            raise InvalidDatasetError(msg)

    # --------------------------------------------------
    # Interface pública (Application-safe)
    # --------------------------------------------------
    @property
    def data(self) -> np.ndarray:
        """Dados do mapa (read-only)."""
        return self._dataset.to_numpy().copy()

    @property
    def nside(self) -> NSide:
        """NSide como Value Object."""
        return self._nside

    @property
    def nside_value(self) -> int:
        """NSide como inteiro (para DTOs / integração)."""
        return self._nside.value

    @property
    def npix(self) -> int:
        return self._dataset.size or hp.nside2npix(self._nside.value)

    # --------------------------------------------------
    # Operações de domínio
    # --------------------------------------------------
    def copy(self) -> SkyMap:
        dataset_copy = self._dataset.dataset
        if isinstance(dataset_copy, np.ndarray):
            dataset_copy = dataset_copy.copy()
        return SkyMap(
            dataset=dataset_copy,
            nside=self._nside,
            unit=self.unit,
            frame=self.frame,
            freq_ghz=self.freq_ghz,
            field=self.field,
        )

    def apply_mask(self, mask: np.ndarray) -> SkyMap:
        if not isinstance(mask, np.ndarray):
            msg = "Mask must be a numpy array"
            raise TypeError(msg)

        data = self._dataset.to_numpy()

        if mask.shape != data.shape:
            msg = "Mask shape mismatch"
            raise ValueError(msg)

        return SkyMap(
            dataset=data * mask,
            nside=self._nside,
            unit=self.unit,
            frame=self.frame,
            freq_ghz=self.freq_ghz,
            field=self.field,
        )

    # --------------------------------------------------
    # Integração HEALPy
    # --------------------------------------------------
    def alm(self, lmax: int | None = None) -> np.ndarray:
        return hp.map2alm(self._dataset.to_numpy(), lmax=lmax)

    @classmethod
    def from_array(
        cls,
        data: np.ndarray,
        nside: NSide,
        unit: str = "unknown",
        frame: str = "galactic",
        freq_ghz: float | None = None,
        field: str = "I",
    ) -> SkyMap:
        return cls(
            dataset=data,
            nside=nside,
            unit=unit,
            frame=frame,
            freq_ghz=freq_ghz,
            field=field,
        )

    @classmethod
    def from_alm(
        cls,
        alm: np.ndarray,
        nside: NSide,
        unit: str,
        frame: str = "galactic",
        freq_ghz: float | None = None,
        field: str = "I",
    ) -> SkyMap:
        m = hp.alm2map(alm, nside=nside.value)
        return cls(
            dataset=m,
            nside=nside,
            unit=unit,
            frame=frame,
            freq_ghz=freq_ghz,
            field=field,
        )
