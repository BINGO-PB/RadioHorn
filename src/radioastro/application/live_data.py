"""Barramento de dados ao vivo entre aquisição e abas da interface.

O controlador publica snapshots; as abas (controle, tempo real) assinam. Não
depende de Panel, então o mesmo hub serve a notebooks e testes.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np

Listener = Callable[["SpectrumSnapshot"], None]


@dataclass(frozen=True)
class SpectrumSnapshot:
    """One integrated spectrum ready for display."""

    frequencies_mhz: np.ndarray
    power_db: np.ndarray
    timestamp: float | None = None
    utc_start: str | None = None
    status: dict[str, Any] = field(default_factory=dict)


class LiveDataHub:
    """Thread-safe in-process fan-out for live spectra."""

    def __init__(self) -> None:
        self._listeners: list[Listener] = []
        self._lock = threading.RLock()
        self._last: SpectrumSnapshot | None = None

    def subscribe(self, listener: Listener) -> Callable[[], None]:
        """Register ``listener`` and return an unsubscribe callable."""
        with self._lock:
            self._listeners.append(listener)

        def unsubscribe() -> None:
            with self._lock:
                if listener in self._listeners:
                    self._listeners.remove(listener)

        return unsubscribe

    def publish(self, snapshot: SpectrumSnapshot) -> None:
        """Deliver ``snapshot`` to every current listener."""
        with self._lock:
            self._last = snapshot
            listeners = list(self._listeners)
        for listener in listeners:
            listener(snapshot)

    @property
    def last(self) -> SpectrumSnapshot | None:
        """Most recent snapshot, for a tab that mounts after the stream began."""
        with self._lock:
            return self._last
