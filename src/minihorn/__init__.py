# src/minihorn/__init__.py
"""
Minihorn - Espectrômetro de Radioastronomia

Pacote principal do Minihorn, um espectrômetro de radioastronomia
baseado em GNU Radio e dispositivos USRP.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

__version__ = "0.1.0"
__author__ = "BINGO Collaboration"
__email__ = "contact@bingo-collaboration.org"

# Importações principais
from .dummy_source import DummySource
from .spectrometer_core import Spectrometer

__all__ = ["Spectrometer", "DummySource"]
