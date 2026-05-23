# infrastructure/files/beam_loader.py
"""
Módulo: src/minihorn/infrastructure/files/beam_loader.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

import logging
from pathlib import Path
from typing import Union

import xarray as xr
import pandas as pd
import numpy as np

from radioskysims.domain.beam.models import Beam

logger = logging.getLogger(__name__)


class BeamLoader:
    """
    Classe base para carregadores de feixes (Beam).
    """

    def __init__(self, path: Union[str, Path]):
        self.path = Path(path)

    def load(self) -> Beam:
        """
        Carrega o feixe a partir do arquivo ou fonte definida.
        Subclasses devem sobrescrever este método.
        """
        raise NotImplementedError("O método 'load' deve ser implementado pelas subclasses.")

    def _validate_path(self) -> None:
        """Valida se o caminho é um arquivo existente."""
        if not self.path.exists() or not self.path.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {self.path}")
