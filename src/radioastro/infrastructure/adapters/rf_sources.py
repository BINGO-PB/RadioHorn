"""Detecção das fontes RF que o console pode abrir.

O ``rfstream`` fala com três famílias de fonte: o simulador in-process
(``fake://``), um USRP local (``uhd://<addr>``) e um ``rfstreamd`` — remoto ou
na própria máquina — que é quem conversa com o RTL-SDR (``tcp://<host>``).

A detecção nunca levanta exceção: hardware ausente ou ``uhd`` mal instalado
apenas reduzem a lista de opções.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import dataclass

DEFAULT_SCAN_TIMEOUT_S = 2.0
_CACHE_TTL_S = 15.0


@dataclass(frozen=True)
class RFSource:
    """Uma fonte selecionável na interface."""

    label: str
    target: str


FAKE_SOURCE = RFSource("Simulação (fake)", "fake://")
RTLSDR_SOURCE = RFSource("RTL-SDR (rfstreamd local)", "tcp://127.0.0.1")


def _usrp_via_python() -> list[tuple[str, str]]:
    try:
        import uhd  # type: ignore[import-not-found]
    except Exception:
        return []
    try:
        found = uhd.find_devices()
    except Exception:
        return []
    devices = []
    for device in found:
        get = device.get if hasattr(device, "get") else lambda key: None
        addr = get("addr") or get("serial") or "local"
        name = get("product") or get("serial") or "USRP"
        devices.append((str(name), str(addr)))
    return devices


def _usrp_via_cli(timeout: float) -> list[tuple[str, str]]:
    executable = shutil.which("uhd_find_devices")
    if executable is None:
        return []
    try:
        completed = subprocess.run(
            [executable],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    devices: list[tuple[str, str]] = []
    name = addr = None
    for line in completed.stdout.splitlines():
        entry = line.strip()
        if entry.startswith("Product:"):
            name = entry.split(":", 1)[1].strip()
        elif entry.startswith("serial:"):
            addr = entry.split(":", 1)[1].strip() or addr
        elif entry.startswith("addr:"):
            addr = entry.split(":", 1)[1].strip()
        elif entry.startswith("type:") and name is None:
            name = entry.split(":", 1)[1].strip()
        elif not entry and addr:
            devices.append((name or "USRP", addr))
            name = addr = None
    if addr and (not devices or devices[-1][1] != addr):
        devices.append((name or "USRP", addr))
    return devices


def detect_usrp(timeout: float = DEFAULT_SCAN_TIMEOUT_S) -> list[RFSource]:
    """Lista os USRPs visíveis para o ``uhd`` (lista vazia se não houver)."""
    devices = _usrp_via_python() or _usrp_via_cli(timeout)
    seen: set[str] = set()
    sources = []
    for name, addr in devices:
        if addr in seen:
            continue
        seen.add(addr)
        sources.append(RFSource(f"USRP {name}", f"uhd://{addr}"))
    return sources


def has_rtl_sdr() -> bool:
    """Indica se há um dongle RTL-SDR plugado no barramento USB."""
    try:
        from rfstream.usb import find_rtl_sdr
    except Exception:
        return False
    try:
        return find_rtl_sdr() is not None
    except Exception:
        return False


def detect_rf_sources(use_cache: bool = True) -> list[RFSource]:
    """Fontes disponíveis: simulação, USRPs detectados e RTL-SDR local."""
    global _cached_at, _cached_sources
    now = time.monotonic()
    if use_cache and _cached_sources and now - _cached_at < _CACHE_TTL_S:
        return list(_cached_sources)

    sources = [FAKE_SOURCE, *detect_usrp()]
    if has_rtl_sdr():
        sources.append(RTLSDR_SOURCE)

    _cached_at = now
    _cached_sources = tuple(sources)
    return list(sources)


_cached_at = 0.0
_cached_sources: tuple[RFSource, ...] = ()


def source_options(
    configured: str | None = None, use_cache: bool = True
) -> dict[str, str]:
    """Mapeia rótulo -> target, preservando um target configurado manualmente."""
    options = {source.label: source.target for source in detect_rf_sources(use_cache)}
    if configured and configured not in options.values():
        options[f"Configurado ({configured})"] = configured
    return options


def source_value(configured: str | None = None, use_cache: bool = True) -> str:
    """Rótulo correspondente ao target configurado (ou o primeiro disponível)."""
    options = source_options(configured, use_cache)
    for label, target in options.items():
        if target == configured:
            return label
    return next(iter(options))
