"""Metadados de produtos de dados."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Metadata:
    """Informações descritivas de um produto de dados."""

    title: str
    description: str
    creator: str
