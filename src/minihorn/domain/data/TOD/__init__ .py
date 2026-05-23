# domain/tod/__init__.py
"""
Módulo: src/minihorn/domain/data/TOD/__init__ .py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from .models import TOD
from .simulator import TODSimulator

__all__ = [
    "TOD",
    "TODSimulator",
]
