"""Recorder/reader SDHDF: gravação incremental e leitura consistente."""

from __future__ import annotations

import time

import numpy as np
import pytest

from radioastro.infrastructure.adapters.sdhdf_adapter import (
    SdhdfProvider,
    SdhdfRecorder,
)


@pytest.fixture
def recorded(tmp_path):
    path = tmp_path / "obs.hdf"
    channels = 64
    frequencies = np.linspace(1419e6, 1421e6, channels)
    with SdhdfRecorder(
        path,
        channels=channels,
        center_frequency_hz=1420e6,
        sample_rate_hz=2e6,
        metadata={
            "operador": "teste",
            "antena": "MOCK",
            "tempo_integracao_sec": 0.5,
        },
    ) as recorder:
        base = time.time()
        for block in range(3):
            recorder.append(
                np.abs(np.random.default_rng(block).normal(size=(2, channels))),
                timestamps=[base + (2 * block + i) * 0.5 for i in range(2)],
                frequencies_hz=frequencies,
            )
    return path, channels


def test_roundtrip(recorded):
    path, channels = recorded
    provider = SdhdfProvider()

    metadata = provider.metadados(path)
    assert metadata["operador"] == "teste"
    assert metadata["antena"] == "MOCK"
    assert metadata["status"] == "closed"
    assert metadata["integracoes"] == 6
    assert metadata["canais"] == channels

    data = provider.carregar_lazy(path)
    assert data.shape == (6, channels)
    assert data.dims == ("time", "frequency")
    assert data.frequency.values[0] == pytest.approx(1419.0)
    assert np.isfinite(data.values).all()
    assert provider.validar(path) == []


def test_recorder_grava_versao_do_pacote(recorded):
    """O SDHDF registra a versão instalada do Minihorn, não um literal."""
    import h5py

    from radioastro import __version__

    path, _ = recorded
    with h5py.File(path, "r") as handle:
        versoes = handle["metadata/software_versions"]["SOFTWARE_VERSION"][:]
    assert __version__.encode() in versoes


def test_recorder_refuses_overwrite(tmp_path):
    path = tmp_path / "obs.hdf"
    kwargs = {"channels": 8, "center_frequency_hz": 1420e6, "sample_rate_hz": 1e6}
    SdhdfRecorder(path, **kwargs).open()
    with pytest.raises(FileExistsError):
        SdhdfRecorder(path, **kwargs).open()


def test_recorder_rejects_wrong_channel_count(tmp_path):
    path = tmp_path / "obs.hdf"
    recorder = SdhdfRecorder(
        path, channels=8, center_frequency_hz=1420e6, sample_rate_hz=1e6
    )
    recorder.open()
    with pytest.raises(ValueError):
        recorder.append(np.zeros((1, 4)), timestamps=[0.0], frequencies_hz=np.arange(8))


@pytest.mark.parametrize("mode", ["SKY", "COLD", "HOT"])
def test_calibration_mode_is_written(tmp_path, mode):
    """O modo escolhido no painel vira CALIBRATION_MODE no SDHDF."""
    path = tmp_path / f"{mode.lower()}.hdf"
    channels = 32
    frequencies = np.linspace(1419e6, 1421e6, channels)
    with SdhdfRecorder(
        path,
        channels=channels,
        center_frequency_hz=1420e6,
        sample_rate_hz=2e6,
        metadata={"modo_observacao": mode},
    ) as recorder:
        recorder.append(
            np.ones((1, channels)),
            timestamps=[time.time()],
            frequencies_hz=frequencies,
        )

    assert SdhdfProvider().metadados(path)["modo_observacao"] == mode
