"""Leitura e escrita de ``settings.toml`` (fonte única de configuração)."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from radioastro.domain.shared.paths import get_project_root

DEFAULT_SETTINGS: dict[str, Any] = {
    "operator": {"name": "Raphael", "antenna": "Minihorn-01"},
    "instrument": {
        "frequency_mhz": 1420.0,
        "sample_rate_mhz": 2.0,
        "gain_db": 40,
    },
    "processing": {
        "fft_bins": 4096,
        "integration_time_sec": 1.0,
        "calibration_mode": "SKY",
        "window": "hann",
        "remove_dc": False,
    },
    "rfstream": {
        # ``fake://`` (bancada), ``uhd://<ip>`` (USRP direto) ou um host com
        # ``rfstreamd`` rodando.
        "target": "fake://",
        "publish_hz": 5.0,
        "history_rows": 300,
        "control_timeout": 2.0,
    },
    "output": {
        "filename_prefix": "obs",
        "directory": "~/MiniHorn/observacoes",
    },
}


def settings_path(path: str | Path | None = None) -> Path:
    """Return the settings file path (``MINIHORN_SETTINGS`` wins)."""
    if path is not None:
        return Path(path).expanduser()
    env = os.environ.get("MINIHORN_SETTINGS")
    return Path(env).expanduser() if env else get_project_root() / "settings.toml"


def load_settings(path: str | Path | None = None) -> dict[str, Any]:
    """Read ``settings.toml`` merged over :data:`DEFAULT_SETTINGS`."""
    target = settings_path(path)
    try:
        raw = tomllib.loads(target.read_text(encoding="utf-8"))
    except (FileNotFoundError, tomllib.TOMLDecodeError):
        raw = {}
    merged: dict[str, Any] = {}
    for section, values in DEFAULT_SETTINGS.items():
        current = dict(values)
        if isinstance(raw.get(section), dict):
            current.update(raw[section])
        merged[section] = current
    for section, values in raw.items():
        if section not in merged and isinstance(values, dict):
            merged[section] = values
    return merged


def save_settings(settings: Mapping[str, Any], path: str | Path | None = None) -> Path:
    """Write ``settings`` as TOML and return the path."""
    import tomli_w

    target = settings_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(tomli_w.dumps(dict(settings)), encoding="utf-8")
    return target
