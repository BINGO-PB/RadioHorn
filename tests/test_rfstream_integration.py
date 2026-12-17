"""Integração rfstream -> SDHDF com o backend fake (sem hardware)."""

from __future__ import annotations

import time

import pytest

from radioastro.infrastructure.adapters.rfstream_adapter import (
    RFStreamConfig,
    RFStreamController,
)
from radioastro.infrastructure.adapters.sdhdf_adapter import (
    SdhdfProvider,
    SdhdfRecorder,
)


@pytest.mark.integration
def test_fake_stream_records_sdhdf(tmp_path):
    channels = 64
    recorder = SdhdfRecorder(
        tmp_path / "live.hdf",
        channels=channels,
        center_frequency_hz=1420.4e6,
        sample_rate_hz=8192,
        metadata={"operador": "teste"},
    )
    try:
        with RFStreamController(RFStreamConfig(target="fake://")) as controller:
            controller.configure(
                center_frequency_hz=1420.4e6,
                sample_rate_hz=8192,
                gain=40,
                fft_size=channels,
                integration_s=0.125,
            )
            recorder.open()
            controller.start(recorder)

            snapshot = None
            deadline = time.time() + 5
            while snapshot is None and time.time() < deadline:
                snapshot = controller.poll()
                time.sleep(0.1)

            assert snapshot is not None
            assert snapshot.power_db.shape == (channels,)
            assert snapshot.frequencies_mhz.size == channels

            for _ in range(5):
                controller.poll()
                time.sleep(0.1)
            controller.stop()
    finally:
        recorder.close()

    assert recorder.rows_written > 0
    data = SdhdfProvider().carregar_lazy(recorder.path)
    assert data.shape[1] == channels
    assert data.shape[0] == recorder.rows_written
    assert SdhdfProvider().validar(recorder.path) == []


class _ServicoStub:
    """Registra os comandos que o controlador reenvia após um overflow."""

    def __init__(self) -> None:
        self.chamadas: list[str] = []

    def _ok(self):
        from concurrent.futures import Future

        future: Future = Future()
        future.set_result(None)
        return future

    def configure(self, settings):
        self.chamadas.append("configure")
        return self._ok()

    def start(self):
        self.chamadas.append("start")
        return self._ok()


def _controlador_com_stub(erro: str) -> tuple[RFStreamController, _ServicoStub]:
    from rfstream import ObservationSettings

    controller = RFStreamController(RFStreamConfig(target="uhd://teste"))
    servico = _ServicoStub()
    controller._service = servico  # type: ignore[assignment]
    controller._running = True
    controller._settings = ObservationSettings(
        center_frequency=1420.4e6,
        sample_rate=2e6,
        gain=40,
        fft_size=4096,
        integration=1.0,
    )
    controller._last_error = erro
    return controller, servico


def test_overflow_retoma_a_aquisicao():
    """Overflow do USRP reconfigura e reinicia em vez de encerrar a medida."""
    controller, servico = _controlador_com_stub(
        "acquisition: the USRP delivered no samples in 2s (overflow reported)"
    )

    assert controller._recuperar_apos_overflow() is True

    assert servico.chamadas == ["configure", "start"]
    status = controller.status()
    assert status["error"] is None
    assert status["overflows"] == 1
    assert status["recovered"] == 1


def test_erro_de_aquisicao_nao_recuperavel_para():
    """Erro de fluxo inválido não é overflow: a medida precisa parar."""
    controller, servico = _controlador_com_stub(
        "acquisition: sample index moved backwards during observation"
    )

    assert controller._recuperar_apos_overflow() is False
    assert servico.chamadas == []
    assert controller.status()["error"] is not None


def test_recuperacao_nao_entra_em_laco():
    """Duas tentativas no mesmo instante não disparam dois reinícios."""
    controller, servico = _controlador_com_stub(
        "acquisition: the USRP delivered no samples in 2s (overflow reported)"
    )

    assert controller._recuperar_apos_overflow() is True
    # o erro foi limpo pela recuperação: nada a fazer até o próximo evento
    assert controller._recuperar_apos_overflow() is False
    assert servico.chamadas == ["configure", "start"]
