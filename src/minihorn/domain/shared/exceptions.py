"""
Exceções comuns do domínio do projeto RadioSkySim.
"""

from __future__ import annotations


class DomainError(Exception):
    """Exceção base para erros de domínio."""


class BeamRepositoryError(DomainError):
    """Exceção levantada quando há erro ao manipular repositório de Beam."""


class CommonSkyMapError(DomainError):
    """Exceção comum levantada quando há erro ao manipular SkyMap."""


class SatelliteError(DomainError):
    """Exceção levantada quando há erro ao manipular satélites."""


class TrackError(DomainError):
    """Exceção levantada quando há erro ao manipular tracks."""


class SkyMapError(DomainError):
    """Exceção levantada quando há erro ao manipular SkyMap."""
