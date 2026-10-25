"""Histórico: lista de observações com filtros, paginação e seleção."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest

from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder
from radioastro.interfaces.viewer.historypanel import HistoryPanel


def _record(path: Path, *, mode: str, fonte: str, channels: int = 8) -> None:
    """Grava uma observação mínima e válida em SDHDF."""
    frequencies = np.linspace(1419e6, 1421e6, channels)
    with SdhdfRecorder(
        path,
        channels=channels,
        center_frequency_hz=1420e6,
        sample_rate_hz=2e6,
        metadata={
            "operador": "teste",
            "antena": "MOCK",
            "modo_observacao": mode,
            "tempo_integracao_sec": 1.0,
            "fonte": fonte,
        },
    ) as recorder:
        recorder.append(
            np.abs(np.random.default_rng(0).normal(size=(2, channels))),
            timestamps=[time.time(), time.time() + 1.0],
            frequencies_hz=frequencies,
        )


@pytest.fixture
def observacoes(tmp_path: Path) -> Path:
    for index in range(7):
        _record(
            tmp_path / f"obs_{index:02d}.hdf",
            mode="COLD" if index % 2 else "SKY",
            fonte=f"fake://{index}",
        )
    return tmp_path


def test_tabela_mostra_cinco_e_carrega_mais(observacoes: Path):
    """A lista mostra cinco observações por vez e cresce com "Carregar mais"."""
    painel = HistoryPanel(data_dir=observacoes)

    assert len(painel.tabela.value) == 5
    assert painel.btn_mais.visible
    assert list(painel.tabela.value.columns) == [
        "Arquivo",
        "Início (UTC)",
        "Duração (s)",
        "Fonte",
        "Freq. (MHz)",
        "NFFT",
        "Modo",
    ]

    painel._mostrar_mais()

    assert len(painel.tabela.value) == 7
    assert not painel.btn_mais.visible


def test_metadados_do_arquivo_aparecem_na_lista(observacoes: Path):
    """Fonte, frequência, NFFT, modo e duração vêm do SDHDF."""
    painel = HistoryPanel(data_dir=observacoes)

    linha = painel.tabela.value.iloc[0]
    assert str(linha["Fonte"]).startswith("fake://")
    assert float(linha["Freq. (MHz)"]) == 1420.0
    assert int(linha["NFFT"]) == 8
    assert linha["Modo"] in {"SKY", "COLD"}
    assert float(linha["Duração (s)"]) >= 1.0


def test_filtros_por_texto_e_por_modo(observacoes: Path):
    """Busca textual e filtro de modo reduzem a lista."""
    painel = HistoryPanel(data_dir=observacoes)

    painel.filtro_modo.value = "COLD"
    assert set(painel.tabela.value["Modo"]) == {"COLD"}

    painel.filtro_modo.value = "Todos"
    painel.filtro_texto.value = "fake://3"
    assert list(painel.tabela.value["Fonte"]) == ["fake://3"]

    painel.filtro_texto.value = "sem-resultado"
    assert painel.tabela.value.empty


def test_selecionar_linha_carrega_a_cachoeira(observacoes: Path):
    """Clicar numa linha escolhe a observação e monta o gráfico."""
    painel = HistoryPanel(data_dir=observacoes)
    caminho = str(painel._visiveis.iloc[1]["_path"])

    class _Evento:
        row = 1

    painel._on_linha_click(_Evento())

    assert painel.arquivo_selecionado == caminho
    assert painel.grafico_container[0].__class__.__name__ == "HoloViews"


def test_diretorio_vazio_nao_quebra(tmp_path: Path):
    painel = HistoryPanel(data_dir=tmp_path)

    assert painel.tabela.value.empty
    assert not painel.btn_mais.visible
    assert painel.arquivo_selecionado is None
