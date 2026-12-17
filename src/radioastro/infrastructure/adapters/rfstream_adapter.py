"""Integração do plano de controle do ``rfstream`` com o console Minihorn.

``rfstream.ObservationService`` é dono de uma única ``RFClient`` numa thread de
trabalho: comandos devolvem ``Future`` e os espectros integrados chegam por uma
fila limitada. Este adaptador traduz esse contrato para algo que a interface
Panel consome por *polling* (nunca bloqueando o loop de eventos por mais que um
comando curto) e, opcionalmente, grava cada snapshot num arquivo SDHDF.

Nada aqui importa Panel: o controlador pode ser usado em notebook ou teste.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
from rfstream import ClientState, ObservationService, ObservationSettings, RFStatus

from radioastro.application.live_data import LiveDataHub, SpectrumSnapshot

if TYPE_CHECKING:  # h5py só é necessário quando há gravação de verdade
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder

logger = logging.getLogger(__name__)

# Mensagens com que o rfstream encerra uma aquisição quando o rádio perde
# amostras. No USRP um overflow (O) faz o ``read`` estourar o timeout, e o
# serviço derruba a sessão exigindo novo ``configure()``. Para a astronomia isso
# não é motivo de perder a observação inteira: a integração incompleta é
# descartada e a medida continua no mesmo arquivo.
_MARCAS_OVERFLOW = (
    "overflow",
    "overrun",
    "out of sequence",
    "delivered no samples",
    "timed out",
    "timeout",
)
_INTERVALO_RECUPERACAO_S = 2.0
"""Tempo mínimo entre duas retomadas (evita laço se o rádio não voltar)."""


class RFStreamError(RuntimeError):
    """Raised when an rfstream command fails."""


@dataclass(frozen=True)
class RFStreamConfig:
    """Where the samples come from and how often the UI is refreshed."""

    target: str = "fake://"
    publish_hz: float = 5.0
    history_rows: int = 300
    timeout: float = 2.0


class RFStreamController:
    """Own the rfstream observation service and publish spectra to a hub."""

    def __init__(
        self,
        config: RFStreamConfig | None = None,
        hub: LiveDataHub | None = None,
    ) -> None:
        self.config = config or RFStreamConfig()
        self.hub = hub or LiveDataHub()
        self._lock = threading.RLock()
        self._service: ObservationService | None = None
        self._status: RFStatus | None = None
        self._settings: ObservationSettings | None = None
        self._last_error: str | None = None
        self._running = False
        self._recorder: SdhdfRecorder | None = None
        self._last_recorded_timestamp: float | None = None
        # Overflows contados nesta sessão e quantas vezes a aquisição foi
        # retomada depois de um deles (aparecem no cartão de status).
        self._overflows = 0
        self._recuperacoes = 0
        self._ultima_recuperacao = 0.0

    # -- lifecycle ---------------------------------------------------------

    def _ensure_service(self) -> ObservationService:
        with self._lock:
            if self._service is None:
                self._service = ObservationService(
                    target=self.config.target,
                    history_rows=self.config.history_rows,
                    publish_hz=self.config.publish_hz,
                )
            return self._service

    def connect(self) -> RFStatus:
        """Open the control plane and return the backend status."""
        service = self._ensure_service()
        self._status = self._wait(service.connect(), "conectar")
        return self._status

    def configure(
        self,
        *,
        center_frequency_hz: float,
        sample_rate_hz: float,
        gain: float | str,
        fft_size: int,
        integration_s: float,
        window: str = "hann",
        remove_dc: bool = False,
    ) -> RFStatus:
        """Apply device and DSP settings (must be called while stopped)."""
        settings = ObservationSettings(
            center_frequency=center_frequency_hz,
            sample_rate=sample_rate_hz,
            gain=gain,
            fft_size=fft_size,
            integration=integration_s,
            window=window,
            remove_dc=remove_dc,
        )
        service = self._ensure_service()
        self._status = self._wait(service.configure(settings), "configurar")
        self._settings = settings
        return self._status

    def start(self, recorder: SdhdfRecorder | None = None) -> RFStatus:
        """Start streaming, optionally recording every snapshot to SDHDF."""
        service = self._ensure_service()
        self._drain_spectra()
        self._recorder = recorder
        self._last_recorded_timestamp = None
        self._status = self._wait(service.start(), "iniciar")
        self._running = True
        self._overflows = 0
        self._recuperacoes = 0
        self._ultima_recuperacao = 0.0
        return self._status

    def stop(self) -> RFStatus:
        """Stop streaming, flush the last snapshot and close the recorder."""
        service = self._ensure_service()
        snapshot = self._drain_spectra()
        if snapshot is not None:
            self._record(snapshot)
        try:
            self._status = self._wait(service.stop(), "parar")
        finally:
            self._running = False
            if self._recorder is not None:
                self._recorder.close(status="closed")
                self._recorder = None
        return self._status

    def close(self) -> None:
        """Release the worker thread and resources (idempotent)."""
        with self._lock:
            service, self._service = self._service, None
        if service is not None:
            service.close()
        self._running = False

    def __enter__(self) -> RFStreamController:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # -- data plane --------------------------------------------------------

    def poll(self) -> SpectrumSnapshot | None:
        """Non-blocking tick: drain events, record and publish the newest row."""
        self._drain_events()
        self._recuperar_apos_overflow()
        dataset = self._drain_spectra()
        if dataset is None:
            return None
        self._record(dataset)
        return self._publish(dataset)

    def _recuperar_apos_overflow(self) -> bool:
        """Reconfigura e reinicia a aquisição após um overflow/timeout.

        Um overflow do USRP chega como erro de aquisição e o ``rfstream``
        desmonta a sessão (novo ``configure()`` obrigatório). Em vez de encerrar
        a observação, reaplicamos as mesmas ``ObservationSettings`` e voltamos a
        transmitir: o SDHDF segue aberto e as integrações continuam nele.

        Returns:
            ``True`` quando a aquisição foi retomada.
        """
        erro = (self._last_error or "").lower()
        if not erro or not self._running or self._settings is None:
            return False
        if not any(marca in erro for marca in _MARCAS_OVERFLOW):
            return False
        agora = time.monotonic()
        if agora - self._ultima_recuperacao < _INTERVALO_RECUPERACAO_S:
            return False
        self._ultima_recuperacao = agora
        service = self._ensure_service()
        try:
            self._wait(service.configure(self._settings), "reconfigurar após overflow")
            self._wait(service.start(), "retomar após overflow")
        except RFStreamError as exc:
            logger.warning("não foi possível retomar após overflow: %s", exc)
            return False
        self._overflows += 1
        self._recuperacoes += 1
        self._last_error = None
        logger.warning(
            "aquisição retomada após overflow do backend (%d retomada(s))",
            self._recuperacoes,
        )
        return True

    def _drain_events(self) -> None:
        service = self._service
        if service is None:
            return
        while True:
            try:
                event = service.events.get_nowait()
            except queue.Empty:
                break
            if event.status is not None:
                self._status = event.status
            if event.kind == "error":
                self._last_error = event.message

    def _drain_spectra(self):
        service = self._service
        if service is None:
            return None
        latest = None
        while True:
            try:
                latest = service.spectra.get_nowait()
            except queue.Empty:
                break
        return latest

    def _record(self, dataset) -> None:
        recorder = self._recorder
        if recorder is None:
            return
        timestamps = np.asarray(dataset["timestamp"].values, dtype=float)
        if self._last_recorded_timestamp is not None:
            fresh = np.flatnonzero(timestamps > self._last_recorded_timestamp)
        else:
            fresh = np.arange(timestamps.size)
        if fresh.size == 0:
            return
        power = np.asarray(dataset["power"].values, dtype=float)[fresh]
        frequencies_hz = np.asarray(dataset.frequency.values, dtype=float)
        recorder.append(
            power,
            timestamps=timestamps[fresh],
            frequencies_hz=frequencies_hz,
        )
        self._last_recorded_timestamp = float(timestamps[fresh][-1])

    def _publish(self, dataset) -> SpectrumSnapshot:
        frequencies_mhz = np.asarray(dataset.frequency.values, dtype=float) / 1e6
        power = np.asarray(dataset["power"].values, dtype=float)
        latest = power[-1] if power.ndim == 2 else power
        power_db = 10.0 * np.log10(np.maximum(latest, 1e-12))
        timestamp = None
        if "timestamp" in dataset.coords and dataset["timestamp"].size:
            timestamp = float(dataset["timestamp"].values[-1])
        utc_start = None
        if self._recorder is not None and self._recorder.utc_start is not None:
            utc_start = self._recorder.utc_start.isoformat()
        snapshot = SpectrumSnapshot(
            frequencies_mhz=frequencies_mhz,
            power_db=power_db,
            timestamp=timestamp,
            utc_start=utc_start,
            status=self.status(),
        )
        self.hub.publish(snapshot)
        return snapshot

    # -- introspection -----------------------------------------------------

    def _wait(self, future, action: str):
        try:
            return future.result(timeout=self.config.timeout + 5.0)
        except Exception as exc:
            raise RFStreamError(f"falha ao {action}: {exc}") from exc

    def status(self) -> dict[str, Any]:
        """Status summary for the GUI (empty until the first command)."""
        status = self._status
        if status is None:
            return {
                "state": ClientState.DISCONNECTED.value,
                "source": self.config.target,
                "streaming": False,
                "overflows": self._overflows,
                "recovered": self._recuperacoes,
                "error": self._last_error,
            }
        return {
            "state": self._estado_da_observacao(status),
            "source": status.source,
            "streaming": self._running,
            "sample_rate_mhz": status.sample_rate / 1e6,
            "center_frequency_mhz": status.center_frequency / 1e6,
            "gain": status.gain,
            "samples_received": status.samples_received,
            "lost_packets": status.lost_packets,
            "overflows": self._overflows,
            "recovered": self._recuperacoes,
            "error": self._last_error,
        }

    def _estado_da_observacao(self, status: RFStatus) -> str:
        """Estado do console (não o do daemon, que transmite desde o connect).

        Um ``rfstreamd`` reporta ``streaming`` já no connect; mostrar isso na
        interface faria o cartão ficar verde antes de qualquer aquisição e
        continuar verde depois do *Parar*.
        """
        estado = getattr(status.state, "value", status.state)
        if not self._running and estado == ClientState.STREAMING.value:
            return (
                ClientState.CONFIGURED.value
                if self._settings is not None
                else ClientState.CONNECTED.value
            )
        return str(estado)

    @property
    def running(self) -> bool:
        """True between ``start()`` and ``stop()``."""
        return self._running

    @property
    def settings(self) -> ObservationSettings | None:
        """Settings last accepted by the device."""
        return self._settings
