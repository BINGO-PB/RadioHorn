"""Adaptador de integração com GNURadio."""

from __future__ import annotations


class GNURadioAdapter:
    def start_flow(self) -> None:
        """Inicializa o fluxo GNURadio para aquisição."""
        ...

    def stop_flow(self) -> None:
        """Interrompe o fluxo GNURadio."""
        ...
