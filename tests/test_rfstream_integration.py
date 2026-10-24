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
