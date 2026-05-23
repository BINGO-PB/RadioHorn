"""
Módulo: src/minihorn/domain/beam/models.py

Descrição:
    Define o modelo de dados Beam (feixe) que representa o padrão de radiação
    do radiotelescópio no domínio angular e espectral. Contém a classe principal
    para avaliação e interpolação de feixes usando xarray.
"""

from __future__ import annotations

from importlib import import_module

import numpy as np
import xarray as xr


class BeamParamsDomain:
    """Entidade de domínio que representa as propriedades físicas de um feixe."""

    def __init__(
        self,
        polarizations: list[str],
        frequencies: list[float],
        has_phase: bool,
        fwhm: np.ndarray,
        directivity: float,
        main_lobe_directivity: float,
        directivity_db: float,
        main_lobe_efficiency: float,
    ):
        self.polarizations = polarizations
        self.frequencies = frequencies
        self.has_phase = has_phase
        self.fwhm = fwhm
        self.directivity = directivity
        self.main_lobe_directivity = main_lobe_directivity
        self.directivity_db = directivity_db
        self.main_lobe_efficiency = main_lobe_efficiency


class Beam:
    """
    Feixe do radiotelescópio no domínio angular e espectral.
    """

    def __init__(self, dataset: xr.Dataset):
        self.dataset = dataset

    def evaluate(
        self,
        *,
        frequency: xr.DataArray,
        angle: xr.DataArray,
        polarization: str | None = None,
    ) -> xr.DataArray:
        """
        Avalia o feixe B(freq, angle).

        Retorna:
            DataArray com dims (..., freq)
        """
        ds = self.dataset

        # Ensure angle axis is ordered to avoid NaN slices in interpolation
        if "angle" in ds.coords:
            ds = ds.sortby("angle")

        # If the beam is defined in degrees but angle is in radians, convert
        if "angle" in ds.coords:
            a_min = float(ds.angle.min())
            a_max = float(ds.angle.max())
            ds_angle_units = str(ds["angle"].attrs.get("units", "")).lower()

            # Prefer explicit units when provided; otherwise use magnitude heuristics.
            if "rad" in ds_angle_units:
                ds_is_degrees = False
            elif "deg" in ds_angle_units:
                ds_is_degrees = True
            else:
                # If the beam spans only a few units, it's almost certainly radians.
                # Degree-based beams usually span O(10-180).
                ds_is_degrees = not (abs(a_min) <= 7.0 and abs(a_max) <= 7.0)

            # Convert only when the beam table and angle argument don't match.
            arg_min = float(angle.min())
            arg_max = float(angle.max())
            arg_looks_radians = abs(arg_min) <= 7.0 and abs(arg_max) <= 7.0

            if ds_is_degrees and arg_looks_radians:
                angle = xr.apply_ufunc(np.rad2deg, angle)
            elif (not ds_is_degrees) and (not arg_looks_radians):
                # Argument looks like degrees but beam is in radians.
                angle = xr.apply_ufunc(np.deg2rad, angle)

        if polarization is not None and "polarization" in ds.dims:
            ds = ds.sel(polarization=polarization)

        # Frequency unit handling: beam tables are often stored in MHz while the
        # simulation grid is in Hz. If units are missing, use magnitude heuristics.
        ds_freq_units = str(ds["frequency"].attrs.get("units", "")).lower()
        arg_freq_units = str(frequency.attrs.get("units", "")).lower()
        try:
            ds_fmax = float(ds["frequency"].max())
        except Exception:
            ds_fmax = None
        try:
            arg_fmax = float(frequency.max())
        except Exception:
            arg_fmax = None

        # Decide conversion to match beam frequency axis.
        if "mhz" in ds_freq_units and "hz" in arg_freq_units:
            frequency = frequency / 1e6
        elif "hz" in ds_freq_units and "mhz" in arg_freq_units:
            frequency = frequency * 1e6
        elif ds_fmax is not None and arg_fmax is not None:
            if ds_fmax < 1e6 and arg_fmax > 1e6:
                # ds likely MHz, argument likely Hz
                frequency = frequency / 1e6
            elif ds_fmax > 1e6 and arg_fmax < 1e6:
                # ds likely Hz, argument likely MHz
                frequency = frequency * 1e6

        return ds["amplitude"].interp(
            frequency=frequency,
            angle=angle,
            kwargs={"fill_value": 0.0},
        )

    def params(self) -> BeamParamsDomain:
        """Calcula as propriedades físicas do feixe e retorna um BeamParamsDomain."""
        BeamProperties = import_module(
            "radioskysims.domain.beam.services"
        ).BeamProperties

        ds_props = BeamProperties.compute_properties(self.dataset)

        return BeamParamsDomain(
            polarizations=self.dataset.polarization.values.tolist(),
            frequencies=self.dataset.frequency.values.tolist(),
            has_phase="phase" in self.dataset,
            fwhm=np.array(ds_props["fwhm"].values),
            directivity=float(np.nanmean(ds_props["directivity"].values)),
            main_lobe_directivity=float(
                np.nanmean(ds_props["main_lobe_directivity"].values)
            ),
            directivity_db=float(np.nanmean(ds_props["directivity_db"].values)),
            main_lobe_efficiency=float(
                np.nanmean(ds_props["main_lobe_efficiency"].values)
            ),
        )
