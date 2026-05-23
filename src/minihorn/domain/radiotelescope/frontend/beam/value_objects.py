# domain/beam/value_objects.py
"""
Módulo: src/minihorn/domain/radiotelescope/frontend/beam/value_objects.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from enum import Enum


class Polarization(Enum):
    H = "H"
    V = "V"
    HX = "HX"
    VX = "VX"
    UNDEFINED = "UNDEFINED"