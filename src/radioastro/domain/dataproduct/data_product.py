"""Modelos de domínio para produtos de dados."""

from __future__ import annotations

from dataclasses import dataclass

from radioastro.domain.dataproduct.payload.payload import Payload

from radioastro.domain.dataproduct.metadata.metadata import Metadata


@dataclass(frozen=True)
class DataProduct:
    """Representa um produto de dados científico gerado em uma campanha."""

    product_id: str
    metadata: Metadata
    payload: Payload
