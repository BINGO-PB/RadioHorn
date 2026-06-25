"""
ObservationService — conecta o GNU Radio ao HDF5.
Consome espectros da queue do Spectrometer e salva no HDF5.
"""

from __future__ import annotations

import logging
import threading
import queue
import numpy as np
import xarray as xr
from astropy.time import Time

from radioastro.infrastructure.adapters.spectrometer.spectrometer_core import Spectrometer
from radioastro.infrastructure.adapters.hdf5_adapter import HDF5Provider

logger = logging.getLogger(__name__)


class ObservationService:
    """
    Orquestra a captura, processamento e salvamento.
    Conecta o Spectrometer (GNU Radio) ao HDF5Provider.
    """

    def __init__(
        self,
        filepath:        str,
        sample_rate:     float = 20e6,
        center_freq:     float = 1.42e9,
        fft_size:        int   = 4096,
        integration:     int   = 200,
        use_dummy_source:bool  = False,
    ):
        self.filepath    = filepath
        self.fft_size    = fft_size
        self._rodando    = False
        self._thread     = None
        self._linhas     = []
        self._times      = []

        self.spectrometer = Spectrometer(
            sample_rate      = sample_rate,
            center_freq      = center_freq,
            fft_size         = fft_size,
            integration      = integration,
            use_dummy_source = use_dummy_source,
        )
        self.hdf5 = HDF5Provider()

    def _consumir_queue(self):
        """
        Consome espectros da queue do Spectrometer em loop.
        Roda em thread separada para não bloquear a interface.
        """
        while self._rodando:
            try:
                timestamp, espectro = self.spectrometer.queue.get(timeout=1)

                # Converte para dB float64
                dados = espectro.astype(np.float32)

                self._linhas.append(dados)
                self._times.append(Time.now().mjd)

                logger.debug(f"Espectro recebido: t={timestamp:.2f}s shape={dados.shape}")

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Erro ao consumir espectro: {e}")

    def _montar_waterfall(self) -> xr.DataArray:
        """Monta o DataArray com todos os espectros capturados."""
        freqs  = self.spectrometer.get_freq_axis()
        matriz = np.array(self._linhas, dtype=np.float32)

        return xr.DataArray(
            data=matriz,
            dims=["time", "frequency"],
            coords={
                "time":      np.array(self._times),
                "frequency": freqs
            },
            attrs={
                "freq_center": self.spectrometer.get_center_freq(),
                "sample_rate": self.spectrometer.get_sample_rate(),
                "unit":        "dB",
                "fft_size":    self.fft_size,
            }
        )

    def iniciar(self):
        """Inicia o espectrômetro e a thread de consumo."""
        self._rodando = True
        self._linhas  = []
        self._times   = []

        self.spectrometer.start()
        logger.info("Espectrômetro GNU Radio iniciado.")

        self._thread = threading.Thread(
            target=self._consumir_queue, daemon=True
        )
        self._thread.start()
        logger.info("Thread de consumo iniciada.")

    def parar(self) -> xr.DataArray | None:
        """
        Para a observação, salva no HDF5 e retorna o waterfall.
        """
        self._rodando = False

        self.spectrometer.stop()
        self.spectrometer.wait()
        logger.info("Espectrômetro parado.")

        if self._thread:
            self._thread.join(timeout=5)

        if not self._linhas:
            logger.warning("Nenhum espectro capturado.")
            return None

        waterfall = self._montar_waterfall()
        self.hdf5.salvar(waterfall, self.filepath)
        logger.info(f"Waterfall salvo em {self.filepath} — {len(self._linhas)} espectros.")

        return waterfall