"""Modelos de domínio para visualização de dados."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PlotConfig:
    title: str
    x_label: str
    y_label: str


@dataclass
class DashboardView:
    view_id: str
    components: list[str]
