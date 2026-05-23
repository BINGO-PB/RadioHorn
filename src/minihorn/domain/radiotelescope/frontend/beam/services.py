# domain/beam/services.py
"""
Módulo: src/minihorn/domain/radiotelescope/frontend/beam/services.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

import numpy as np
import xarray as xr

from radioskysims.domain.beam.models import Beam
from radioskysims.infrastructure.logging_config import get_logger

logger = get_logger("radioskysims.beam")


# =====================================================
# 🔧 Operações diretas sobre o Beam (normalização, corte etc.)
# =====================================================


class BeamOperation:
    """
    Serviços para manipulação do Beam (normalização, recorte, simetrização, etc.)
    """

    @staticmethod
    def normalize(beam: Beam) -> Beam:
        try:
            logger.info("beam_normalize_start", beam_dims=dict(beam.dataset.sizes))
            ds = beam.dataset
            max_amp = ds["amplitude"].max().item()
            ds["amplitude"] = ds["amplitude"] / max_amp
            logger.info("beam_normalize_success", max_amplitude=max_amp)
            return Beam(ds)
        except Exception as e:
            logger.exception("beam_normalize_failed", error=str(e))
            raise

    @staticmethod
    def slice_angular_range(beam: Beam, min_angle: float, max_angle: float) -> Beam:
        try:
            logger.info(
                "beam_slice_start",
                min_angle_deg=min_angle,
                max_angle_deg=max_angle,
            )
            ds = beam.dataset.sel(angle=slice(min_angle, max_angle))
            logger.info("beam_slice_success", output_points=len(ds.angle))
            return Beam(ds)
        except Exception as e:
            logger.exception(
                "beam_slice_failed",
                min_angle=min_angle,
                max_angle=max_angle,
                error=str(e),
            )
            raise

    @staticmethod
    def interpolate_angular_range(beam: Beam, new_angles: np.ndarray) -> Beam:
        try:
            logger.info(
                "beam_interpolate_start",
                original_points=len(beam.dataset.angle),
                new_points=len(new_angles),
            )
            ds = beam.dataset.interp(angle=new_angles)
            logger.info("beam_interpolate_success", new_points=len(ds.angle))
            return Beam(ds)
        except Exception as e:
            logger.exception(
                "beam_interpolate_failed",
                num_new_angles=len(new_angles),
                error=str(e),
            )
            raise

    @staticmethod
    def symmetrize(beam: Beam) -> Beam:
        ds = beam.dataset
        mean_amp = (
            ds["amplitude"] + ds["amplitude"].isel(angle=slice(None, None, -1))
        ) / 2
        ds["amplitude"] = mean_amp
        return Beam(ds)


# =====================================================
# 📊 Cálculo de propriedades físicas do feixe
# =====================================================


class BeamProperties:
    """
    Calcula propriedades derivadas de um Beam (FWHM, diretividade, eficiência, etc.)
    """

    @staticmethod
    def compute_properties(ds: xr.Dataset) -> xr.Dataset:
        """
        Calcula propriedades do feixe por (polarization, frequency).
        Retorna um novo Dataset com as métricas calculadas.
        """
        try:
            num_pols = len(ds.polarization.values)
            num_freqs = len(ds.frequency.values)
            logger.info(
                "beam_properties_compute_start",
                polarizations=num_pols,
                frequencies=num_freqs,
            )

            angles = ds.angle.values
            dtheta = np.gradient(np.deg2rad(angles))

            fwhm = []
            directivity = []
            main_lobe_directivity = []
            directivity_db = []
            main_lobe_efficiency = []

            for pol in ds.polarization.values:
                f_fwhm, f_d, f_md, f_ddb, f_eff = [], [], [], [], []
                for f in ds.frequency.values:
                    amp = ds.sel(polarization=pol, frequency=f)["amplitude"].values
                    power = amp**2
                    p_max = power.max()

                    # --- FWHM ---
                    half_power = p_max / 2
                    idx = np.where(power >= half_power)[0]
                    if len(idx) >= 2:
                        width = angles[idx[-1]] - angles[idx[0]]
                    else:
                        width = np.nan
                    f_fwhm.append(width)

                    # --- Diretividade ---
                    integral = np.sum(power * dtheta)
                    d = (2 * np.pi * p_max) / integral if integral > 0 else np.nan
                    f_d.append(d)
                    f_ddb.append(10 * np.log10(d) if d > 0 else np.nan)

                    # --- Main lobe ---
                    if not np.isnan(width):
                        theta_max = angles[np.argmax(power)]
                        mask = (angles >= theta_max - width / 2) & (
                            angles <= theta_max + width / 2
                        )
                        integral_main = np.sum(power[mask] * dtheta[mask])
                    else:
                        integral_main = np.nan

                    if integral_main and integral_main > 0:
                        d_main = (2 * np.pi * p_max) / integral_main
                        eff = integral_main / integral
                    else:
                        d_main, eff = np.nan, np.nan

                    f_md.append(d_main)
                    f_eff.append(eff)

                fwhm.append(f_fwhm)
                directivity.append(f_d)
                main_lobe_directivity.append(f_md)
                directivity_db.append(f_ddb)
                main_lobe_efficiency.append(f_eff)

            coords = {
                "polarization": ds.polarization.values,
                "frequency": ds.frequency.values,
            }

            result = xr.Dataset(
                {
                    "fwhm": (coords.keys(), np.array(fwhm)),
                    "directivity": (coords.keys(), np.array(directivity)),
                    "main_lobe_directivity": (
                        coords.keys(),
                        np.array(main_lobe_directivity),
                    ),
                    "directivity_db": (coords.keys(), np.array(directivity_db)),
                    "main_lobe_efficiency": (
                        coords.keys(),
                        np.array(main_lobe_efficiency),
                    ),
                },
                coords=coords,
            )
            logger.info("beam_properties_compute_success")
            return result
        except Exception as e:
            logger.exception("beam_properties_compute_failed", error=str(e))
            raise
