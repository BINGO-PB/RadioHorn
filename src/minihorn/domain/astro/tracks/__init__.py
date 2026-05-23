# domain/tracks/__init__.py
"""
Módulo: src/minihorn/domain/astro/tracks/__init__.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from .factory import TrackFactory
from .models import Tracks
from .types import SatelliteBlocks

__all__ = [
    "SatelliteBlocks",
    "TrackFactory",
    "Tracks",
]
