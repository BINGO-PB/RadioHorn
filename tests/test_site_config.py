"""Sítio e janela do evento (``[site]``) compartilhados pelas abas.

A posição e a janela do evento precisam chegar à aba Planejamento e à carta
celeste: é o que permite pré-configurar um evento (ex.: ``expotec_2026``) uma
única vez.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from radioastro.interfaces.viewer.config import (
    DEFAULT_SETTINGS,
    load_settings,
    save_settings,
    site_settings,
    site_window,
)

EXPOTEC = {
    "site": {
        "name": "Expotec 2026",
        "latitude": -7.1881850,
        "longitude": -34.8040565,
        "elevation_m": 12.0,
        "timezone": "America/Recife",
        "start": "2026-10-29T15:00",
        "end": "2026-10-29T18:00",
    }
}


def test_site_settings_le_o_toml(tmp_path):
    """A seção ``[site]`` alimenta posição e janela do evento."""
    assert site_settings(EXPOTEC)["latitude"] == pytest.approx(-7.1881850)
    assert site_settings(EXPOTEC)["longitude"] == pytest.approx(-34.8040565)

    inicio, fim = site_window(EXPOTEC)
    fuso = ZoneInfo("America/Recife")
    assert inicio == datetime(2026, 10, 29, 15, 0, tzinfo=fuso)
    assert fim == datetime(2026, 10, 29, 18, 0, tzinfo=fuso)


def test_sem_secao_site_usa_os_padroes():
    """Configuração antiga (sem ``[site]``) continua abrindo como antes."""
    site = site_settings({"instrument": {"frequency_mhz": 1420.0}})

    assert site["latitude"] == DEFAULT_SETTINGS["site"]["latitude"]
    assert site["longitude"] == DEFAULT_SETTINGS["site"]["longitude"]
    assert site["timezone"] == DEFAULT_SETTINGS["site"]["timezone"]


def test_janela_invalida_cai_no_padrao():
    """Data malformada não derruba a aba: volta para agora + 4 h."""
    inicio, fim = site_window({"site": {"start": "29/10/2026 15:00", "end": "x"}})

    assert fim > inicio
    assert (fim - inicio).total_seconds() == pytest.approx(4 * 3600)


def test_fim_antes_do_inicio_e_corrigido():
    inicio, fim = site_window({"site": {"start": "2026-10-29T15:00", "end": "2026-10-29T12:00"}})

    assert fim > inicio


def test_configuracao_do_evento_chega_as_abas(tmp_path):
    """Planejamento e carta celeste abrem com o sítio da configuração."""
    from radioastro.interfaces.viewer.planning_tab import PlanningTab
    from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer

    base = load_settings()
    base.update(EXPOTEC)
    caminho = tmp_path / "expotec.toml"
    save_settings(base, caminho)

    planejamento = PlanningTab(settings_path=str(caminho))
    assert planejamento.lat_input.value == pytest.approx(-7.1881850)
    assert planejamento.lon_input.value == pytest.approx(-34.8040565)
    assert planejamento.start_date_picker.value.hour == 15
    assert planejamento.end_date_picker.value.hour == 18

    carta = SkyMapViewer(settings_path=str(caminho))
    assert carta.lat_input.value == pytest.approx(-7.1881850)
    assert carta.lon_input.value == pytest.approx(-34.8040565)
    # 15:00 em Recife (-03) = 18:00 UTC
    assert carta._obstime().iso.startswith("2026-10-29 18:0")


def test_aplicar_settings_atualiza_as_abas(tmp_path):
    """Carregar outra configuração reaproveita o site sem reiniciar."""
    from radioastro.interfaces.viewer.planning_tab import PlanningTab

    planejamento = PlanningTab(settings_path=str(tmp_path / "vazio.toml"))
    planejamento.aplicar_settings(EXPOTEC)

    assert planejamento.lat_input.value == pytest.approx(-7.1881850)
    assert planejamento.lon_input.value == pytest.approx(-34.8040565)
    assert planejamento.start_date_picker.value.hour == 15
