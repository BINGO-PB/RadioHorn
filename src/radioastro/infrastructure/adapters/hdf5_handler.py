"""
HDF5Handler — portado e simplificado do legado.

Responsabilidade: escrita científica eficiente em HDF5 com:
- Escrita paralela via ThreadPoolExecutor
- Rotação automática de arquivos por tamanho
- Metadados automáticos com timestamps UTC
- Compressão via hdf5plugin

Diferente do HDF5Provider (simples, para desenvolvimento),
este handler é para uso em produção com dados reais.
"""

from __future__ import annotations

import logging
import os
import time
from concurrent.futures import ALL_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime
from pathlib import Path
from threading import Lock, RLock, Thread
from typing import Optional

import h5py
import numpy as np
import pytz
import xarray as xr
from astropy.table import Table, vstack

logger = logging.getLogger(__name__)


class HDF5Handler:
    """
    Handler de HDF5 para produção.
    Portado e simplificado do legado — sem MPI, sem múltiplos beams.
    Foco no pipeline Minihorn: single beam, single band, modo SKY.
    """

    def __init__(
        self,
        output_dir:   str   = "~/MiniHorn/observacoes",
        prefix:       str   = "obs",
        fft_size:     int   = 4096,
        sample_rate:  float = 20e6,
        timezone:     str   = "America/Recife",
        size_mb:      float = 1024.0,
        chunk_mb:     float = 200.0,
        compression:  str   = "lz4",
    ):
        self.output_dir  = Path(output_dir).expanduser()
        self.prefix      = prefix
        self.fft_size    = fft_size
        self.sample_rate = sample_rate
        self.timezone    = timezone
        self.size_mb     = size_mb
        self.chunk_mb    = chunk_mb
        self.compression = compression

        # Estado interno
        self._file_obj   = None
        self._hdf5_file  = None
        self._part       = 0
        self._start      = self._get_timestamp_utc()
        self._register   = []
        self._offset     = 0

        # Locks para escrita paralela
        self._dataset_lock          = RLock()
        self._dataset_creation_lock = Lock()

        # Calcula buffer baseado no tamanho do chunk
        self._buffer = int(
            chunk_mb * 1024 * 1024 / (fft_size * np.dtype("float32").itemsize)
        )

        # Garante que o diretório de saída existe
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # -------------------------
    # Tempo
    # -------------------------

    def _get_timestamp_utc(self) -> datetime:
        """Retorna timestamp atual em UTC."""
        tz  = pytz.timezone(self.timezone)
        now = tz.localize(datetime.now()).astimezone(pytz.utc).replace(tzinfo=None)
        return now

    # -------------------------
    # Arquivo
    # -------------------------

    def _set_filename(self, new_part: bool = True) -> str:
        """Gera nome do arquivo com timestamp e número de parte."""
        if new_part:
            self._part += 1
        else:
            self._start = self._get_timestamp_utc()
            self._part  = 1

        filename = (
            self.output_dir /
            f"{self.prefix}_{self._start.strftime('%Y_%m_%d_%H_%M_%S')}_part{self._part:03d}.h5"
        )
        self._hdf5_file = str(filename)
        return self._hdf5_file

    def criar_arquivo(self) -> None:
        """Cria novo arquivo HDF5 com estrutura base."""
        filename = self._set_filename(new_part=False)
        logger.info(f"Criando arquivo HDF5: {filename}")

        self._file_obj = h5py.File(filename, "w")
        self._offset   = 0

        # Estrutura base
        self._file_obj.create_group("data")
        self._file_obj.create_group("header")

        # Atributos globais
        self._file_obj.attrs["sample_rate"]  = self.sample_rate
        self._file_obj.attrs["fft_size"]     = self.fft_size
        self._file_obj.attrs["created_utc"]  = self._start.isoformat()
        self._file_obj.attrs["timezone"]     = self.timezone

        logger.info(f"Arquivo criado com buffer de {self._buffer} espectros.")

    def _verificar_tamanho(self) -> None:
        """Rotaciona o arquivo se ultrapassar o limite de tamanho."""
        if not self._hdf5_file:
            return
        size_mb = os.path.getsize(self._hdf5_file) / (1024 ** 2)
        if size_mb > self.size_mb:
            logger.info(f"Arquivo atingiu {size_mb:.1f} MB — rotacionando.")
            self.fechar()
            self._set_filename(new_part=True)
            self.criar_arquivo()

    # -------------------------
    # Datasets
    # -------------------------

    def _criar_dataset_waterfall(self) -> None:
        """Cria o dataset principal de waterfall com tamanho expansível."""
        if "data/waterfall" not in self._file_obj:
            if self.compression == "lz4":
                import hdf5plugin
                compressor = hdf5plugin.LZ4()
            else:
                compressor = None

            kwargs = {
                "shape":    (0, self.fft_size),
                "maxshape": (None, self.fft_size),
                "dtype":    np.float32,
                "chunks":   (min(self._buffer, 100), self.fft_size),
            }
            if compressor:
                kwargs.update(compressor)

            self._file_obj.create_dataset("data/waterfall", **kwargs)
            self._file_obj.create_dataset(
                "header/time",
                shape=(0,), maxshape=(None,), dtype=np.float64
            )
            self._file_obj.create_dataset(
                "header/frequency",
                data=np.zeros(self.fft_size, dtype=np.float64)
            )

    def _escrever_espectro(self, espectro: np.ndarray, timestamp: float) -> None:
        """Escreve um espectro e seu timestamp no arquivo."""
        _start = time.perf_counter()

        with self._dataset_lock:
            if "data/waterfall" not in self._file_obj:
                with self._dataset_creation_lock:
                    self._criar_dataset_waterfall()

            ds   = self._file_obj["data/waterfall"]
            ds_t = self._file_obj["header/time"]

            # Expande os datasets
            ds.resize((ds.shape[0] + 1, self.fft_size))
            ds_t.resize((ds_t.shape[0] + 1,))

            ds[-1, :]  = espectro.astype(np.float32)
            ds_t[-1]   = timestamp

        _elapsed = time.perf_counter() - _start
        self._register.append({
            "timestamp": self._get_timestamp_utc().isoformat(),
            "tempo_escrita_s": _elapsed,
            "tamanho_bytes": espectro.nbytes,
        })

    # -------------------------
    # API pública
    # -------------------------

    def salvar_frequencias(self, freqs: np.ndarray) -> None:
        """Salva o eixo de frequências no header."""
        if not self._file_obj:
            self.criar_arquivo()
        if "header/frequency" in self._file_obj:
            del self._file_obj["header/frequency"]
        self._file_obj.create_dataset("header/frequency", data=freqs.astype(np.float64))
        self._file_obj.flush()

    def salvar_lote(
        self,
        espectros:  list[np.ndarray],
        timestamps: list[float]
    ) -> None:
        """
        Salva um lote de espectros em paralelo.
        Portado de write_ds() do legado com ThreadPoolExecutor.
        """
        if not self._file_obj:
            self.criar_arquivo()

        with ThreadPoolExecutor() as executor:
            futures = [
                executor.submit(self._escrever_espectro, esp, ts)
                for esp, ts in zip(espectros, timestamps)
            ]
            wait(futures, return_when=ALL_COMPLETED)

        self._file_obj.flush()
        self._verificar_tamanho()

    def salvar_waterfall(self, waterfall: xr.DataArray) -> None:
        """
        Salva um DataArray completo — interface compatível com HDF5Provider.
        Usa escrita paralela internamente.
        """
        if not self._file_obj:
            self.criar_arquivo()

        freqs      = waterfall.coords["frequency"].values
        times      = waterfall.coords["time"].values
        espectros  = [waterfall.values[i] for i in range(waterfall.shape[0])]

        self.salvar_frequencias(freqs)
        self.salvar_lote(espectros, list(times))

    def salvar_metadados(self) -> None:
        """Salva tabela de metadados de escrita no HDF5."""
        if not self._register or not self._file_obj:
            return

        table = Table(rows=self._register)

        def _write():
            with self._dataset_lock:
                table.write(
                    self._file_obj,
                    path="metadata/registro",
                    append=True,
                    overwrite=True
                )
                self._file_obj.flush()
                self._register = []
                logger.debug("Metadados salvos.")

        t = Thread(target=_write)
        t.start()
        t.join()

    def fechar(self) -> None:
        """Fecha o arquivo HDF5 com segurança."""
        if self._file_obj:
            self.salvar_metadados()
            self._file_obj.flush()
            self._file_obj.close()
            self._file_obj = None
            logger.info(f"Arquivo fechado: {self._hdf5_file}")

    def carregar(self, filepath: str) -> xr.DataArray:
        """Carrega um arquivo HDF5 e retorna como DataArray."""
        with h5py.File(filepath, "r") as f:
            data = f["data/waterfall"][:]
            freq = f["header/frequency"][:]
            time = f["header/time"][:]

        return xr.DataArray(
            data=data,
            dims=["time", "frequency"],
            coords={"time": time, "frequency": freq}
        )