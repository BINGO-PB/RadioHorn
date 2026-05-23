"""
src/minihorn/spectrometer/__init__.py

Subpacote do espectrômetro - contém todos os módulos relacionados ao processamento de sinais.
Copyright (c) 2026 BINGO Collaboration
"""


from .dummy_source_fixed import DummySource
from .dummy_source_fixed import AstronomicalSignalGenerator
from .hdf5_writer import HDF5Writer
from .monitor import SpectrometerMonitor
from .queue_sink import QueueSink
from .spectrometer_core import Spectrometer
from .spectrometer_metadata import ObservationMetadata
from .writer_thread import WriterThread

__all__ = [
    "Spectrometer",
    "DummySource",
    "AstronomicalSignalGenerator",
    "HDF5Writer",
    "SpectrometerMonitor",
    "QueueSink",
    "ObservationMetadata",
    "WriterThread",
]
