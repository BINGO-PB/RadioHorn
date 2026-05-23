# infrastructure/files/lit_loader.py
"""
Módulo: src/minihorn/infrastructure/files/lit_loader.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

import logging
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
import dask.array as da

from radioskysims.domain.common.models import AngularRange

from radioskysims.domain.beam.models import Beam

logger = logging.getLogger(__name__)


class LITBeamLoader:
    """
    Adaptador para carregar feixes no formato LIT (Excel .xlsx ou .xlx).
    Retorna diretamente um objeto Beam (com xarray.Dataset).
    """

    def __init__(self, path: str | Path, **kwargs) -> None:
        self.path: Path = self.__check_path(path)
        self.kwargs = kwargs

    def load(self) -> Beam:
        """Carrega o feixe e retorna um Beam (domínio)."""
        ds = self._load(self.path)
        return Beam(ds)

    # ---------- Métodos internos ----------
    def __check_path(self, path: str | Path) -> Path:
        if isinstance(path, str):
            path = Path(path)
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"Arquivo inválido: {path}")
        if path.suffix.lower() not in [".xlsx", ".xlx"]:
            raise ValueError(f"Formato não suportado: {path.suffix}")
        return path

    def _load(self, path: Path) -> xr.Dataset:
        logger.info("Carregando feixe do arquivo LIT")
        beam_dict = self._load_from_file(path)
        df = self._fix_dataframe(beam_dict)
        ds = self._make_dataset(df)
        return ds

    def _load_from_file(self, path: Path) -> dict[str, pd.DataFrame]:
        try:
            return pd.read_excel(path, sheet_name=None)
        except Exception as e:
            logger.exception(f"Erro ao ler {path}: {e}")
            raise
    def _parse_freqs(
        self, beam_dict: dict[str, pd.DataFrame]
    ) -> dict[str, list[float]]:
        freqs: dict[str, list[float]] = {}
        for key, value in beam_dict.items():
            freqs_str = value.columns[1:]
            _freqs = [
                1000 * float(freq.replace("GHz", "").replace(",", "."))
                for freq in freqs_str
                if "GHz" in freq
            ]
            freqs[key] = _freqs
        return freqs

    def _pol_renamer(self, msg: str) -> str:
        msg = msg.strip().upper()
        if "HORIZONTAL" in msg:
            pol = "H"
        elif "VERTICAL" in msg:
            pol = "V"
        else:
            raise ValueError(f"Polarização desconhecida: {msg}")
        if "COPOLAR" in msg:
            pol += "-"
        elif "CROSS" in msg or "CRUZADA" in msg:
            pol += "X"
        else:
            raise ValueError(f"Tipo de polarização desconhecido: {msg}")
        return pol

    def _fix_dataframe(self, beams_dict: dict[str, pd.DataFrame]) -> pd.DataFrame:
        freqs = self._parse_freqs(beams_dict)
        _beams_dict = {}

        for beam_key, beam_value in beams_dict.items():
            _freqs = np.asarray(freqs[beam_key])
            cols = list(beam_value.iloc[0].values)
            beam_data = beam_value.drop(beam_value.index[0])
            beam_data.columns = cols

            _amplitudes = (
                beam_data.filter(regex="Amplitude", axis=1)
                .melt()["value"]
                .reset_index(drop=True)
            )
            _phases = (
                beam_data.filter(regex="Phase", axis=1)
                .melt()["value"]
                .reset_index(drop=True)
            )
            _thetas = np.tile(
                beam_data.filter(regex=r"\(", axis=1).iloc[:, 0].to_numpy(), len(_freqs)
            )
            _freqs = np.tile(_freqs, len(_thetas) // len(_freqs))

            beam_dataframe = pd.DataFrame(
                {
                    "Freq": _freqs,
                    "Theta": _thetas,
                    "Amplitude": _amplitudes,
                    "Phase": _phases,
                }
            )

            pol_key = self._pol_renamer(beam_key)
            beam_dataframe["Polarization"] = pol_key
            _beams_dict[pol_key] = beam_dataframe

        combined_dataframe = pd.concat(_beams_dict.values(), ignore_index=True)
        return combined_dataframe[
            ["Polarization", "Freq", "Theta", "Amplitude", "Phase"]
        ]

    def _make_dataset(self, df: pd.DataFrame) -> xr.Dataset:
        datasets = []

        for pol in df["Polarization"].unique():
            df_pol = df[df["Polarization"] == pol]
            freq_groups = []

            for freq in df_pol["Freq"].unique():
                df_freq = df_pol[df_pol["Freq"] == freq].sort_values("Theta")
                coords = {
                    "theta": (
                        "theta",
                        AngularRange.from_array(df_freq["Theta"].to_numpy()).range.data,
                    ),
                    "frequency": freq,
                    "polarization": pol,
                }
                data_vars = {
                    "amplitude": (
                        "theta",
                        da.from_array(df_freq["Amplitude"].values, chunks=-1),
                    ),
                    "phase": (
                        "theta",
                        da.from_array(df_freq["Phase"].values, chunks=-1),
                    ),
                }
                freq_groups.append(xr.Dataset(data_vars, coords=coords))

            ds_pol = xr.concat(freq_groups, dim="frequency")
            ds_pol = ds_pol.assign_coords(polarization=pol)
            datasets.append(ds_pol)

        ds = xr.concat(datasets, dim="polarization")
        ds["amplitude"] = ds["amplitude"].astype(np.float64)
        ds["phase"] = ds["phase"].astype(np.float64)
        ds = ds.assign_coords(theta=ds.theta.astype(np.float64))
        ds = self._set_units(ds)
        return self._set_attributes(ds)

    def _set_units(self, ds: xr.Dataset) -> xr.Dataset:
        units = {
            "amplitude": "dB",
            "phase": "degree",
            "theta": "radian",
            "frequency": "MHz",
        }
        units_dict = {**units, **self.kwargs.get("units", {})}
        for var, unit in units_dict.items():
            if var in ds:
                ds[var].attrs["units"] = unit
        return ds

    def _set_attributes(self, ds: xr.Dataset) -> xr.Dataset:
        attrs = {
            "source": str(self.path.stem),
            "source_size": f"{Path(self.path).stat().st_size / (1024 * 1024):.2f} MB",
            "last_modified": datetime.fromtimestamp(self.path.stat().st_mtime).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "style": "1-D",
            "description": "Beam data loaded from an Excel file.",
        }
        ds.attrs.update(attrs)
        return ds
  
