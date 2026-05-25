"""Modelos de domínio para calibração."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CalibrationProfile:
    profile_id: str
    method: str
    reference_level: float


@dataclass
class BaselineModel:
    model_id: str
    coefficients: list[float]


@dataclass
class RFIMask:
    mask_id: str
    description: str
