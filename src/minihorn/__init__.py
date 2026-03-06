# src/minihorn/__init__.py
"""
Minihorn - Espectrômetro de Radioastronomia

Pacote principal do Minihorn, um espectrômetro de radioastronomia
baseado em GNU Radio e dispositivos USRP.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

from ._version import __author__, __copyright__, __version__

# Importações dos subpacotes
from .spectrometer import (
    AstronomicalSignalGenerator,
    DummySource,
    HDF5Writer,
    ObservationMetadata,
    QueueSink,
    Spectrometer,
    SpectrometerMonitor,
    WriterThread,
)
from .viewer import MinihornScientificViewer, create_app

__all__ = [
    "Spectrometer",
    "DummySource",
    "AstronomicalSignalGenerator",
    "HDF5Writer",
    "SpectrometerMonitor",
    "QueueSink",
    "ObservationMetadata",
    "WriterThread",
    "MinihornScientificViewer",
    "create_app",
]
