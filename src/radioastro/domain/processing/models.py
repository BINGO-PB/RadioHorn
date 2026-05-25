"""Modelos de domínio para processamento de dados."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessingTask:
    task_id: str
    name: str
    parameters: dict[str, float]


@dataclass
class ProcessingPipeline:
    pipeline_id: str
    steps: list[str]
