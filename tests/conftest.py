"""
tests/conftest.py

Configurações globais para testes do Minihorn Spectrometer.
Copyright (c) 2026 BINGO Collaboration
"""

import sys
from pathlib import Path

import numpy as np
import pytest

# Adicionar src ao path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))


@pytest.fixture
def sample_freq_axis():
    """Fixture que fornece um eixo de frequências de teste."""
    return np.linspace(1.42e9 - 5e6, 1.42e9 + 5e6, 1024)


@pytest.fixture
def sample_spectrum():
    """Fixture que fornece um espectro de teste."""
    return np.random.exponential(1.0, 1024).astype(np.uint16)


@pytest.fixture
def dummy_source_config():
    """Fixture com configuração padrão para DummySource."""
    return {
        "sample_rate": 20e6,
        "center_freq": 1.42e9,
        "noise_power": -60,
        "enable_h1_line": True,
        "enable_rfi": False,
        "seed": 42,  # Para reprodutibilidade
    }


@pytest.fixture
def hdf5_writer_config():
    """Fixture com configuração padrão para HDF5Writer."""
    return {"telescope": "MiniHorn_Test", "lat": -7.0, "lon": -36.0}


def pytest_configure(config):
    """Configuração global do pytest."""
    # Adicionar marcadores customizados
    config.addinivalue_line(
        "markers", "slow: marca testes como lentos (executar com -m slow)"
    )
    config.addinivalue_line(
        "markers", "integration: testes de integração que requerem GNU Radio"
    )
    config.addinivalue_line("markers", "hardware: testes que requerem hardware USRP")
