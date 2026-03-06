# src/spectrometer/hdf5_writer.py
"""
Módulo para escrita de dados espectrais em formato HDF5.

Este módulo implementa a classe HDF5Writer que gerencia o armazenamento
de dados de espectrômetro em arquivos HDF5, incluindo metadados de
observação e organização eficiente dos dados temporais.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, Union

import h5py
import numpy as np
from numpy.typing import NDArray

from .spectrometer_metadata import ObservationMetadata


class HDF5Writer:
    """
    Escritor de dados espectrais em formato HDF5.

    Esta classe gerencia a criação e escrita de arquivos HDF5 contendo
    dados de espectrômetro organizados em formato waterfall, com metadados
    completos e compressão otimizada.

    Args:
        telescope (str): Nome do telescópio/estação observacional
        lat (float): Latitude da localização em graus
        lon (float): Longitude da localização em graus
        freq_axis (np.ndarray): Eixo de frequências em Hz
        output_dir (Optional[str]): Diretório de saída. Padrão: diretório atual
        metadata (Optional[ObservationMetadata]): Metadados completos da observação
    """

    def __init__(
        self,
        telescope: str,
        lat: float,
        lon: float,
        freq_axis: NDArray[np.float64],
        output_dir: Optional[Union[str, Path]] = None,
        metadata: Optional[ObservationMetadata] = None,
    ) -> None:
        """Inicializa escritor HDF5 com metadados especificados."""

        # Gerar nome do arquivo com timestamp
        ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"spectrometer_{telescope}_{ts}.h5"

        # Definir caminho completo
        if output_dir:
            filepath = Path(output_dir) / filename
            filepath.parent.mkdir(parents=True, exist_ok=True)
        else:
            filepath = Path(filename)

        # Criar arquivo HDF5
        self.file: h5py.File = h5py.File(str(filepath), "w")
        self.filename: str = str(filepath)

        # Armazenar configurações
        self.freq_axis: NDArray[np.float64] = freq_axis
        self.nchan: int = len(freq_axis)
        self.telescope: str = telescope
        self.metadata: Optional[ObservationMetadata] = metadata

        # Create datasets
        self.waterfall: h5py.Dataset
        self.time: h5py.Dataset

        # Criar estrutura de dados
        self._create_datasets()
        self._write_metadata(telescope, lat, lon)

    def _create_datasets(self) -> None:
        """Cria os datasets HDF5 com configuração otimizada."""

        # Dataset principal: waterfall (tempo x frequência)
        self.waterfall = self.file.create_dataset(
            "waterfall",
            shape=(0, self.nchan),  # Tamanho inicial: 0 linhas
            maxshape=(None, self.nchan),  # Expansível em tempo
            dtype="uint16",  # 16-bit unsigned int
            chunks=(256, self.nchan),  # Chunks otimizados para leitura temporal
            compression="lzf",  # Compressão rápida LZF
            shuffle=True,  # Reordenação de bytes para melhor compressão
        )

        # Dataset de timestamps
        self.time = self.file.create_dataset(
            "time",
            shape=(0,),
            maxshape=(None,),
            dtype="float64",  # Precisão dupla para timestamps
            chunks=(256,),
            compression="lzf",
        )

        # Dataset de frequências (fixo)
        self.file.create_dataset("frequency", data=self.freq_axis, dtype="float64")

        # Adicionar atributos aos datasets após criação
        self.time.attrs["units"] = "seconds (Unix timestamp)"
        self.time.attrs["description"] = "Timestamp for each spectrum"

        self.waterfall.attrs["units"] = "dB"
        self.waterfall.attrs["description"] = "Integrated power spectrum in dB scale"
        self.waterfall.attrs["scale"] = "logarithmic"

    def _write_metadata(self, telescope: str, lat: float, lon: float) -> None:
        """Escreve metadados no arquivo HDF5."""

        # Atributos principais
        self.file.attrs["telescope"] = telescope
        self.file.attrs["latitude"] = lat
        self.file.attrs["longitude"] = lon
        self.file.attrs["creation_time"] = datetime.utcnow().isoformat()
        self.file.attrs["format_version"] = "1.0"
        self.file.attrs["software"] = "Minihorn Spectrometer"
        self.file.attrs["software_version"] = "0.1.0"
        self.file.attrs["institution"] = "BINGO Collaboration"

        # Informações espectrais
        self.file.attrs["nchan"] = self.nchan
        self.file.attrs["freq_min_hz"] = float(self.freq_axis[0])
        self.file.attrs["freq_max_hz"] = float(self.freq_axis[-1])
        self.file.attrs["freq_resolution_hz"] = float(np.diff(self.freq_axis)[0])

        # Adicionar metadados detalhados se disponíveis
        if self.metadata:
            metadata_dict = self.metadata.to_dict()
            for key, value in metadata_dict.items():
                if isinstance(value, dict):
                    # Para dicionários aninhados, converter para string JSON
                    self.file.attrs[f"metadata_{key}"] = str(value)
                else:
                    self.file.attrs[f"metadata_{key}"] = str(value)

        # Unidades e descrições
        self.file["frequency"].attrs["units"] = "Hz"
        self.file["frequency"].attrs["description"] = (
            "Frequency axis for spectral channels"
        )

        # Placeholders para metadados que serão preenchidos durante observação
        self.file.attrs["observation_start"] = ""
        self.file.attrs["observation_end"] = ""
        self.file.attrs["total_integration_time_s"] = 0.0

        if len(spectrum) != self.nchan:
            raise ValueError(
                f"Spectrum length ({len(spectrum)}) != expected channels ({self.nchan})"
            )

        # Obter índice atual (número de espectros já salvos)
        current_index = self.waterfall.shape[0]

        # Expandir datasets
        self.waterfall.resize(current_index + 1, axis=0)
        self.time.resize(current_index + 1, axis=0)

        # Escrever dados
        self.waterfall[current_index] = spectrum
        self.time[current_index] = timestamp

        # Flush para garantir escrita (em intervalos)
        if current_index % 100 == 0:
            self.file.flush()

    def get_num_spectra(self) -> int:
        """Retorna o número de espectros atualmente armazenados."""
        return self.waterfall.shape[0]

    def get_observation_time_range(self) -> Tuple[Optional[float], Optional[float]]:
        """
        Retorna o range temporal da observação.

        Returns:
            tuple: (timestamp_inicial, timestamp_final) ou (None, None) se vazio
        """
        if self.get_num_spectra() == 0:
            return None, None

        return float(self.time[0]), float(self.time[-1])

    def close(self) -> None:
        """Fecha o arquivo HDF5 e finaliza a escrita."""

        # Atualizar metadados finais
        if self.get_num_spectra() > 0:
            t_start, t_end = self.get_observation_time_range()
            if t_start is not None and t_end is not None:
                self.file.attrs["observation_start"] = t_start
                self.file.attrs["observation_end"] = t_end
                self.file.attrs["total_integration_time"] = t_end - t_start

        # Fechar arquivo
        self.file.close()
        print(f"✅ Arquivo HDF5 salvo: {self.filename}")

    def __enter__(self) -> "HDF5Writer":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit - garante fechamento do arquivo."""
        self.close()
