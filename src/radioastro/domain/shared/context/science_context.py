"""Contexto científico compartilhado."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ScienceContext:
    """Configurações e metadados científicos do domínio."""

    target_name: str
    experiment_id: str
    observing_mode: str
