"""Leitura e escrita de ``settings.toml`` (fonte única de configuração)."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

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
        # Janela de histórico usada pela baseline automática: no máximo 15 min,
        # dentro dos quais o painel escolhe o minuto mais baixo.
        "baseline_window_sec": 900.0,
        # Clipping: canais a mais de ``clip_db`` dB da mediana do bandpass do
        # primeiro minuto saem do waterfall, do espectro e da baseline.
        "clip_enabled": False,
        "clip_db": 6.0,
        # O pico de DC/LO de um front end real aparece como um bin central que
        # domina a escala do waterfall; remover a média por quadro é o default.
        "remove_dc": True,
    },
    "rfstream": {
        # ``fake://`` (bancada), ``uhd://<ip>`` (USRP direto) ou um host com
        # ``rfstreamd`` rodando.
        "target": "fake://",
        "publish_hz": 5.0,
        "history_rows": 300,
        "control_timeout": 2.0,
    },
    # Descoberta de hardware: repassada ao rfstream.discovery, que varre a rede
    # local atrás de um plano de controle rfstreamd e pergunta ao UHD pelos
    # USRPs. As credenciais só são usadas para inspecionar hosts por SSH.
    "discovery": {
        "subnets": [],  # vazio = sub-rede das interfaces locais
        "control_port": 50001,
        "timeout": 1.0,
        "workers": 64,
        "ssh": True,
        "ssh_port": 22,
        "ssh_timeout": 10.0,
        "max_ssh_hosts": 8,
        "username": "",
        "password": "",  # prefira MINIHORN_SSH_PASSWORD no ambiente
        "key_path": "~/.ssh/id_ed25519",
        "uhd": True,
        "uhd_timeout": 10.0,
        "uhd_addrs": [],  # USRP com IP fixo fora da sub-rede do broadcast
        "local": True,
        "cache_seconds": 15.0,
    },
    "output": {
        "filename_prefix": "obs",
        # Relativo à raiz do projeto quando não for absoluto. É o mesmo lugar
        # em que a aba Observações procura os arquivos.
        "directory": "data/observations",
    },
    # Sítio do radiotelescópio e janela do evento. A aba **Planejamento** e a
    # carta celeste (**Mapa de Apontamento**) abrem com estes valores, então
    # basta configurar uma vez por evento. ``start``/``end`` vazios significam
    # "agora" e "agora + 4 h"; datas em ISO local (ex.: "2026-10-29T15:00").
    "site": {
        "name": "Minihorn",
        "latitude": -7.23,
        "longitude": -35.88,
        "elevation_m": 550.0,
        "timezone": "America/Recife",
        "start": "",
        "end": "",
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


def site_settings(settings: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Sítio e janela do evento (``[site]``), tolerante a seção ausente.

    Devolve sempre as chaves de :data:`DEFAULT_SETTINGS` ``["site"]``, com os
    tipos convertidos (latitude/longitude/altura numéricos, fuso como texto).
    """
    dados = load_settings() if settings is None else settings
    base = dict(DEFAULT_SETTINGS["site"])
    secao = dados.get("site") if isinstance(dados, Mapping) else None
    if isinstance(secao, Mapping):
        base.update({chave: valor for chave, valor in secao.items() if valor is not None})
    for chave in ("latitude", "longitude", "elevation_m"):
        try:
            base[chave] = float(base[chave])
        except (TypeError, ValueError):
            base[chave] = float(DEFAULT_SETTINGS["site"][chave])
    base["timezone"] = str(base.get("timezone") or DEFAULT_SETTINGS["site"]["timezone"])
    base["name"] = str(base.get("name") or DEFAULT_SETTINGS["site"]["name"])
    return base


def site_timezone(settings: Mapping[str, Any] | None = None) -> ZoneInfo:
    """Fuso do sítio (``[site].timezone``), com fallback para o de Recife."""
    try:
        return ZoneInfo(str(site_settings(settings)["timezone"]))
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(str(DEFAULT_SETTINGS["site"]["timezone"]))


def _horario_local(texto: Any, fuso: ZoneInfo) -> datetime | None:
    """Interpreta um horário ISO do TOML no fuso do sítio."""
    valor = str(texto or "").strip()
    if not valor:
        return None
    try:
        horario = datetime.fromisoformat(valor)
    except ValueError:
        return None
    return horario.replace(tzinfo=fuso) if horario.tzinfo is None else horario.astimezone(fuso)


def site_window(settings: Mapping[str, Any] | None = None) -> tuple[datetime, datetime]:
    """Janela inicial do planejamento: ``(início, fim)`` no fuso do sítio.

    Usa ``[site] start``/``end``; sem eles, começa agora e dura 4 h (o mesmo
    padrão de antes, agora configurável por evento). Um fim anterior ao início
    é corrigido para início + 4 h.
    """
    dados = site_settings(settings)
    fuso = site_timezone(settings)
    agora = datetime.now(fuso)
    inicio = _horario_local(dados.get("start"), fuso) or agora
    fim = _horario_local(dados.get("end"), fuso) or (inicio + timedelta(hours=4))
    if fim <= inicio:
        fim = inicio + timedelta(hours=4)
    return inicio, fim
