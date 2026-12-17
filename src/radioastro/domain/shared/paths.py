"""Caminhos de dados do Minihorn, independentes de plataforma.

Nada aqui fixa ``/mnt/c/...`` nem depende do diretório corrente: a raiz do
projeto é descoberta subindo a partir deste arquivo até encontrar o
``pyproject.toml``, e todos os caminhos podem ser sobrescritos por variável de
ambiente.

Variáveis reconhecidas:

``MINIHORN_DATA_DIR``
    Raiz dos dados versionados/baixados (padrão: ``<repo>/data``).
``MINIHORN_OBSERVATIONS_DIR``
    Onde as observações são gravadas (padrão: ``<data>/observations``, ou seja
    ``data/observations`` na raiz do projeto).
``MINIHORN_SKYFIELD_DIR``
    Onde as efemérides do Skyfield ficam (padrão: ``<data>/skyfield``).
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

_PROJECT_MARKERS = ("pyproject.toml", ".git")


def get_project_root() -> Path:
    """Retorna a raiz do repositório (primeiro pai com marcador de projeto)."""
    env = os.environ.get("MINIHORN_ROOT")
    if env:
        return Path(env).expanduser().resolve()

    current = Path(__file__).resolve()
    for parent in (current, *current.parents):
        if any((parent / marker).exists() for marker in _PROJECT_MARKERS):
            return parent
    return Path.cwd()


def get_data_dir() -> Path:
    """Retorna o diretório de dados, criando-o se necessário."""
    env = os.environ.get("MINIHORN_DATA_DIR")
    data_dir = Path(env).expanduser() if env else get_project_root() / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_skyfield_dir() -> Path:
    """Retorna o diretório de efemérides do Skyfield (``data/skyfield``)."""
    env = os.environ.get("MINIHORN_SKYFIELD_DIR")
    path = Path(env).expanduser() if env else get_data_dir() / "skyfield"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_observations_dir() -> Path:
    """Retorna o diretório onde as observações são gravadas.

    O padrão é ``data/observations`` na raiz do projeto (o mesmo diretório que
    o console lista no Registro/aba Observações); ``MINIHORN_OBSERVATIONS_DIR``
    sobrescreve para quem grava fora do repositório.
    """
    env = os.environ.get("MINIHORN_OBSERVATIONS_DIR")
    path = Path(env).expanduser() if env else get_data_dir() / "observations"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_observation_filepath(nome: str | None = None) -> Path:
    """Monta o caminho de uma nova observação SDHDF (sufixo ``.hdf``)."""
    if nome is None:
        nome = f"obs_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    nome = nome.strip().strip("/")
    if not nome.endswith(".hdf"):
        nome = f"{nome}.hdf"
    return get_observations_dir() / nome
