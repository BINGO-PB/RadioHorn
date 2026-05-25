"""Payloads de produtos de dados."""

from __future__ import annotations

from dataclasses import dataclass

from radioastro.domain.dataproduct.payload.raw_data import RawData


@dataclass(frozen=True)
class Payload:
    """Representa o conteúdo associado a um produto de dados."""

    raw_data: RawData
    checksum: str
