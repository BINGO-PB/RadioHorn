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
    recorder = SdhdfRecorder(path, channels=8, center_frequency_hz=1420e6, sample_rate_hz=1e6)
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


def _gravar_dois_produtos(path) -> None:
    """Grava 8 canais com dois produtos (polarizações) por integração."""
    from radioastro.application.calibration import db_para_linear

    freqs = np.linspace(1419e6, 1421e6, 8)
    primeiro = db_para_linear(np.full(8, -70.0, dtype=np.float32))
    primeiro[3] += 10.0  # canal com sinal só no primeiro produto
    segundo = db_para_linear(np.full(8, -50.0, dtype=np.float32))
    linhas = np.stack([np.vstack([primeiro] * 2), np.vstack([segundo] * 2)], axis=1)
    with SdhdfRecorder(
        path,
        channels=8,
        center_frequency_hz=1420e6,
        sample_rate_hz=2e6,
        polarizacoes=2,
        metadata={"modo_observacao": "SKY", "fonte": "multi://"},
    ) as recorder:
        recorder.append(
            linhas,
            timestamps=[time.time(), time.time() + 1.0],
            frequencies_hz=freqs,
        )


def test_arquivo_com_dois_produtos_le_cada_conjunto(tmp_path):
    """O eixo 1 de ``astronomy_data/data`` é escolhido na leitura."""
    path = tmp_path / "multi.hdf"
    _gravar_dois_produtos(path)
    provider = SdhdfProvider()

    metadados = provider.metadados(path)
    assert metadados["produtos"] == 2
    assert metadados["canais"] == 8
    assert metadados["integracoes"] == 2

    primeiro = provider.carregar_lazy(path, produto=0)
    segundo = provider.carregar_lazy(path, produto=1)
    assert primeiro.shape == segundo.shape == (2, 8)
    assert float(np.nanmax(primeiro.values)) == pytest.approx(10.0, abs=0.2)
    assert float(np.nanmax(segundo.values)) == pytest.approx(-50.0, abs=0.2)
    assert primeiro.attrs["produto"] == 0 and primeiro.attrs["produtos"] == 2


def test_produto_inexistente_avisa_quantos_existem(tmp_path):
    """Pedir um conjunto que não existe informa quantos o arquivo tem."""
    path = tmp_path / "multi.hdf"
    _gravar_dois_produtos(path)

    with pytest.raises(ValueError, match="o arquivo tem 2"):
        SdhdfProvider().carregar_lazy(path, produto=5)


def test_recorder_recusa_payload_com_produtos_trocados(tmp_path):
    """Com 2 polarizações o bloco precisa trazer as duas, não uma só."""
    path = tmp_path / "errado.hdf"
    recorder = SdhdfRecorder(
        path,
        channels=8,
        center_frequency_hz=1420e6,
        sample_rate_hz=1e6,
        polarizacoes=2,
    )
    recorder.open()
    with pytest.raises(ValueError, match=r"polarizacoes|2"):
        recorder.append(
            np.ones((1, 8)),
            timestamps=[0.0],
            frequencies_hz=np.arange(8),
        )
    recorder.close(status="aborted")
