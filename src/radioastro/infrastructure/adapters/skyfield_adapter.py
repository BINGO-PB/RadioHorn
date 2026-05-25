"""Adaptador para o provedor Skyfield."""

from __future__ import annotations


class SkyfieldProvider:
    def calculate_track(self, target: object, when: object) -> object:
        """Calcula trajetórias astrométricas."""
        ...
