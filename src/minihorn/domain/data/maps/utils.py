# domain/skymap/utils.py
# src/minihorn/domain/skymap/utils.py
"""
Módulo: src/minihorn/domain/data/maps/utils.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from pathlib import Path

import healpy as hp


class MapUtils:
    def file_exists(self, path):
        return Path(path).exists()

    def read_header(self, path):
        _, header = hp.read_map(path, h=True, verbose=False)
        return dict(header)
