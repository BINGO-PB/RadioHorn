"""Repositório de dados observacionais."""

from __future__ import annotations


class DataRepository:
    def save(self, data: object) -> None:
        """Persiste dados de observação."""
        ...

    def load(self, identifier: str) -> object:
        """Recupera dados de observação."""
        ...
