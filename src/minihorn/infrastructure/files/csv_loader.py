# infrastructure/files/csv_loader.py
"""
Módulo: src/minihorn/infrastructure/files/csv_loader.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

import pandas as pd
import xarray as xr
from radioskysims.domain.beam.models import Beam


class CSVBeamLoader:
    """
    Carrega feixes (Beam) a partir de arquivos CSV.
    Espera colunas: [polarization, frequency, angle, amplitude, (opcional phase)].
    """

    def __init__(self, path: str):
        self.path = path

    def load(self) -> Beam:
        df = pd.read_csv(self.path)

        # Colunas opcionais
        if "polarization" not in df.columns:
            df["polarization"] = "UNDEFINED"
        if "phase" not in df.columns:
            df["phase"] = 0.0

        # Converter para xarray Dataset
        ds = df.set_index(["polarization", "frequency", "angle"]).to_xarray()

        # Garantir tipos corretos
        ds["amplitude"] = ds["amplitude"].astype("float32")
        ds["phase"] = ds["phase"].astype("float32")

        return Beam(ds)
