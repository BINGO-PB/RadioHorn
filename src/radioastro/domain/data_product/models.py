"""Modelos de domínio para produtos de dados."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TOD:
    path: str
    dataset_name: str


@dataclass
class ObservationProduct:
    product_id: str
    tod: TOD
    metadata: dict[str, str]
