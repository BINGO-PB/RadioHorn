"""Eventos e contratos de domínio."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BaseEvent:
    """Estrutura base para eventos do sistema."""

    event_type: str
    payload: dict[str, Any]
