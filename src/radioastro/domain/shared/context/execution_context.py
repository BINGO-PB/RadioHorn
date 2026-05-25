"""Contexto de execução compartilhado."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExecutionContext:
    """Contexto de execução para uma sessão ou pipeline."""

    run_id: str
    started_at: str
    operator: str
