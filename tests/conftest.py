"""Fixtures e configuração global da suíte."""

from __future__ import annotations

from pathlib import Path

import pytest
from astropy.utils import iers

# A suíte roda offline: use a tabela IERS embarcada em vez de baixar a cada
# transformação de coordenadas (o CI não tem rede garantida).
iers.conf.auto_download = False
iers.conf.auto_max_age = None


@pytest.fixture
def settings_file(tmp_path: Path) -> Path:
    """A ``settings.toml`` isolada com os defaults do projeto."""
    from radioastro.interfaces.viewer.config import DEFAULT_SETTINGS, save_settings

    path = tmp_path / "settings.toml"
    save_settings(DEFAULT_SETTINGS, path)
    return path
