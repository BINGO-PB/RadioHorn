"""
Módulo: src/minihorn/domain/data/maps/generator.py

Descrição:
    Módulo do pacote Minihorn.

Copyright BINGO Collaboration
Last modified: 2026-05-22
"""

from __future__ import annotations

from radioskysims.domain.skymap.factory import SkyMapFactory


class SkyMapGenerator(SkyMapFactory):
    """
    Compatibilidade legada.

    Use `SkyMapFactory` (domínio) ou
    `PySMSkyMapGeneratorAdapter` (infraestrutura).
    """

    def __init__(self, *_args, **_kwargs):
        msg = (
            "SkyMapGenerator foi movido para infraestrutura. "
            "Use `SkyMapFactory` no domínio ou "
            "`PySMSkyMapGeneratorAdapter` na infraestrutura."
        )
        raise RuntimeError(msg)
