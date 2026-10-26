"""Descoberta de fontes no console: só tradução do que o ``rfstream`` acha.

Nada aqui abre socket, chama ``uhd_find_devices`` ou faz ssh: o ``rfstream`` é
substituído por uma lista conhecida, e o teste olha o que o console faz com ela.
"""

from __future__ import annotations

import time

import pytest
from rfstream import Credentials, DiscoveredSource, DiscoveryConfig

from radioastro.infrastructure.adapters import rf_sources
from radioastro.infrastructure.adapters.rf_sources import (
    FAKE_SOURCE,
    RFSource,
    cached_sources,
    detect_rf_sources,
    discovery_config,
    refresh_sources,
    reset_sources,
    source_options,
    source_value,
    sources_version,
    to_rf_source,
)

SETTINGS = {
    "rfstream": {"target": "fake://"},
    "discovery": {
        "subnets": ["192.168.10.0/24"],
        "control_port": 50001,
        "timeout": 0.5,
        "workers": 8,
        "ssh": True,
        "ssh_port": 2222,
        "ssh_timeout": 3.0,
        "username": "uirapuru",
        "password": "",
        "key_path": "~/.ssh/id_ed25519",
        "uhd": True,
        "uhd_timeout": 7.5,
        "local": True,
        "cache_seconds": 5.0,
    },
}

DISCOVERED = [
    DiscoveredSource("Simulation (fake)", "fake://", "fake"),
    DiscoveredSource(
        "RTL-SDR (local)",
        "tcp://127.0.0.1:50001",
        "rtlsdr-local",
        host="127.0.0.1",
        details={"usb_port": "1-1.4", "ids": "0bda:2838"},
    ),
    DiscoveredSource("USRP B210", "uhd://192.168.10.50", "uhd", host="192.168.10.50"),
    DiscoveredSource(
        "RTL-SDR on 192.168.10.2",
        "tcp://192.168.10.2:50001",
        "rtlsdr-host",
        host="192.168.10.2",
        details={"protocol": 1, "sample_rate": 2_400_000},
    ),
]


@pytest.fixture(autouse=True)
def _clean_state():
    """Cada teste começa sem cache local nem no rfstream."""
    reset_sources()
    yield
    reset_sources()


def test_detect_rf_sources_delegates_to_rfstream(monkeypatch):
    seen: dict[str, object] = {}

    def fake_discover(config, use_cache=True):
        seen["config"] = config
        seen["use_cache"] = use_cache
        return DISCOVERED

    monkeypatch.setattr(rf_sources, "discover_sources", fake_discover)
    sources = detect_rf_sources(SETTINGS, use_cache=False)

    assert isinstance(seen["config"], DiscoveryConfig)
    assert seen["use_cache"] is False
    assert [source.kind for source in sources] == [
        "fake",
        "rtlsdr-local",
        "uhd",
        "rtlsdr-host",
    ]
    # todo alvo é utilizável pelo RFClient
    for source in sources:
        assert "://" in source.target


def test_discovery_config_maps_the_settings_section():
    config = discovery_config(SETTINGS)

    assert config.subnets == ("192.168.10.0/24",)
    assert config.control_port == 50001
    assert config.timeout == 0.5
    assert config.workers == 8
    assert config.cache_seconds == 5.0
    assert config.uhd_timeout == 7.5
    assert config.ssh_timeout == 3.0
    assert isinstance(config.credentials, Credentials)
    assert config.credentials.username == "uirapuru"
    assert config.credentials.port == 2222
    assert config.credentials.key_path == "~/.ssh/id_ed25519"


def test_discovery_config_prefers_the_environment_password(monkeypatch):
    monkeypatch.setenv("MINIHORN_SSH_PASSWORD", "do-ambiente")
    config = discovery_config(SETTINGS)
    assert config.credentials is not None
    assert config.credentials.password == "do-ambiente"
    # a senha nunca aparece em repr/log
    assert "do-ambiente" not in repr(config.credentials)


def test_discovery_config_without_credentials_skips_ssh():
    settings = {"discovery": {"username": "", "key_path": "", "password": ""}}
    config = discovery_config(settings)
    assert config.credentials is None


def test_discovery_config_defaults_are_offline_safe():
    config = discovery_config({})
    assert config.subnets == ()
    assert config.include_uhd is True
    assert config.include_local is True


def test_to_rf_source_builds_portuguese_labels():
    local, usrp, host = (to_rf_source(source) for source in DISCOVERED[1:4])

    assert local.label == "RTL-SDR local (rfstreamd) — 1-1.4 · 0bda:2838"
    assert usrp.label == "USRP 192.168.10.50"
    assert host.label == "RTL-SDR em 192.168.10.2 — rfstreamd · 2.4 MS/s"
    assert host.detail == "rfstreamd · 2.4 MS/s"


def test_to_rf_source_marks_an_ssh_only_host():
    source = to_rf_source(
        DiscoveredSource(
            "RTL-SDR on 10.0.0.2",
            "tcp://10.0.0.2:50001",
            "rtlsdr-host",
            host="10.0.0.2",
            details={"ssh": True, "service": "active"},
        )
    )
    assert source.label == "RTL-SDR em 10.0.0.2 — ssh · serviço active"


