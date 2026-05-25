"""Portas para adaptadores de hardware e serviços."""

from __future__ import annotations

from abc import ABC, abstractmethod


class HardwareAdapterPort(ABC):
    @abstractmethod
    def initialize(self) -> None: ...

    @abstractmethod
    def shutdown(self) -> None: ...
