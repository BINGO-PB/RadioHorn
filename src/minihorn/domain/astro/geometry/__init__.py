# domain/geometry/__init__.py
"""
Módulo: src/minihorn/domain/astro/geometry/__init__.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from .interface import GeometryProvider
from .skyfield_provider import SkyfieldGeometryProvider

__all__ = [
    "GeometryProvider",
    "SkyfieldGeometryProvider",
]
