# src/minihorn/spectrometer_metadata.py
"""
Módulo para gerenciamento de metadados de observações astronômicas.

Este módulo fornece classes para coleta e organização de metadados
essenciais para observações de radioastronomia, incluindo informações
de tempo, localização, configuração do instrumento e parâmetros físicos.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

import getpass
import hashlib
import json
import platform
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np

try:
    import gnuradio

    GNURADIO_AVAILABLE = True
except ImportError:
    GNURADIO_AVAILABLE = False


class ObservationMetadata:
    """
    Classe para gerenciamento de metadados de observações astronmicas.

    Coleta e organiza informações essenciais sobre a observação,
    incluindo configuração do instrumento, condições da observação,
    e metadados técnicos.
    """

    def __init__(
        self,
        telescope_name: str,
        observer_name: str,
        latitude: float,
        longitude: float,
        elevation: Optional[float] = None,
        project_name: Optional[str] = None,
    ):
        """
        Inicializa metadados da observação.

        Args:
            telescope_name: Nome do telescópio ou estação
            observer_name: Nome do observador/operador
            latitude: Latitude em graus decimais
            longitude: Longitude em graus decimais
            elevation: Elevação em metros (opcional)
            project_name: Nome do projeto científico (opcional)
        """
        self.telescope_name = telescope_name
        self.observer_name = observer_name
        self.latitude = latitude
        self.longitude = longitude
        self.elevation = elevation
        self.project_name = project_name or "Unnamed Project"

        # Metadados automáticos
        self.creation_time = datetime.now(timezone.utc)
        self.system_info = self._collect_system_info()

        # Parâmetros do instrumento (preenchidos depois)
        self.instrument_config = {}

        # Status da observação
        self.observation_start = None
        self.observation_end = None

    def _collect_system_info(self) -> Dict[str, str]:
        """Coleta informações do sistema automaticamente."""
        try:
            system_info = {
                "hostname": socket.gethostname(),
                "platform": platform.platform(),
                "os": platform.platform(),
                "python_version": sys.version,
                "user": getpass.getuser(),
                "cpu_count": str(platform.machine()),
            }

            # GNU Radio version
            if GNURADIO_AVAILABLE:
                system_info["gnuradio_version"] = gnuradio.__version__
            else:
                system_info["gnuradio_version"] = "not available"

            return system_info
        except Exception:
            return {"error": "Could not collect system info"}

    def set_instrument_config(
        self,
        sample_rate: float,
        center_freq: float,
        fft_size: int,
        integration_time: float,
        gain: float = None,
        bandwidth: float = None,
        **kwargs,
    ) -> None:
        """
        Define configuração do instrumento/espectrômetro.

        Args:
            sample_rate: Taxa de amostragem em Hz
            center_freq: Frequência central em Hz
            fft_size: Tamanho da FFT
            integration_time: Tempo de integração em segundos
            gain: Ganho em dB (opcional)
            bandwidth: Largura de banda em Hz (opcional)
            **kwargs: Parâmetros adicionais
        """
        self.instrument_config = {
            "sample_rate_hz": sample_rate,
            "center_frequency_hz": center_freq,
            "fft_size": fft_size,
            "integration_time_s": integration_time,
            "spectral_resolution_hz": sample_rate / fft_size,
            "bandwidth_hz": bandwidth or sample_rate,
        }

        if gain is not None:
            self.instrument_config["gain_db"] = gain

        # Adicionar parâmetros extras
        self.instrument_config.update(kwargs)

    def set_observation_target(
        self,
        target_name: str,
        target_ra: Optional[float] = None,
        target_dec: Optional[float] = None,
        target_description: Optional[str] = None,
    ) -> None:
        """
        Define informações do alvo observado.

        Args:
            target_name: Nome do alvo (ex: "Galactic Center", "H I Survey")
            target_ra: Ascensão reta em graus (opcional)
            target_dec: Declinação em graus (opcional)
            target_description: Descrição do alvo (opcional)
        """
        self.target_info = {
            "name": target_name,
            "description": target_description or "",
        }

        if target_ra is not None:
            self.target_info["ra_deg"] = target_ra
        if target_dec is not None:
            self.target_info["dec_deg"] = target_dec

    def set_flowgraph_info(self, flowgraph_path: str) -> None:
        """
        Adiciona informações do flowgraph GNU Radio.

        Args:
            flowgraph_path: Caminho para o arquivo .grc do flowgraph
        """
        try:
            flowgraph_path = Path(flowgraph_path)
            if flowgraph_path.exists():
                with flowgraph_path.open("r") as f:
                    flow = f.read()

                self.instrument_config["grc_flowgraph"] = flow
                self.instrument_config["grc_checksum"] = hashlib.sha256(
                    flow.encode()
                ).hexdigest()
            else:
                self.instrument_config["grc_flowgraph"] = "file not found"
                self.instrument_config["grc_checksum"] = ""
        except Exception as e:
            self.instrument_config["grc_flowgraph"] = f"error reading: {e}"
            self.instrument_config["grc_checksum"] = ""

    def set_receiver_config(self, receiver_json_path: Optional[str] = None) -> None:
        """
        Adiciona configuração do receptor.

        Args:
            receiver_json_path: Caminho para o arquivo JSON de configuração (opcional)
        """
        try:
            if receiver_json_path is not None:
                config_path = Path(receiver_json_path)
                if config_path.exists():
                    with config_path.open("r") as f:
                        self.instrument_config["receiver_config"] = json.dumps(
                            json.load(f)
                        )
                else:
                    self.instrument_config["receiver_config"] = "{}"
            else:
                self.instrument_config["receiver_config"] = "{}"
        except Exception:
            self.instrument_config["receiver_config"] = "{}"

    def start_observation(self) -> None:
        """Marca início da observação."""
        self.observation_start = datetime.now(timezone.utc)

    def end_observation(self) -> None:
        """Marca fim da observação."""
        self.observation_end = datetime.now(timezone.utc)

    def get_observation_duration(self) -> Optional[float]:
        """Retorna duração da observação em segundos."""
        if self.observation_start and self.observation_end:
            return (self.observation_end - self.observation_start).total_seconds()
        return None

    def to_dict(self) -> Dict[str, Any]:
        """
        Converte metadados para dicionário para serialização.

        Returns:
            Dict com todos os metadados organizados
        """
        metadata = {
            # Informações básicas
            "telescope_name": self.telescope_name,
            "observer_name": self.observer_name,
            "project_name": self.project_name,
            "creation_time": self.creation_time.isoformat(),
            # Localização
            "location": {
                "latitude_deg": self.latitude,
                "longitude_deg": self.longitude,
                "elevation_m": self.elevation,
            },
            # Configuração do instrumento
            "instrument": self.instrument_config,
            # Informações do sistema
            "system": self.system_info,
        }

        # Adicionar informações da observação se disponíveis
        if self.observation_start:
            metadata["observation_start"] = self.observation_start.isoformat()
        if self.observation_end:
            metadata["observation_end"] = self.observation_end.isoformat()

        duration = self.get_observation_duration()
        if duration:
            metadata["observation_duration_s"] = duration

        # Informações do alvo se definidas
        if hasattr(self, "target_info"):
            metadata["target"] = self.target_info

        return metadata

    def to_hdf5_attrs(self) -> Dict[str, Any]:
        """
        Converte metadados para atributos HDF5 (tipos simples).

        Returns:
            Dict com metadados em formatos compatíveis com HDF5
        """
        attrs = {}
        metadata = self.to_dict()

        # Flatten nested dictionaries for HDF5 attributes
        for key, value in metadata.items():
            if isinstance(value, dict):
                for subkey, subvalue in value.items():
                    attr_name = f"{key}_{subkey}"
                    if isinstance(subvalue, (int, float, str, bool, np.number)):
                        attrs[attr_name] = subvalue
                    elif subvalue is not None:
                        attrs[attr_name] = str(subvalue)
            elif isinstance(value, (int, float, str, bool, np.number)):
                attrs[key] = value
            elif value is not None:
                attrs[key] = str(value)

        return attrs
