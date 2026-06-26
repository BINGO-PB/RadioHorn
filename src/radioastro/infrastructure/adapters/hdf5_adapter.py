import h5py
import numpy as np
import xarray as xr
import pathlib


class HDF5Provider:
    """
    Responsabilidade: única interface com arquivos HDF5.
    Só lê e salva DataArrays — não processa, não captura.
    """

    def salvar(self, waterfall: xr.DataArray, filepath: str):
        """Salva um DataArray de waterfall em arquivo HDF5."""
        pathlib.Path(filepath).parent.mkdir(parents=True, exist_ok=True)

        with h5py.File(filepath, "w") as f:
            f.create_dataset(
                "data/waterfall",
                data=waterfall.values,
                compression="gzip"
            )
            f.create_dataset(
                "header/frequency",
                data=waterfall.coords["frequency"].values
            )
            f.create_dataset(
                "header/time",
                data=waterfall.coords["time"].values
            )

    def carregar(self, filepath: str) -> xr.DataArray:
        """Carrega um arquivo HDF5 e retorna como DataArray."""
        with h5py.File(filepath, "r") as f:
            data = f["data/waterfall"][:]
            freq = f["header/frequency"][:]
            time = f["header/time"][:]

        return xr.DataArray(
            data=data,
            dims=["time", "frequency"],
            coords={
                "time":      time,
                "frequency": freq
            }
        )

    def carregar_lazy(self, filepath: str) -> xr.DataArray:
        """
        Carrega sem trazer tudo para memória.
        Ideal para arquivos grandes — usa Dask por baixo.
        """
        import dask.array as da

        with h5py.File(filepath, "r") as f:
            data = da.from_array(f["data/waterfall"], chunks=(100, 4096))
            freq = f["header/frequency"][:]
            time = f["header/time"][:]

        return xr.DataArray(
            data=data,
            dims=["time", "frequency"],
            coords={
                "time":      time,
                "frequency": freq
            }
        )