"""
Módulo: src/minihorn/infrastructure/ports/__init__.py

Ports (Interfaces) da Infrastructure Layer.

Camada de abstração que define contratos entre o domínio e as
implementações concretas (adapters), seguindo Ports & Adapters e SOLID.

Estrutura:
    - skymap.py: I/O e transformações de SkyMaps
    - geometry.py: Cálculos geométricos observacionais
    - beam.py: Carregamento e avaliação de feixes

Regras:
    - Nenhuma lógica, apenas abstrações
    - Nenhuma importação de bibliotecas concretas (healpy, pysm, skyfield, etc)
    - Tipos vêm do domínio (SkyMap, NSide, Beam, etc)
    - Assinaturas estáveis e bem documentadas
"""

from __future__ import annotations

# SkyMap I/O and Transformations
# Conditional import: requires healpy/astropy which may not be installed
try:
    from radioskysims.infrastructure.ports.skymap import (
        SkyMapIOPort,
        SkyMapTransformPort,
    )
except (ImportError, AttributeError):
    SkyMapIOPort = None  # type: ignore[assignment,misc]
    SkyMapTransformPort = None  # type: ignore[assignment,misc]

# Geometry
# Beam
from radioskysims.infrastructure.ports.beam import (
    BeamCreatorPort,
    BeamEvaluatorPort,
    BeamLoaderPort,
)
from radioskysims.infrastructure.ports.geometry import GeometryProviderPort
from radioskysims.infrastructure.ports.localsources import (
    LocalSourceTrackProviderPort,
    SolarFluxDownloaderPort,
    SolarFluxRepositoryPort,
)

__all__ = [
    # SkyMap
    "SkyMapIOPort",
    "SkyMapTransformPort",
    # Geometry
    "GeometryProviderPort",
    # Beam
    "BeamLoaderPort",
    "BeamEvaluatorPort",
    "BeamCreatorPort",
    # LocalSources
    "LocalSourceTrackProviderPort",
    "SolarFluxDownloaderPort",
    "SolarFluxRepositoryPort",
]
