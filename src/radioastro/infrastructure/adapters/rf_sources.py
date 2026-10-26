"""Fontes RF do console — a descoberta de hardware é do ``rfstream``.

Este módulo não procura hardware: ele traduz :mod:`rfstream.discovery` para o
que a interface Panel consome (um rótulo em português e o ``target`` que o
``RFClient`` entende), guarda o último resultado para o *polling* da UI e
dispara a varredura numa thread de trabalho, para que abrir o console nunca
fique esperando uma rede lenta.

Fluxo::

    settings.toml [discovery]  ->  DiscoveryConfig / Credentials
                               ->  rfstream.discover_sources()
                               ->  RFSource (rótulo + target)

O ``rfstream`` varre a rede local atrás de um plano de controle ``rfstreamd``,
pergunta ao UHD pelos USRPs e, quando há credenciais, inspeciona por SSH os
hosts que aceitam conexão na porta 22 para saber se têm um RTL-SDR plugado.

A detecção nunca levanta exceção: hardware ausente, ``uhd`` mal instalado ou
rede sem resposta apenas reduzem a lista de opções.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from rfstream import (
    Credentials,
    DiscoveredSource,
    DiscoveryConfig,
    discover_sources,
)
from rfstream.discovery import clear_cache

DEFAULT_SCAN_TIMEOUT_S = 1.0
"""Timeout por host quando o ``settings.toml`` não diz outra coisa."""

DEFAULT_SCAN_WORKERS = 64
"""Threads da varredura: o bastante para varrer um /24 em poucos segundos."""

DEFAULT_CACHE_TTL_S = 15.0
"""Janela em que o ``rfstream`` reusa a descoberta anterior."""

DEFAULT_UHD_TIMEOUT_S = 10.0
"""Timeout do ``uhd_find_devices``: ele faz broadcast e espera resposta."""

DEFAULT_SSH_TIMEOUT_S = 10.0
"""Teto de uma inspeção SSH; a primeira conexão é bem mais lenta que 1 s."""

LABELS: dict[str, str] = {
    "fake": "Simulação (fake)",
    "rtlsdr-local": "RTL-SDR local (rfstreamd)",
    "rtlsdr-host": "RTL-SDR em {host}",
    "uhd": "USRP {host}",
}
"""Rótulos em português por tipo de fonte; ``{host}`` é substituído."""


@dataclass(frozen=True)
class RFSource:
    """Uma fonte selecionável na interface."""

    label: str
    target: str
    kind: str = "fake"
    detail: str = ""


FAKE_SOURCE = RFSource("Simulação (fake)", "fake://")
RTLSDR_SOURCE = RFSource("RTL-SDR local (rfstreamd)", "tcp://127.0.0.1", "rtlsdr-local")


# ---------------------------------------------------------------------------
# settings.toml -> rfstream.discovery
# ---------------------------------------------------------------------------


def discovery_config(settings: Mapping[str, Any] | None = None) -> DiscoveryConfig:
    """Monta a configuração de descoberta a partir do ``settings.toml``.

    A senha nunca é lida do arquivo versionado quando ``MINIHORN_SSH_PASSWORD``
    está definida: assim o repositório guarda usuário e chave, e a senha fica no
    ambiente.

    Args:
        settings: Dicionário devolvido por
            :func:`radioastro.interfaces.viewer.config.load_settings`.

    Returns:
        A configuração pronta para :func:`rfstream.discover_sources`.
    """
    section = dict((settings or {}).get("discovery") or {})
    password = os.environ.get("MINIHORN_SSH_PASSWORD") or section.get("password") or None
    credentials = None
    if section.get("username") or section.get("key_path") or password:
        credentials = Credentials(
            username=section.get("username") or None,
            password=str(password) if password else None,
            key_path=section.get("key_path") or None,
            port=int(section.get("ssh_port", 22)),
            timeout=float(section.get("ssh_timeout", DEFAULT_SCAN_TIMEOUT_S * 4)),
        )
    return DiscoveryConfig(
        subnets=tuple(section.get("subnets") or ()),
        control_port=int(section.get("control_port", 50001)),
        timeout=float(section.get("timeout", DEFAULT_SCAN_TIMEOUT_S)),
        workers=int(section.get("workers", DEFAULT_SCAN_WORKERS)),
        ssh=bool(section.get("ssh", True)),
        ssh_timeout=float(section.get("ssh_timeout", DEFAULT_SSH_TIMEOUT_S)),
        credentials=credentials,
        max_ssh_hosts=int(section.get("max_ssh_hosts", 8)),
        include_uhd=bool(section.get("uhd", True)),
        uhd_timeout=float(section.get("uhd_timeout", DEFAULT_UHD_TIMEOUT_S)),
        uhd_addrs=tuple(section.get("uhd_addrs") or ()),
        include_local=bool(section.get("local", True)),
        cache_seconds=float(section.get("cache_seconds", DEFAULT_CACHE_TTL_S)),
    )


# ---------------------------------------------------------------------------
# rfstream.discovery -> interface
# ---------------------------------------------------------------------------


def _detail(source: DiscoveredSource) -> str:
    """Resumo curto dos detalhes que o ``rfstream`` devolveu."""
    details = source.details
    if source.kind == "rtlsdr-local":
        parts = (details.get("usb_port"), details.get("ids"))
        return " · ".join(str(part) for part in parts if part)
    if source.kind == "rtlsdr-host":
        if details.get("ssh"):
            service = details.get("service")
            return f"ssh · serviço {service}" if service else "ssh"
        rate = details.get("sample_rate")
        if isinstance(rate, (int, float)) and rate > 0:
            return f"rfstreamd · {rate / 1e6:.1f} MS/s"
        return "rfstreamd"
    if source.kind == "uhd":
        # ``via`` é o host que relatou o USRP: sem isso o operador não sabe se
        # o rádio está nesta máquina ou atrás de outro host da rede.
        parts = []
        host = details.get("via")
        serial = details.get("serial")
        if host:
            parts.append(f"via {host}")
        if serial:
            parts.append(f"serial {serial}")
        if details.get("conflict"):
            parts.append(f"conflito de IP com {details['conflict']}")
        return " · ".join(parts)
    return ""


def to_rf_source(source: DiscoveredSource) -> RFSource:
    """Traduz uma fonte do ``rfstream`` para o modelo da interface."""
    # Um USRP local não tem endereço: o rótulo usa o produto (``B210``) em vez
    # de sobrar um "USRP" solto.
    nome = source.host or source.details.get("product") or ""
    label = LABELS.get(source.kind, source.label).format(host=nome).strip()
    detail = _detail(source)
    if detail and source.kind != "fake":
        label = f"{label} — {detail}"
    return RFSource(label=label, target=source.target, kind=source.kind, detail=detail)


def detect_rf_sources(
    settings: Mapping[str, Any] | None = None,
    *,
    use_cache: bool = True,
) -> list[RFSource]:
    """Consulta o ``rfstream`` e devolve as fontes disponíveis.

    Args:
        settings: Configuração do console; ``None`` usa os padrões.
        use_cache: Reusa o resultado do ``rfstream`` se ainda estiver quente.

    Returns:
        A simulação primeiro, depois RTL-SDR local, USRPs e hosts remotos.
    """
    discovered = discover_sources(discovery_config(settings), use_cache=use_cache)
    return [to_rf_source(source) for source in discovered]


def source_options(sources: list[RFSource] | None, configured: str | None = None) -> dict[str, str]:
    """Mapeia rótulo -> target, preservando um target configurado à mão.

    O seletor do Panel usa o rótulo como chave, então dois rádios iguais (mesmo
    produto, mesmo nome) apagariam um ao outro. Nesse caso o rótulo recebe o
    target como sufixo, para que nenhuma fonte desapareça da lista.
    """
    options: dict[str, str] = {}
    for source in sources or [FAKE_SOURCE]:
        label = source.label
        if label in options and options[label] != source.target:
            label = f"{label} ({source.target})"
        options[label] = source.target
    if configured and configured not in options.values():
        options[f"Configurado ({configured})"] = configured
    return options


def source_value(sources: list[RFSource] | None, configured: str | None = None) -> str:
    """Rótulo correspondente ao target configurado (ou o primeiro disponível)."""
    options = source_options(sources, configured)
    for label, target in options.items():
        if target == configured:
            return label
    return next(iter(options))


# ---------------------------------------------------------------------------
# Varredura em segundo plano
# ---------------------------------------------------------------------------

_lock = threading.Lock()
_latest: list[RFSource] | None = None
_version = 0
_running = False


def cached_sources() -> list[RFSource] | None:
    """Último resultado entregue pela varredura em segundo plano."""
    return _latest


def sources_version() -> int:
    """Contador incrementado a cada resultado novo (para o *polling* da UI)."""
    return _version


def refresh_sources(settings: Mapping[str, Any] | None = None) -> bool:
    """Varre o hardware numa thread e guarda o resultado em cache.

    Args:
        settings: Configuração do console.

    Returns:
        ``True`` quando uma varredura foi iniciada, ``False`` quando já havia
        uma em curso (a chamada é idempotente).
    """
    global _running
    with _lock:
        if _running:
            return False
        _running = True
    thread = threading.Thread(
        target=_scan,
        args=(dict(settings or {}),),
        name="minihorn-discovery",
        daemon=True,
    )
    thread.start()
    return True


def _scan(settings: Mapping[str, Any]) -> None:
    """Corpo da thread: nunca levanta, para não derrubar o console."""
    global _latest, _version, _running
    try:
        sources = detect_rf_sources(settings, use_cache=False)
    except Exception:  # descoberta é melhor-esforço: a simulação sempre basta
        # Mantém o último resultado conhecido: trocar tudo por ``fake`` esconderia
        # fontes que já estavam funcionando só porque uma sonda falhou.
        with _lock:
            sources = _latest or [FAKE_SOURCE]
    else:
        if not sources:
            sources = [FAKE_SOURCE]
    with _lock:
        _latest = sources
        _version += 1
        _running = False


def reset_sources() -> None:
    """Esquece o cache local e o do ``rfstream`` (usado por testes)."""
    global _latest, _version, _running
    with _lock:
        _latest = None
        _version = 0
        _running = False
    clear_cache()
