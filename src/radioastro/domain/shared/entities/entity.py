"""Entidades de domínio compartilhadas."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Entity:
    """Entidade básica do domínio com identificador estável."""

    id: str
