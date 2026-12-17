"""Observações: lista com filtros, paginação, seleção e análise offline."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest

from radioastro.application.calibration import db_para_linear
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


def _record_espectros(
    path: Path,
    espectros: np.ndarray,
    *,
    mode: str = "SKY",
    channels: int | None = None,
) -> Path:
    """Grava espectros conhecidos (dB) para a análise offline.

    O SDHDF guarda potência linear (é o que o rfstream entrega); a conversão
    mantém a leitura de volta em dB, que é a unidade do painel.
    """
    dados = db_para_linear(np.atleast_2d(np.asarray(espectros, dtype=np.float32)))
    canais = int(channels or dados.shape[1])
    frequencies = np.linspace(1419e6, 1421e6, canais)
    agora = time.time()
    with SdhdfRecorder(
        path,
        channels=canais,
        center_frequency_hz=1420e6,
        sample_rate_hz=2e6,
        metadata={
            "operador": "teste",
            "antena": "MOCK",
            "modo_observacao": mode,
            "tempo_integracao_sec": 1.0,
            "fonte": "fake://offline",
        },
        resume=path.exists(),
    ) as recorder:
        recorder.append(
            dados,
            timestamps=[agora + indice for indice in range(dados.shape[0])],
            frequencies_hz=frequencies,
        )
    return path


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


def test_selecionar_linha_abre_a_observacao(observacoes: Path):
    """Clicar numa linha escolhe a observação e monta o gráfico."""
    painel = HistoryPanel(data_dir=observacoes)
    caminho = str(painel._visiveis.iloc[1]["_path"])

    class _Evento:
        row = 1

    painel._on_linha_click(_Evento())

    assert painel.arquivo_selecionado == caminho
    assert painel._matriz_db is not None
    assert painel.pipe_waterfall.data is not None
    assert painel.pipe_espectro.data is not None
    # o selo mostra qual arquivo está aberto (sem clique às cegas)
    assert Path(caminho).name in painel.selo_selecao.object


def test_metadados_em_grade_com_os_campos_do_arquivo(observacoes: Path):
    """Os metadados viram uma grade rótulo/valor (sem sobreposição de texto)."""
    painel = HistoryPanel(data_dir=observacoes)
    painel._atualizar_grafico()

    html = painel.painel_metadados.object
    assert "<dl class='obs-meta'>" in html
    for rotulo in ("Arquivo", "Operador", "Antena", "Frequência", "Modos", "Validação"):
        assert f"<dt>{rotulo}</dt>" in html
    assert "SDHDF válido" in html


def test_decimacao_e_acumulo_reduzem_a_matriz(tmp_path: Path):
    """Decimação corta linhas e acúmulo junta canais vizinhos."""
    espectros = np.arange(8 * 32, dtype=np.float32).reshape(8, 32)
    arquivo = _record_espectros(tmp_path / "larga.hdf", espectros)
    painel = HistoryPanel(data_dir=tmp_path)
    painel.arquivo_selecionado = str(arquivo)
    painel._atualizar_grafico()

    assert painel._matriz_db.shape == (8, 32)

    painel.decim_select.value = 2
    painel.acum_select.value = 4

    assert painel._matriz_db.shape == (4, 8)
    assert painel._freqs.size == 8
    assert painel._tempos.size == 4
    # acúmulo é média dos canais vizinhos, não amostragem
    assert painel._matriz_db[0, 1] == pytest.approx(espectros[0, 4:8].mean(), abs=1e-5)


def test_espectro_da_observacao_inteira_e_da_area_visivel(tmp_path: Path):
    """O espectro responde à janela escolhida (toda a observação ou o zoom)."""
    espectros = np.tile(np.arange(16, dtype=np.float32), (8, 1))
    espectros[4:] += 100.0  # metade final mais quente
    arquivo = _record_espectros(tmp_path / "janela.hdf", espectros)
    painel = HistoryPanel(data_dir=tmp_path)
    painel.arquivo_selecionado = str(arquivo)
    painel._atualizar_grafico()

    freqs, valores = painel.espectro_da_janela()
    assert freqs.size == 16
    assert valores[0] == pytest.approx(50.0, abs=1e-4)  # média das 8 integrações

    painel.view_select.value = "Área visível"
    painel.range_stream.event(x_range=(1419.5, 1420.5), y_range=(0.0, 3.0))

    freqs, valores = painel.espectro_da_janela()
    assert 0 < freqs.size < 16
    # o primeiro canal da janela é 1419.56 MHz (índice 4), ainda no trecho frio
    assert valores[0] == pytest.approx(float(np.arange(16)[4]), abs=1e-4)


def test_calibracao_de_arquivos_irmaos_habilita_o_modo_calibrado(tmp_path: Path):
    """HOT/COLD na mesma pasta habilitam raw ↔ calibrado no waterfall e espectro."""
    from radioastro.application import synthetic as syn

    caminhos = syn.gerar_exemplo(tmp_path, channels=32)
    painel = HistoryPanel(data_dir=tmp_path)
    painel.arquivo_selecionado = str(caminhos["sky"])
    painel._atualizar_grafico()

    assert painel._calibracao is not None
    assert not painel.chk_calibrate.disabled
    assert not painel.chk_wf_calibrate.disabled

    cru = painel.pipe_waterfall.data[2].copy()
    painel.chk_wf_calibrate.value = True
    assert not np.allclose(painel.pipe_waterfall.data[2], cru)

    painel.chk_calibrate.value = True
    assert painel.pipe_espectro.data["calibrado"] is True


def test_sem_calibracao_os_switches_ficam_desabilitados(tmp_path: Path):
    """Só SKY no diretório: nada de calibração, nada de switches ligados."""
    espectros = np.full((3, 16), -60.0, dtype=np.float32)
    arquivo = _record_espectros(tmp_path / "skymap.hdf", espectros)
    painel = HistoryPanel(data_dir=tmp_path)
    painel.arquivo_selecionado = str(arquivo)
    painel._atualizar_grafico()

    assert painel._calibracao is None
    assert painel.chk_calibrate.disabled
    assert painel.chk_wf_calibrate.disabled
    assert "Sem calibração" in painel.calib_pane.object


def test_baseline_capturada_alimenta_a_subtracao(tmp_path: Path):
    """Capturar a baseline liga a subtração e as estatísticas acompanham."""
    pedestal = np.full(16, -70.0, dtype=np.float32)
    linha = pedestal.copy()
    linha[8] += 10.0  # canal com sinal
    espectros = np.vstack([linha, linha, linha, linha])
    arquivo = _record_espectros(tmp_path / "baseline.hdf", espectros)
    painel = HistoryPanel(data_dir=tmp_path)
    painel.arquivo_selecionado = str(arquivo)
    painel._atualizar_grafico()

    painel._on_capturar_baseline_auto()

    assert painel._baseline is not None
    assert painel.chk_baseline.value is True
    assert "Baseline capturada" in painel.baseline_pane.object
    subtraido = painel.pipe_espectro.data
    assert subtraido["subtraindo"] is True
    assert subtraido["stats"]["max"] == pytest.approx(10.0, abs=0.5)


def test_diretorio_vazio_nao_quebra(tmp_path: Path):
    painel = HistoryPanel(data_dir=tmp_path)

    assert painel.tabela.value.empty
    assert not painel.btn_mais.visible
    assert painel.arquivo_selecionado is None


def test_aba_renderiza_sem_observacao(tmp_path: Path):
    """Estado vazio: o DynamicMap precisa devolver algo que o Bokeh desenhe.

    Devolver ``hv.Overlay()`` sem elementos levantava
    ``SkipRendering: bokeh backend could not plot any Elements`` e derrubava a
    aba inteira — era o "Observações não está funcionando".
    """
    import panel as pn
    from bokeh.document import Document

    painel = HistoryPanel(data_dir=tmp_path)

    root = pn.panel(painel.get_layout()).get_root(Document())

    assert root is not None


def test_dynamicmap_troca_do_vazio_para_a_observacao(tmp_path: Path):
    """O gráfico precisa sobreviver à troca "sem arquivo" → "arquivo aberto".

    O ``DynamicMap`` recusa mudar de tipo entre frames
    (``DynamicMap must only contain one type of object``): devolver ``Curve``
    no estado vazio e ``Image``/``Overlay`` com dados levantava a exceção no
    navegador e a aba ficava sem os gráficos — era o "ainda não vejo os dados".
    """
    import holoviews as hv

    espectros = np.tile(np.arange(16, dtype=np.float32), (8, 1))
    arquivo = _record_espectros(tmp_path / "transicao.hdf", espectros)
    painel = HistoryPanel(data_dir=tmp_path)

    renderer = hv.renderer("bokeh")
    waterfall = hv.DynamicMap(
        painel._plot_waterfall,
        streams=[painel.pipe_waterfall, painel.range_stream, painel.bounds_stream],
    )
    espectro = hv.DynamicMap(painel._plot_espectro, streams=[painel.pipe_espectro])

    # estado vazio: um frame de cada tipo é gravado no cache do DynamicMap
    vazio_waterfall = type(waterfall[()])
    vazio_espectro = type(espectro[()])
    renderer.get_plot(waterfall)
    renderer.get_plot(espectro)

    painel.arquivo_selecionado = str(arquivo)
    painel._atualizar_grafico()

    assert type(waterfall[()]) is vazio_waterfall
    assert type(espectro[()]) is vazio_espectro
    renderer.get_plot(waterfall)
    renderer.get_plot(espectro)


def test_arquivo_com_varios_produtos_exige_escolha(tmp_path: Path):
    """Com 1 produto o seletor fica escondido; com 2 ele aparece e troca a matriz."""
    from radioastro.application.calibration import db_para_linear

    simples = _record_espectros(tmp_path / "simples.hdf", np.full((2, 8), -60.0, np.float32))
    painel = HistoryPanel(data_dir=tmp_path)
    painel.arquivo_selecionado = str(simples)
    painel._atualizar_grafico()
    assert painel.select_produto.visible is False

    freqs = np.linspace(1419e6, 1421e6, 8)
    primeiro = db_para_linear(np.full(8, -70.0, dtype=np.float32))
    segundo = db_para_linear(np.full(8, -50.0, dtype=np.float32))
    linhas = np.stack([np.vstack([primeiro] * 2), np.vstack([segundo] * 2)], axis=1)
    multi = tmp_path / "multi.hdf"
    with SdhdfRecorder(
        multi,
        channels=8,
        center_frequency_hz=1420e6,
        sample_rate_hz=2e6,
        polarizacoes=2,
        metadata={"modo_observacao": "SKY", "fonte": "multi://"},
    ) as recorder:
        recorder.append(linhas, timestamps=[time.time(), time.time() + 1.0], frequencies_hz=freqs)

    painel.arquivo_selecionado = str(multi)
    painel._atualizar_grafico()
    assert painel.select_produto.visible is True
    assert painel.select_produto.options == [0, 1]
    assert painel.select_produto.value == 0
    assert "conjunto" in painel.titulo_obs.object
    assert painel._matriz_db.max() == pytest.approx(-70.0, abs=0.3)

    # trocar o conjunto recarrega a observação naquele produto
    painel.select_produto.value = 1
    assert painel._matriz_db.max() == pytest.approx(-50.0, abs=0.3)
    assert "<b>2</b> de 2" in painel.titulo_obs.object
