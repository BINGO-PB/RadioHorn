"""
Gerenciamento de caminhos do sistema.
Define onde os dados HDF5 são salvos fora do repositório.
"""

from __future__ import annotations
import pathlib


def get_data_dir() -> pathlib.Path:
    """Retorna o diretório de dados do usuário."""
    # Pro windows (no wsl) ->pathlib.Path("/mnt/c/Users/Netuno/MiniHorn/observacoes")
    # Pro Linux -> pathlib.Path.home() / "MiniHorn" / "observacoes"
    data_dir = pathlib.Path("/mnt/c/Users/Netuno/MiniHorn/observacoes")
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_observation_filepath(nome: str = None) -> str:
    """Gera um filepath para uma nova observação."""
    from datetime import datetime
    if nome is None:
        nome = f"obs_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    return str(get_data_dir() / f"{nome}.h5")