def test_to_rf_source_says_where_the_usrp_was_found():
    source = to_rf_source(
        DiscoveredSource(
            "USRP B210",
            "uhd://192.168.10.51",
            "uhd",
            host="192.168.10.51",
            details={"product": "B210", "serial": "E3R2XYZ", "via": "10.0.0.2"},
        )
    )
    assert source.kind == "uhd"
    assert source.target == "uhd://192.168.10.51"
    assert source.detail == "via 10.0.0.2 · serial E3R2XYZ"


def test_to_rf_source_leaves_a_plain_local_usrp_label_alone():
    source = to_rf_source(
        DiscoveredSource("USRP B210", "uhd://", "uhd", details={"product": "B210"})
    )
    assert source.label == "USRP B210"
    assert source.detail == ""


def test_to_rf_source_flags_an_ip_conflict():
    """USRP no mesmo IP do daemon: o operador precisa ver o conflito."""
    source = to_rf_source(
        DiscoveredSource(
            "USRP X310",
            "uhd://?args=serial=E3R2XYZ",
            "uhd",
            host="192.168.10.50",
            details={"product": "X310", "serial": "E3R2XYZ", "conflict": "192.168.10.50"},
        )
    )
    assert "conflito de IP com 192.168.10.50" in source.label
    assert source.target == "uhd://?args=serial=E3R2XYZ"


def test_source_options_keeps_two_radios_with_the_same_label():
    """O seletor do Panel é indexado por rótulo: rótulo repetido apaga um rádio."""
    sources = [
        RFSource("USRP B210", "uhd://192.168.10.50"),
        RFSource("USRP B210", "uhd://192.168.10.51"),
    ]
    options = source_options(sources)

    assert list(options.values()) == ["uhd://192.168.10.50", "uhd://192.168.10.51"]
    assert len(options) == 2


def test_source_options_keeps_a_configured_target():
    sources = [RFSource("Simulação (fake)", "fake://")]
    options = source_options(sources, "uhd://192.168.10.50")
    assert options["Simulação (fake)"] == "fake://"
    assert options["Configurado (uhd://192.168.10.50)"] == "uhd://192.168.10.50"


def test_source_value_matches_the_configured_target():
    sources = [RFSource("Simulação (fake)", "fake://"), RFSource("USRP X", "uhd://x")]
    assert source_value(sources, "uhd://x") == "USRP X"
    # um target configurado à mão continua selecionado, mesmo sem detecção
    assert source_value(sources, "nada://") == "Configurado (nada://)"
    assert source_value(sources, None) == "Simulação (fake)"


def test_source_options_without_any_scan_offers_the_simulation():
    assert source_options(None, "fake://") == {FAKE_SOURCE.label: FAKE_SOURCE.target}


def test_refresh_sources_publishes_in_the_background(monkeypatch):
    monkeypatch.setattr(
        rf_sources, "detect_rf_sources", lambda settings, use_cache=True: [FAKE_SOURCE]
    )
    assert cached_sources() is None
    assert refresh_sources(SETTINGS) is True
    deadline = time.monotonic() + 5
    while sources_version() == 0 and time.monotonic() < deadline:
        time.sleep(0.01)
    assert cached_sources() == [FAKE_SOURCE]


def test_refresh_sources_keeps_the_last_result_when_a_scan_fails(monkeypatch):
    """Uma varredura quebrada não pode apagar as fontes que já funcionavam."""
    reset_sources()
    monkeypatch.setattr(
        rf_sources,
        "detect_rf_sources",
        lambda settings, use_cache=True: [
            FAKE_SOURCE,
            RFSource("USRP B210", "uhd://192.168.10.50", "uhd"),
        ],
    )
    refresh_sources(SETTINGS)
    _wait_for_version(1)
    assert len(cached_sources() or []) == 2

    def explode(settings, use_cache=True):
        raise RuntimeError("rede caiu")

    monkeypatch.setattr(rf_sources, "detect_rf_sources", explode)
    refresh_sources(SETTINGS)
    _wait_for_version(2)

    assert len(cached_sources() or []) == 2


def _wait_for_version(version: int) -> None:
    """Espera a thread de varredura publicar um resultado."""
    deadline = time.monotonic() + 5
    while sources_version() < version and time.monotonic() < deadline:
        time.sleep(0.01)


def test_refresh_sources_never_raises(monkeypatch):
    def explode(settings, use_cache=True):
        raise RuntimeError("rede caiu")

    monkeypatch.setattr(rf_sources, "detect_rf_sources", explode)
    refresh_sources(SETTINGS)
    deadline = time.monotonic() + 5
    while sources_version() == 0 and time.monotonic() < deadline:
        time.sleep(0.01)
    # a simulação continua disponível mesmo com a descoberta quebrada
    assert cached_sources() == [FAKE_SOURCE]


def test_refresh_sources_is_idempotent(monkeypatch):
    import threading

    gate = threading.Event()

    def slow(settings, use_cache=True):
        gate.wait(2)
        return [FAKE_SOURCE]

    monkeypatch.setattr(rf_sources, "detect_rf_sources", slow)
    assert refresh_sources(SETTINGS) is True
    assert refresh_sources(SETTINGS) is False
    gate.set()


def test_discovery_config_accepts_extra_subnets():
    settings = {"discovery": {"subnets": ["10.0.0.0/24", "10.1.0.0/24"]}}
    assert discovery_config(settings).subnets == ("10.0.0.0/24", "10.1.0.0/24")
