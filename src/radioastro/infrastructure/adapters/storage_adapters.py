"""Adaptadores de armazenamento científicos."""

from __future__ import annotations


class HDF5Engine:
    def write(self, path: str, data: object) -> None:
        """Escreve dados científicos em HDF5."""
        ...


class ZarrEngine:
    def write(self, path: str, data: object) -> None:
        """Escreve dados científicos em Zarr."""
        ...
