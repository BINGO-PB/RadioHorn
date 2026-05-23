# infrastructure/files/custom_loader.py
"""
Módulo: src/minihorn/infrastructure/files/custom_loader.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

import importlib.util
import numpy as np
import xarray as xr
from radioskysims.domain.beam.models import Beam


class CustomBeamLoader:
    """
    Carrega um feixe a partir de um módulo Python customizado (.py)
    que define funções: amplitude(pol, freq, angle) e opcionalmente phase(pol, freq, angle).
    """

    def __init__(self, path: str, polarizations, frequencies, angles):
        self.path = path
        self.polarizations = polarizations
        self.frequencies = frequencies
        self.angles = angles

    def load(self) -> Beam:
        spec = importlib.util.spec_from_file_location("custom_beam", self.path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        amplitudes = np.zeros(
            (len(self.polarizations), len(self.frequencies), len(self.angles))
        )
        phases = np.zeros_like(amplitudes)

        for i, pol in enumerate(self.polarizations):
            for j, f in enumerate(self.frequencies):
                for k, a in enumerate(self.angles):
                    amplitudes[i, j, k] = module.amplitude(pol, f, a)
                    if hasattr(module, "phase"):
                        phases[i, j, k] = module.phase(pol, f, a)

        ds = xr.Dataset(
            data_vars=dict(
                amplitude=(["polarization", "frequency", "angle"], amplitudes),
                phase=(["polarization", "frequency", "angle"], phases),
            ),
            coords=dict(
                polarization=self.polarizations,
                frequency=self.frequencies,
                angle=self.angles,
            ),
        )
        return Beam(ds)
