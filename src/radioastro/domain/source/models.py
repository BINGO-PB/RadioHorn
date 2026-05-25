"""Modelos de domínio para fontes astronômicas."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TargetPosition:
    ra_deg: float
    dec_deg: float
    epoch: str


@dataclass
class AstroSource:
    source_id: str
    name: str
    position: TargetPosition
    flux_jy: float


@dataclass
class RadioSource(AstroSource):
    catalog_name: str
