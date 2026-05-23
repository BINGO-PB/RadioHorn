"""  
Módulo: src/minihorn/domain/beam/properties.py

Descrição:
    Cálculo de propriedades físicas do feixe de radiação.
    Implementa métodos para calcular FWHM (Full Width at Half Maximum),
    diretividade e outras métricas importantes de antenas.
"""

from __future__ import annotations

import numpy as np
import xarray as xr

from .models import Beam


class BeamProperties:
    """
    Calcula propriedades físicas do feixe de radiação.

    Métodos para computar métricas importantes como FWHM (largura à meia altura),
    diretividade e diretividade em dB.
    """

    @staticmethod
    def compute(beam: Beam) -> Beam:
        """
        Computa propriedades físicas do feixe (FWHM, diretividade).

        Args:
            beam (Beam): Feixe para calcular propriedades.

        Returns:
            Beam: Novo feixe com propriedades adicionadas ao dataset:
                - fwhm: Largura à meia altura (Full Width at Half Maximum)
                - directivity: Diretividade linear
                - directivity_db: Diretividade em decibéis

        Notes:
            A diretividade é calculada como D = (2π * Pmax) / ∫P(θ)dθ
        """
        ds = beam.dataset
        angles = np.deg2rad(ds.angle.values)
        dtheta = np.gradient(angles)

        def _compute_one(power):
            pmax = power.max()
            half = pmax / 2
            idx = np.where(power >= half)[0]
            fwhm = ds.angle[idx[-1]] - ds.angle[idx[0]] if len(idx) >= 2 else np.nan
            integral = np.sum(power * dtheta)
            d = (2 * np.pi * pmax) / integral if integral > 0 else np.nan
            return fwhm, d, 10 * np.log10(d) if d > 0 else np.nan

        fwhm, directivity, directivity_db = xr.apply_ufunc(
            _compute_one,
            ds["amplitude"] ** 2,
            input_core_dims=[["angle"]],
            output_core_dims=[[], [], []],
            vectorize=True,
            dask="parallelized",
            output_dtypes=[float, float, float],
        )
        ds_props = xr.Dataset(
            {
                "fwhm": fwhm,
                "directivity": directivity,
                "directivity_db": directivity_db,
            }
        )
        return Beam(ds.update(ds_props))
