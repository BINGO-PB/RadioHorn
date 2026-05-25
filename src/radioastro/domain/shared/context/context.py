"""Contextos compartilhados do domínio."""

from __future__ import annotations

from dataclasses import dataclass

from radioastro.domain.shared.context.execution_context import ExecutionContext
from radioastro.domain.shared.context.science_context import ScienceContext


@dataclass(frozen=True)
class Context:
    """Contexto completo usado por componentes de domínio."""

    science: ScienceContext
    execution: ExecutionContext
