#!/usr/bin/env python
"""
HDF5 Sink — bloco GNU Radio para escrita direta em HDF5.
Portado do legado (gr_uirapuru/hdf5_sink.py).

Responsabilidade: receber vetores espectrais do flowgraph GNU Radio
e salvar diretamente em arquivo HDF5 com rotação automática por tamanho.
"""

import time
from datetime import datetime
from pathlib import Path

import h5py
import hdf5plugin
import numpy as np
from gnuradio import gr

logger = gr.logger("HDF5_SINK")


class HDF5Sink(gr.sync_block):
    """
    Bloco sink GNU Radio que escreve espectros em arquivo HDF5.
    Portado e adaptado do legado — nomes em português, estrutura alinhada
    com o HDF5Handler e HDF5Provider do novo projeto.

    Args:
        vec_length:  número de canais FFT
        output_dir:  diretório de saída (fora do repositório)
        prefix:      prefixo do nome do arquivo
        size_mb:     tamanho máximo do arquivo em MB antes de rotacionar
        chunk_mb:    tamanho do chunk de escrita em MB
        compression: usar compressão Bitshuffle (True/False)
        intype:      tipo de dado de entrada (float, complex, int)
    """

    def __init__(
        self,
        vec_length:  int   = 4096,
        output_dir:  str   = "~/MiniHorn/observacoes",
        prefix:      str   = "obs",
        size_mb:     float = 1024.0,
        chunk_mb:    float = 50.0,
        compression: bool  = True,
        intype             = float,
    ):
        self._start_time = datetime.now()
        self.vec_length  = vec_length
        self.output_dir  = Path(output_dir).expanduser()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.prefix      = prefix
        self.size_bytes  = size_mb  * 1024 * 1024
        self.chunk_bytes = chunk_mb * 1024 * 1024
        self.compression = compression
        self.part        = 0

        # Tipo de dado
        if intype == complex:
            self.datatype = np.complex64
        elif intype == float:
            self.datatype = np.float32
        elif intype == int:
            self.datatype = np.int32
        else:
            raise ValueError(f"Tipo não suportado: {intype}")

        gr.sync_block.__init__(
            self,
            name="hdf5_sink",
            in_sig=[(self.datatype, self.vec_length)],
            out_sig=None,
        )

        # Buffers internos
        self._data  = np.zeros((1, self.vec_length), dtype=self.datatype)
        self._times = np.zeros((1, 1), dtype=np.float64)
        self._t0    = time.perf_counter_ns()
        self._h5    = None
        self._spectrum_ds = None
        self._time_ds     = None

    # -------------------------
    # Arquivo
    # -------------------------

    def _criar_arquivo(self) -> None:
        """Cria novo arquivo HDF5 com datasets expansíveis."""
        self.part += 1
        fname = (
            self.output_dir /
            f"{self.prefix}_{self._start_time.strftime('%Y_%m_%d_%H_%M_%S')}"
            f"_{self.part:03d}.h5"
        )

        self._h5 = h5py.File(str(fname), "w")
        self._h5.attrs["file_name"] = str(fname)
        self._h5.attrs["vec_length"] = self.vec_length

        kwargs_spectrum = {
            "shape":    (1, self.vec_length),
            "maxshape": (None, self.vec_length),
            "dtype":    self.datatype,
            "chunks":   True,
        }
        kwargs_time = {
            "shape":    (1, 1),
            "maxshape": (None, 1),
            "dtype":    np.float64,
            "chunks":   True,
        }

        if self.compression:
            kwargs_spectrum.update(hdf5plugin.Bitshuffle())
            kwargs_time.update(hdf5plugin.Bitshuffle())

        self._spectrum_ds = self._h5.create_dataset("data/waterfall", **kwargs_spectrum)
        self._time_ds     = self._h5.create_dataset("header/time",    **kwargs_time)

        logger.debug(f"Arquivo criado: {fname}")

    def _salvar_buffer(self) -> None:
        """Salva buffer acumulado no HDF5 e verifica rotação."""
        if not self._h5:
            self._criar_arquivo()

        idx_s = self._spectrum_ds.shape[0]
        idx_t = self._time_ds.shape[0]

        self._spectrum_ds.resize((idx_s + self._data.shape[0],  self.vec_length))
        self._time_ds.resize(   (idx_t + self._times.shape[0], 1))

        self._spectrum_ds[idx_s:] = self._data
        self._time_ds[idx_t:]     = self._times

        logger.debug(f"Buffer salvo: {self._data.shape[0]} espectros")

        # Rotaciona se ultrapassou o tamanho máximo
        if self._spectrum_ds.nbytes >= self.size_bytes:
            fname = self._h5.attrs["file_name"]
            self._h5.close()
            logger.debug(f"Arquivo rotacionado: {fname}")
            self._h5 = None
            self._criar_arquivo()

        # Limpa buffers
        self._data  = np.zeros((1, self.vec_length), dtype=self.datatype)
        self._times = np.zeros((1, 1), dtype=np.float64)

    # -------------------------
    # GNU Radio
    # -------------------------

    def work(self, input_items, output_items) -> int:
        """Processa itens de entrada e acumula no buffer."""
        for espectro in input_items[0]:
            t_elapsed = (time.perf_counter_ns() - self._t0) / 1e9
            self._data  = np.vstack((self._data,  np.round(espectro, decimals=4)))
            self._times = np.vstack((self._times, [[t_elapsed]]))

            if self._data.nbytes >= self.chunk_bytes:
                self._salvar_buffer()

        return len(input_items[0])

    def stop(self) -> bool:
        """Para o bloco e salva dados restantes."""
        self._salvar_buffer()
        if self._h5:
            fname = self._h5.attrs["file_name"]
            self._h5.close()
            self._h5 = None
            logger.debug(f"Arquivo fechado: {fname}")
        return True