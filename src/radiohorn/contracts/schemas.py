# /home/lbarosi/CODE/Minihorn/src/radiohorn/contracts/schemas.py
"""Path: src/radiohorn/contracts/schemas.py.

Descrição: Schemas tipados e validações mínimas para contratos v1 (contract-first).
Copyright: BINGO Collaboration
Last modified: 2026-04-29
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any

CONTRACT_VERSION_V1 = "1.0.0"


class AcquisitionMode(str, Enum):
    """Modos de aquisição suportados no contrato v1."""

    SKY = "SKY"
    CALIBRATION = "CALIBRATION"


def ensure_contract_version(contract_version: str) -> None:
    """Valida versão mínima esperada do contrato.

    Args:
        contract_version: Versão informada no payload.

    Raises:
        ValueError: Caso a versão esteja vazia.
    """
    if not contract_version:
        raise ValueError("contract_version não pode ser vazio")


def _validate_iso_utc(timestamp_utc: str, field_name: str) -> None:
    """Valida timestamp ISO-8601 UTC (sufixo Z aceito)."""
    if not timestamp_utc:
        raise ValueError(f"{field_name} não pode ser vazio")

    normalized = timestamp_utc.replace("Z", "+00:00")
    try:
        datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"{field_name} deve estar em ISO-8601 UTC") from exc


def _is_power_of_two(value: int) -> bool:
    """Retorna True quando `value` é potência de 2 positiva."""
    return value > 0 and (value & (value - 1)) == 0


@dataclass(frozen=True)
class Ack:
    """Resposta padrão de sucesso."""

    ok: bool
    message: str
    timestamp_utc: str
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        ensure_contract_version(self.contract_version)
        _validate_iso_utc(self.timestamp_utc, "timestamp_utc")


@dataclass(frozen=True)
class DomainError:
    """Erro de domínio padronizado entre camadas."""

    error_code: str
    message: str
    details: dict[str, Any]
    timestamp_utc: str
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.error_code:
            raise ValueError("error_code não pode ser vazio")
        ensure_contract_version(self.contract_version)
        _validate_iso_utc(self.timestamp_utc, "timestamp_utc")


@dataclass(frozen=True)
class HealthReport:
    """Estado de saúde do espectrômetro e driver."""

    ok: bool
    device_connected: bool
    driver: str
    sample_rates_hz: list[float]
    gains_db: list[float]
    timestamp_utc: str
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.driver:
            raise ValueError("driver não pode ser vazio")
        ensure_contract_version(self.contract_version)
        _validate_iso_utc(self.timestamp_utc, "timestamp_utc")


@dataclass(frozen=True)
class SpectrometerConfig:
    """Configuração principal do espectrômetro no contrato v1."""

    center_freq_hz: float
    sample_rate_hz: float
    gain_db: float
    fft_size: int
    integration_count: int
    output_path: str
    device_args: str | None = None
    antenna: str | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        ensure_contract_version(self.contract_version)
        if self.center_freq_hz <= 0:
            raise ValueError("center_freq_hz deve ser > 0")
        if self.sample_rate_hz <= 0:
            raise ValueError("sample_rate_hz deve ser > 0")
        if not _is_power_of_two(self.fft_size):
            raise ValueError("fft_size deve ser potência de 2")
        if self.integration_count < 1:
            raise ValueError("integration_count deve ser >= 1")
        if not self.output_path:
            raise ValueError("output_path não pode ser vazio")


@dataclass(frozen=True)
class SpectrumFrame:
    """Frame espectral persistível e serializável."""

    run_id: str
    timestamp_utc: str
    mode: AcquisitionMode
    freq_axis_hz: list[float]
    power: list[float]
    pointing_alt_deg: float | None = None
    pointing_az_deg: float | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.run_id:
            raise ValueError("run_id não pode ser vazio")
        ensure_contract_version(self.contract_version)
        _validate_iso_utc(self.timestamp_utc, "timestamp_utc")
        if len(self.freq_axis_hz) != len(self.power):
            raise ValueError("freq_axis_hz e power devem ter o mesmo tamanho")


@dataclass(frozen=True)
class SpectrumFrameEvent:
    """Envelope canônico de stream para aquisição realtime."""

    event_type: str
    run_id: str
    sequence: int
    timestamp_utc: str
    mode: AcquisitionMode
    freq_axis_hz: list[float]
    power: list[float]
    sample_rate_hz: float
    metadata_checksum: str
    pointing_alt_deg: float | None = None
    pointing_az_deg: float | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if self.event_type != "SpectrumFrameEvent":
            raise ValueError("event_type deve ser 'SpectrumFrameEvent'")
        if not self.run_id:
            raise ValueError("run_id não pode ser vazio")
        if self.sequence < 0:
            raise ValueError("sequence deve ser >= 0")
        if self.sample_rate_hz <= 0:
            raise ValueError("sample_rate_hz deve ser > 0")
        if not self.metadata_checksum:
            raise ValueError("metadata_checksum não pode ser vazio")
        ensure_contract_version(self.contract_version)
        _validate_iso_utc(self.timestamp_utc, "timestamp_utc")
        if len(self.freq_axis_hz) != len(self.power):
            raise ValueError("freq_axis_hz e power devem ter o mesmo tamanho")


@dataclass(frozen=True)
class WaterfallChunk:
    """Lote de frames para escrita eficiente no repositório."""

    run_id: str
    start_sequence: int
    end_sequence: int
    frames: list[SpectrumFrame]
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.run_id:
            raise ValueError("run_id não pode ser vazio")
        if self.start_sequence < 0 or self.end_sequence < 0:
            raise ValueError("sequências devem ser >= 0")
        if self.end_sequence < self.start_sequence:
            raise ValueError("end_sequence deve ser >= start_sequence")
        if not self.frames:
            raise ValueError("frames não pode ser vazio")
        ensure_contract_version(self.contract_version)


@dataclass(frozen=True)
class CalibrationSet:
    """Conjunto de referência para calibração hot/cold."""

    session_id: str
    created_at_utc: str
    hot_ref: list[float] | None = None
    cold_ref: list[float] | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.session_id:
            raise ValueError("session_id não pode ser vazio")
        ensure_contract_version(self.contract_version)
        _validate_iso_utc(self.created_at_utc, "created_at_utc")


@dataclass(frozen=True)
class RfiMask:
    """Máscara de RFI no contrato v1 (método MAD)."""

    threshold_sigma: float
    flagged_channels: list[int]
    timestamp_utc: str
    method: str = "MAD"
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if self.method != "MAD":
            raise ValueError("method deve ser 'MAD' no contrato v1")
        if self.threshold_sigma <= 0:
            raise ValueError("threshold_sigma deve ser > 0")
        if any(ch < 0 for ch in self.flagged_channels):
            raise ValueError("flagged_channels deve conter apenas índices >= 0")
        ensure_contract_version(self.contract_version)
        _validate_iso_utc(self.timestamp_utc, "timestamp_utc")


@dataclass(frozen=True)
class PointingSample:
    """Amostra de apontamento local e coordenadas derivadas."""

    timestamp_utc: str
    alt_deg: float
    az_deg: float
    source: str
    gal_l_deg: float | None = None
    gal_b_deg: float | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if self.source not in {"sensor", "manual"}:
            raise ValueError("source deve ser 'sensor' ou 'manual'")
        ensure_contract_version(self.contract_version)
        _validate_iso_utc(self.timestamp_utc, "timestamp_utc")


@dataclass(frozen=True)
class WaterfallQuery:
    """Parâmetros de consulta para visualização de waterfall."""

    run_id: str
    subtract_baseline: bool
    subtract_calibration: bool
    start_utc: str | None = None
    end_utc: str | None = None
    resample_time: str | None = None
    resample_freq_hz: float | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.run_id:
            raise ValueError("run_id não pode ser vazio")
        if self.start_utc:
            _validate_iso_utc(self.start_utc, "start_utc")
        if self.end_utc:
            _validate_iso_utc(self.end_utc, "end_utc")
        if self.resample_freq_hz is not None and self.resample_freq_hz <= 0:
            raise ValueError("resample_freq_hz deve ser > 0")
        ensure_contract_version(self.contract_version)


@dataclass(frozen=True)
class WaterfallViewModel:
    """Read-model de waterfall para frontend."""

    time_axis_utc: list[str]
    freq_axis_hz: list[float]
    power_2d: list[list[float]]
    meta: dict[str, Any]
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        ensure_contract_version(self.contract_version)


@dataclass(frozen=True)
class SpectrumSliceQuery:
    """Consulta para slice espectral em timestamp específico."""

    run_id: str
    timestamp_utc: str
    subtract_baseline: bool
    smoothing_sigma: float | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.run_id:
            raise ValueError("run_id não pode ser vazio")
        _validate_iso_utc(self.timestamp_utc, "timestamp_utc")
        if self.smoothing_sigma is not None and self.smoothing_sigma < 0:
            raise ValueError("smoothing_sigma deve ser >= 0")
        ensure_contract_version(self.contract_version)


@dataclass(frozen=True)
class SpectrumViewModel:
    """Read-model de espectro para UI."""

    freq_axis_hz: list[float]
    power: list[float]
    rfi_flagged_idx: list[int]
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if len(self.freq_axis_hz) != len(self.power):
            raise ValueError("freq_axis_hz e power devem ter o mesmo tamanho")
        ensure_contract_version(self.contract_version)


@dataclass(frozen=True)
class LightcurveQuery:
    """Consulta de curva temporal por frequência."""

    run_id: str
    freq_hz: float
    start_utc: str | None = None
    end_utc: str | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.run_id:
            raise ValueError("run_id não pode ser vazio")
        if self.freq_hz <= 0:
            raise ValueError("freq_hz deve ser > 0")
        if self.start_utc:
            _validate_iso_utc(self.start_utc, "start_utc")
        if self.end_utc:
            _validate_iso_utc(self.end_utc, "end_utc")
        ensure_contract_version(self.contract_version)


@dataclass(frozen=True)
class LightcurveViewModel:
    """Read-model de lightcurve para UI."""

    time_axis_utc: list[str]
    power: list[float]
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        ensure_contract_version(self.contract_version)


@dataclass(frozen=True)
class GalacticTrackQuery:
    """Consulta de trilha galáctica por janela temporal."""

    run_id: str
    start_utc: str | None = None
    end_utc: str | None = None
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not self.run_id:
            raise ValueError("run_id não pode ser vazio")
        if self.start_utc:
            _validate_iso_utc(self.start_utc, "start_utc")
        if self.end_utc:
            _validate_iso_utc(self.end_utc, "end_utc")
        ensure_contract_version(self.contract_version)


@dataclass(frozen=True)
class GalacticTrackViewModel:
    """Read-model da trajetória galáctica para frontend."""

    l_deg: list[float]
    b_deg: list[float]
    time_axis_utc: list[str]
    current_idx: int
    contract_version: str = CONTRACT_VERSION_V1

    def __post_init__(self) -> None:
        if not (len(self.l_deg) == len(self.b_deg) == len(self.time_axis_utc)):
            raise ValueError("l_deg, b_deg e time_axis_utc devem ter mesmo tamanho")
        if self.current_idx < 0:
            raise ValueError("current_idx deve ser >= 0")
        ensure_contract_version(self.contract_version)
