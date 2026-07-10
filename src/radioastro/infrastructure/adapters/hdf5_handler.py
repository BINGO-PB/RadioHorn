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
        output_dir:   str  | Path | None = None,
        prefix:       str   = "obs",
        fft_size:     int   = 4096,
        sample_rate:  float = 20e6,
        timezone:     str   = "America/Recife",
        size_mb:      float = 1024.0,
        chunk_mb:     float = 200.0,
        compression:  str   = "lz4",
        metadata: dict = None
    ):
        
        if output_dir is None:
            # Descobre a raiz a partir de infrastructure/adapters/hdf5_handler.py
            raiz_do_repo = Path(__file__).resolve().parents[3] # Sobe os níveis necessários até a raiz
            self.output_dir = raiz_do_repo / "observacoes"
        else:
            self.output_dir = Path(output_dir).expanduser()
        

        self.prefix      = prefix
        self.fft_size    = fft_size
        self.sample_rate = sample_rate
        self.timezone    = timezone
        self.size_mb     = size_mb
        self.chunk_mb    = chunk_mb
        self.compression = compression
        self.metadata = metadata or {}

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

        # Define os caminhos oficiais ditados pelo HDF5Model.py do Luciano Barosi
        self._path_data = "Beam_0/Band_0/Astronomy/Data"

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
        """Cria novo arquivo HDF5 com estrutura base usando os caminhos do HDF5Model."""
        filename = self._set_filename(new_part=False)
        logger.info(f"Criando arquivo HDF5: {filename}")

        self._file_obj = h5py.File(filename, "w")
        self._offset   = 0

        # Estrutura base seguindo a árvore hierárquica oficial
        self._file_obj.create_group(self._path_data)
        self._file_obj.create_group(f"{self._path_data}/Parameters")

        # Atributos globais salvos no nó raiz do arquivo (.attrs)
        self._file_obj.attrs["sample_rate"]  = self.sample_rate
        self._file_obj.attrs["fft_size"]     = self.fft_size
        self._file_obj.attrs["created_utc"]  = self._start.isoformat()
        self._file_obj.attrs["timezone"]     = self.timezone

        for key, value in self.metadata.items():
            # O HDF5 não aceita valores nulos direto, então garantimos que vire string se for None
            self._file_obj.attrs[key] = value if value is not None else "N/A"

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
        """Cria o dataset principal SKY com tamanho expansível."""
        sky_path = f"{self._path_data}/SKY"
        time_path = f"{self._path_data}/Parameters/Timestamp"

        if sky_path not in self._file_obj:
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

            self._file_obj.create_dataset(sky_path, **kwargs)
            self._file_obj.create_dataset(
                time_path,
                shape=(0,), maxshape=(None,), dtype=np.float64
            )

    def _escrever_espectro(self, espectro: np.ndarray, timestamp: float) -> None:
        """Escreve um espectro e seu timestamp no arquivo."""
        _start = time.perf_counter()
        sky_path = f"{self._path_data}/SKY"
        time_path = f"{self._path_data}/Parameters/Timestamp"

        with self._dataset_lock:
            if sky_path not in self._file_obj:
                with self._dataset_creation_lock:
                    self._criar_dataset_waterfall()

            ds   = self._file_obj[sky_path]
            ds_t = self._file_obj[time_path]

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
        """Salva o eixo de frequências no local oficial do HDF5Model."""
        if not self._file_obj:
            self.criar_arquivo()
        
        freq_path = f"{self._path_data}/Parameters/Frequency"
        if freq_path in self._file_obj:
            del self._file_obj[freq_path]
            
        self._file_obj.create_dataset(freq_path, data=freqs.astype(np.float64))
        self._file_obj.flush()

    def salvar_lote(
        self,
        espectros:  list[np.ndarray],
        timestamps: list[float]
    ) -> None:
        """Salva um lote de espectros em paralelo."""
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
        """Salva um DataArray completo em BLOCO."""
        if not self._file_obj:
            self.criar_arquivo()

        # 1. Extrai os dados do Xarray
        freqs    = waterfall.coords["frequency"].values
        times    = waterfall.coords["time"].values
        dados_2d = waterfall.values

        # 2. Salva o eixo X (frequências)
        self.salvar_frequencias(freqs)

        sky_path = f"{self._path_data}/SKY"
        time_path = f"{self._path_data}/Parameters/Timestamp"

        # 3. Grava o bloco de uma só vez
        with self._dataset_lock:
            if sky_path not in self._file_obj:
                with self._dataset_creation_lock:
                    self._criar_dataset_waterfall()

            ds   = self._file_obj[sky_path]
            ds_t = self._file_obj[time_path]

            tamanho_atual = ds.shape[0]
            novas_linhas  = dados_2d.shape[0]

            # Expande o dataset UMA ÚNICA VEZ para caber o bloco todo
            ds.resize((tamanho_atual + novas_linhas, self.fft_size))
            ds_t.resize((tamanho_atual + novas_linhas,))

            # Injeta a matriz inteira de uma só vez!
            ds[tamanho_atual : tamanho_atual + novas_linhas, :] = dados_2d.astype(np.float32)
            ds_t[tamanho_atual : tamanho_atual + novas_linhas]  = times
            
            self._register.append({
                "timestamp": self._get_timestamp_utc().isoformat(),
                "tempo_escrita_s": 0.0,
                "tamanho_bytes": dados_2d.nbytes,
            })

        # 4. Força a escrita no disco e verifica rotação
        self._file_obj.flush()
        self._verificar_tamanho()

    def salvar_metadados(self) -> None:
        """Salva tabela de metadados de performance da escrita."""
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
        """Carrega um arquivo HDF5 e retorna como DataArray estruturado."""
        sky_path = f"{self._path_data}/SKY"
        freq_path = f"{self._path_data}/Parameters/Frequency"
        time_path = f"{self._path_data}/Parameters/Timestamp"

        with h5py.File(filepath, "r") as f:
            data = f[sky_path][:]
            freq = f[freq_path][:]
            time = f[time_path][:]
            
            # Carrega os atributos globais (.attrs) do arquivo
            atributos = dict(f.attrs)

        return xr.DataArray(
            data=data,
            dims=["time", "frequency"],
            coords={"time": time, "frequency": freq},
            attrs=atributos
        )