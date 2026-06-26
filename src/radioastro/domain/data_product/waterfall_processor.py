"""
Processador de Waterfall — converte amostras IQ em espectro de potência.
Responsabilidade: processar amostras IQ em espectro waterfall.
Não sabe de hardware, não sabe de arquivos.
"""

from __future__ import annotations

import numpy as np
import xarray as xr
import dask
import dask.array as da
from astropy.time import Time


class WaterfallProcessor:

    def __init__(self, freq_center: float, sample_rate: float):
        self.freq_center = freq_center
        self.sample_rate = sample_rate

    def processar_linha(self, amostras: np.ndarray) -> np.ndarray:
        """Converte amostras IQ em espectro de potência em dB."""
        espectro = np.fft.fftshift(np.fft.fft(amostras))
        return 10 * np.log10(np.abs(espectro) ** 2 + 1e-10)

    def calcular_frequencias(self, n_amostras: int) -> np.ndarray:
        """Retorna o array de frequências correspondente à FFT."""
        return (
            np.fft.fftshift(np.fft.fftfreq(n_amostras, 1 / self.sample_rate))
            + self.freq_center
        )

    def montar_waterfall(
        self,
        linhas: list[np.ndarray],
        times:  list[float]
    ) -> xr.DataArray:
        """Recebe lista de espectros e tempos MJD, retorna DataArray."""
        n_amostras = linhas[0].shape[0]
        freqs      = self.calcular_frequencias(n_amostras)
        matriz     = np.array(linhas)

        return xr.DataArray(
            data=matriz,
            dims=["time", "frequency"],
            coords={
                "time":      np.array(times),
                "frequency": freqs
            },
            attrs={
                "freq_center": self.freq_center,
                "sample_rate": self.sample_rate,
                "unit":        "dB"
            }
        )

    @dask.delayed
    def _processar_linha_delayed(self, amostras: np.ndarray) -> np.ndarray:
        return self.processar_linha(amostras)

    def processar_paralelo(
        self,
        lista_amostras: list[np.ndarray],
        times:          list[float]
    ) -> xr.DataArray:
        """Processa várias linhas em paralelo usando Dask."""
        tarefas = [self._processar_linha_delayed(a) for a in lista_amostras]
        linhas  = list(dask.compute(*tarefas))
        return self.montar_waterfall(linhas, times)
