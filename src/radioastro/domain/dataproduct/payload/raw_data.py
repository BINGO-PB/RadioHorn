"""Dados brutos de produtos de dados."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RawData:
    """Dados observacionais brutos coletados pelo sistema."""

    sample_rate: float
    data: bytes
