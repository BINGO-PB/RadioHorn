"""Análise offline de observações SDHDF (aba **Observações**).

A aba abre um arquivo já gravado e tudo o que aparece responde ao que está na
tela: o waterfall pode ser visto cru ou calibrado, com decimação (tempo) e
acúmulo (canais) para caber na tela; o espectro vem da área visível do
waterfall (zoom) ou da observação inteira, com ou sem baseline e com ou sem
calibração.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import holoviews as hv
import numpy as np
import pandas as pd
import panel as pn
from holoviews.streams import BoundsXY, Pipe, RangeXY

from radioastro.application.calibration import (
    Calibracao,
    arpls_baseline,
    baseline_da_janela_mais_quieta,
    baseline_da_selecao,
    calibracao_de_arquivos,
    calibracao_do_arquivo,
    descrever,
    linear_para_db,
)
from radioastro.application.spectra import (
    limites_do_espectro,
    limites_robustos,
    suavizar_savitzky,
)
from radioastro.domain.shared.paths import get_observations_dir
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

if TYPE_CHECKING:  # h5py/datashader só entram quando há observação para abrir
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider

hv.extension("bokeh", logo=False)

# O waterfall desenha a observação inteira: o arquivo é rasterizado pelo
# Datashader ("carregar o arquivo inteiro") e o que vai para o navegador é a
# imagem já reduzida à resolução da tela, não a matriz crua. O raster é gerado
# com a proporção da janela (1100 x 640) para não esticar a imagem.
_WF_PIXELS_W = 1100
_WF_PIXELS_H = 640

# Altura das duas janelas de análise — prioridade para ler a estrutura do
# espectro (linha, RFI, banda passante): cada gráfico ocupa meia tela e a aba
# rola. O antigo 270/240 cabia junto com a tabela, mas deixava o espectro
# pequeno demais para análise.
_WF_ALTURA = 540
_ESP_ALTURA = 480

_CHUNK_LINHAS = 2000
"""Linhas por bloco ao integrar o espectro no tempo (memória O(canais))."""

# kdims/vdims exclusivos da aba (o HoloViews compartilha ranges entre plots que
# usam o mesmo *label* de dimensão — e aí um gráfico herda a escala do outro).
_WF_KDIMS = [
    hv.Dimension("freq_obs_mhz", label="Frequência (MHz)"),
    hv.Dimension("tempo_obs_s", label="Tempo desde UTC_START (s)"),
]
_WF_VDIMS = [hv.Dimension("potencia_obs_db", label="dB")]
_ESP_KDIMS = [hv.Dimension("freq_esp_mhz", label="Frequência (MHz)")]
_ESP_VDIMS = [hv.Dimension("potencia_esp_db", label="Potência (dB)")]
_PLOT_TOOLS = ["hover", "save", "pan", "wheel_zoom", "reset"]

_ESTATISTICAS = {"Média": np.nanmean, "Mediana": np.nanmedian}

# Fundo e tipografia da tabela no mesmo tom do console (Tabulator nasce claro)
_TABELA_CSS = """
:host {
  --tabela-fundo: #0b1220;
  --tabela-faixa: #111a2b;
  --tabela-cabecalho: #1e293b;
  --tabela-linha: rgba(255, 255, 255, 0.06);
  --tabela-texto: #e2e8f0;
  --tabela-suave: #94a3b8;
  font-family: Inter, "Plus Jakarta Sans", system-ui, sans-serif;
  color: var(--tabela-texto);
  background: var(--tabela-fundo);
  border: 1px solid var(--tabela-linha);
  border-radius: 10px;
  overflow: hidden;
}
:host .tabulator {
  background: var(--tabela-fundo);
  border: none;
  font-family: inherit;
  font-size: 12.5px;
}
:host .tabulator .tabulator-header {
  background: var(--tabela-cabecalho);
  color: var(--tabela-suave);
  border-bottom: 1px solid var(--tabela-linha);
  font-weight: 600;
}
:host .tabulator .tabulator-header .tabulator-col {
  background: var(--tabela-cabecalho);
  color: var(--tabela-suave);
  border-right: 1px solid rgba(255, 255, 255, 0.04);
}
:host .tabulator .tabulator-row {
  background: var(--tabela-fundo);
  color: var(--tabela-texto);
}
:host .tabulator .tabulator-row:nth-child(even) {
  background: var(--tabela-faixa);
}
:host .tabulator .tabulator-row:hover {
  background: var(--tabela-cabecalho);
}
:host .tabulator .tabulator-row.tabulator-selected {
  background: rgba(6, 182, 212, 0.18);
  color: #ffffff;
}
:host .tabulator .tabulator-cell {
  border-right: 1px solid rgba(255, 255, 255, 0.04);
  padding: 6px 10px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
:host .tabulator .tabulator-footer {
  background: var(--tabela-faixa);
  color: var(--tabela-suave);
  border-top: 1px solid var(--tabela-linha);
}
"""

# Metadados em grade: rótulo à esquerda, valor à direita. Sem isto os textos
# longos (caminho, modos, status) se sobrepunham à borda do painel lateral.
_META_CSS = """
.obs-meta {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    column-gap: 10px;
    row-gap: 3px;
    font-family: Inter, "Plus Jakarta Sans", system-ui, sans-serif;
    font-size: 11px;
    line-height: 1.5;
    color: #cbd5e1;
}
.obs-meta dt {
    color: #94a3b8;
    font-size: 9.5px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    white-space: nowrap;
}
.obs-meta dd {
    margin: 0;
    color: #e2e8f0;
    overflow-wrap: anywhere;
    word-break: break-word;
}
.obs-meta .ok { color: #10b981; }
.obs-meta .ruim { color: #ef4444; }
"""


def _titulo(texto: str, *, cor: str = "text-slate-200") -> pn.pane.HTML:
    """Cabeçalho de seção no padrão visual do console."""
    return pn.pane.HTML(
        f"<h3 class='font-display {cor} font-bold tracking-widest uppercase text-xs "
        f"m-0 border-b border-white/10 pb-1'>{texto}</h3>",
        margin=(0, 0, 6, 0),
    )


class HistoryPanel:
    """Browse and render recorded SDHDF observations."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = Path(data_dir).expanduser() if data_dir else get_observations_dir()
        self._provider: SdhdfProvider | None = None
        self._metadata_cache: dict[tuple[str, float], dict] = {}
        self.visible = 5
        self.arquivo_selecionado: str | None = None

        # Janela de dados carregada (decimada/acumulada e em dB cru)
        self._data: Any = None
        self._freqs: np.ndarray | None = None
        self._tempos: np.ndarray | None = None
        self._matriz_db: np.ndarray | None = None
        self._ultima_janela: tuple | None = None

        # Calibração / baseline da observação aberta
        self._calibracao: Calibracao | None = None
        self._baseline: np.ndarray | None = None
        self._baseline_origem = ""
        self._stats: dict[str, float] = {}

        # -- filtros e lista --------------------------------------------------
        self.filtro_texto = pn.widgets.TextInput(
            name="Buscar",
            placeholder="arquivo, fonte, modo...",
            sizing_mode="stretch_width",
        )
        self.filtro_modo = pn.widgets.Select(
            name="Modo de Observação",
            options=["Todos"],
            value="Todos",
            sizing_mode="stretch_width",
        )
        self.tabela = pn.widgets.Tabulator(
            pd.DataFrame(),
            selectable=True,
            show_index=False,
            page_size=None,
            theme="midnight",
            layout="fit_data_stretch",
            stylesheets=[_TABELA_CSS],
            height=180,
            widths={
                "Arquivo": 255,
                "Início (UTC)": 150,
                "Duração (s)": 95,
                "Fonte": 140,
                "Freq. (MHz)": 105,
                "NFFT": 80,
                "Modo": 110,
            },
            sizing_mode="stretch_width",
        )
        # Sem largura fixa: os dois botões dividem os 300 px da coluna de
        # filtros (170 px cada transbordavam sobre a coluna da tabela).
        self.btn_mais = pn.widgets.Button(
            name="Mais",
            button_type="light",
            icon="chevron-down",
            sizing_mode="stretch_width",
        )
        self.btn_atualizar = pn.widgets.Button(
            name="Atualizar",
            button_type="default",
            icon="refresh",
            sizing_mode="stretch_width",
        )
        self.btn_carregar = pn.widgets.Button(
            name="Abrir observação",
            button_type="primary",
            icon="database",
            sizing_mode="stretch_width",
        )
        self.selo_selecao = pn.pane.Markdown(
            "*Nenhuma observação selecionada.*", styles={"font-size": "11px"}
        )

        # -- controles da visualização ---------------------------------------
        self.cmap_selector = pn.widgets.Select(
            name="Mapa de Cores",
            options=["inferno", "viridis", "magma", "plasma", "turbo"],
            value="inferno",
            width=160,
        )
        self.decim_select = pn.widgets.Select(
            name="Decimação (tempo)",
            options=[1, 2, 4, 8, 16],
            value=1,
            width=160,
            description="Desenha uma integração a cada N (reduz o custo do waterfall).",
        )
        # Um arquivo SDHDF pode guardar mais de um produto no eixo 1 de
        # ``astronomy_data/data`` (um por polarização). Com um só, o seletor
        # fica escondido; com vários, é ele que diz qual conjunto está na tela.
        self.select_produto = pn.widgets.Select(
            name="Conjunto de dados",
            options=[0],
            value=0,
            width=170,
            visible=False,
            description=(
                "Produto do eixo 1 de astronomy_data/data. O arquivo tem mais de "
                "um; escolha qual exibir."
            ),
        )
        self.acum_select = pn.widgets.Select(
            name="Acúmulo (canais)",
            options=[1, 2, 4, 8],
            value=1,
            width=150,
            description="Combina N canais vizinhos em um (média), reduzindo o ruído.",
        )
        self.view_select = pn.widgets.RadioButtonGroup(
            name="Janela do espectro",
            options=["Área visível", "Observação inteira"],
            value="Observação inteira",
            button_type="light",
            width=290,
        )
        self.stat_select = pn.widgets.Select(
            name="Estatística",
            options=list(_ESTATISTICAS),
            value="Média",
            width=110,
        )
        self.chk_wf_calibrate = pn.widgets.Switch(
            name="Waterfall calibrado", value=False, disabled=True, width=190
        )
        self.chk_calibrate = pn.widgets.Switch(
            name="Espectro calibrado", value=False, disabled=True, width=190
        )
        self.chk_baseline = pn.widgets.Switch(name="Subtrair baseline", value=False, width=190)
        self.btn_calibracao = pn.widgets.Button(
            name="Detectar calibração",
            button_type="light",
            width=280,
            description="Procura blocos HOT/COLD no arquivo (ou em arquivos irmãos).",
        )
        self.btn_baseline_auto = pn.widgets.Button(
            name="Baseline automática",
            button_type="light",
            width=165,
            description="arPLS da janela mais quieta da observação.",
        )
        self.btn_baseline_manual = pn.widgets.Button(
            name="Baseline da seleção",
            button_type="light",
            width=165,
            description="Usa o zoom (ou o retângulo) do waterfall como seleção.",
        )
        self.calib_pane = pn.pane.Markdown(
            "*Sem calibração carregada.*", styles={"font-size": "11px"}
        )
        self.baseline_pane = pn.pane.Markdown(
            "*Sem baseline capturada.*", styles={"font-size": "11px"}
        )
        self.estatistica_pane = pn.pane.Markdown(
            "*Aguardando observação...*", styles={"font-size": "11px"}
        )
        self.painel_metadados = pn.pane.HTML(
            "<div class='obs-meta'><dt>Arquivo</dt><dd>—</dd></div>",
            stylesheets=[_META_CSS],
            sizing_mode="stretch_width",
        )
        self.titulo_obs = _titulo("Nenhuma observação aberta", cor="text-emerald-400")
        self.dica_selecao = pn.pane.Markdown(
            f"<span style='color:{PALETTE['texto_fraco']};font-size:10px'>"
            "*Área visível*: dê zoom no waterfall e o espectro acompanha a janela. "
            "*Baseline da seleção*: usa esse mesmo retângulo (sem zoom, a "
            "observação inteira).</span>",
            margin=(0, 0, 4, 0),
        )

        # -- streams / gráficos ---------------------------------------------
        self.pipe_waterfall: Pipe = Pipe(data=None)
        self.pipe_espectro: Pipe = Pipe(data=None)
        self.range_stream = RangeXY()
        self.bounds_stream = BoundsXY()
        self.range_stream.add_subscriber(self._on_ranges)
        self.bounds_stream.add_subscriber(self._on_ranges)

        self.grafico_container = pn.Column(
            self.titulo_obs,
            pn.FlexBox(
                self.chk_wf_calibrate,
                self.decim_select,
                self.acum_select,
                self.select_produto,
                self.cmap_selector,
                sizing_mode="stretch_width",
                styles={"gap": "10px", "align-items": "flex-end", "flex-wrap": "wrap"},
            ),
            pn.pane.HoloViews(
                hv.DynamicMap(
                    self._plot_waterfall,
                    streams=[self.pipe_waterfall, self.range_stream, self.bounds_stream],
                ),
                sizing_mode="stretch_width",
                min_height=_WF_ALTURA,
            ),
            # Os controles do espectro ficam numa única linha (com quebra) para
            # o gráfico não ser empurrado para fora da tela.
            pn.FlexBox(
                self.view_select,
                self.stat_select,
                self.chk_calibrate,
                self.chk_baseline,
                self.btn_baseline_auto,
                self.btn_baseline_manual,
                sizing_mode="stretch_width",
                styles={"gap": "10px", "align-items": "center", "flex-wrap": "wrap"},
            ),
            pn.pane.HoloViews(
                hv.DynamicMap(self._plot_espectro, streams=[self.pipe_espectro]),
                sizing_mode="stretch_width",
                min_height=_ESP_ALTURA,
            ),
            pn.Row(
                self.estatistica_pane,
                self.baseline_pane,
                sizing_mode="stretch_width",
                styles={"gap": "18px"},
            ),
            self.dica_selecao,
            sizing_mode="stretch_width",
        )

        # -- eventos ---------------------------------------------------------
        self.btn_atualizar.on_click(self._atualizar_opcoes)
        self.btn_carregar.on_click(self._atualizar_grafico)
        self.select_produto.param.watch(self._on_produto_change, "value")
        self.cmap_selector.param.watch(self._push_waterfall, "value")
        self._syncing = False
        self.filtro_texto.param.watch(self._atualizar_opcoes, "value")
        self.filtro_modo.param.watch(self._atualizar_opcoes, "value")
        self.btn_mais.on_click(self._mostrar_mais)
        self.tabela.on_click(self._on_linha_click)
        self.decim_select.param.watch(self._on_decimacao_change, "value")
        self.acum_select.param.watch(self._on_decimacao_change, "value")
        self.view_select.param.watch(self._push_espectro, "value")
        self.stat_select.param.watch(self._push_espectro, "value")
        self.chk_baseline.param.watch(self._push_espectro, "value")
        self.chk_calibrate.param.watch(self._push_espectro, "value")
        self.chk_wf_calibrate.param.watch(self._push_waterfall, "value")
        self.btn_calibracao.on_click(self._on_detectar_calibracao)
        self.btn_baseline_auto.on_click(self._on_capturar_baseline_auto)
        self.btn_baseline_manual.on_click(self._on_capturar_baseline_manual)
        self._atualizar_opcoes()

    # -- file list ---------------------------------------------------------

    @property
    def provider(self) -> SdhdfProvider:
        """Leitor SDHDF criado sob demanda (importa h5py apenas aqui)."""
        if self._provider is None:
            from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider

            self._provider = SdhdfProvider()
        return self._provider

    def _arquivos(self) -> list[Path]:
        """Observações do diretório, mais recentes primeiro (glob sem h5py)."""
        root = Path(self.data_dir).expanduser()
        if not root.is_dir():
            return []
        return sorted(
            [*root.glob("*.hdf"), *root.glob("*.h5")],
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )

    def _metadados(self, path: Path) -> dict:
        """Metadados do arquivo, em cache por ``mtime`` (releitura barata)."""
        chave = (str(path), path.stat().st_mtime)
        metadados = self._metadata_cache.get(chave)
        if metadados is None:
            try:
                metadados = self.provider.metadados(path)
            except Exception:  # gravação em curso ou arquivo corrompido
                metadados = {}
            self._metadata_cache[chave] = metadados
        return metadados

    @staticmethod
    def _duracao_sec(metadados: dict) -> str:
        """Duração da aquisição em segundos.

        Prefere a diferença entre UTC_START e UTC_END; quando o cabeçalho tem
        resolução de segundos (aquisições curtas), usa integrações multiplicadas pela integração.
        """
        inicio = metadados.get("utc_start")
        fim = metadados.get("utc_end")
        segundos = 0.0
        if inicio and fim and str(fim) != "None":
            try:
                segundos = (
                    datetime.fromisoformat(str(fim)) - datetime.fromisoformat(str(inicio))
                ).total_seconds()
            except ValueError:
                segundos = 0.0
        if segundos <= 0:
            try:
                # os metadados chegam como numpy int/float ou "N/A"
                segundos = float(metadados.get("integracoes")) * float(
                    metadados.get("tempo_integracao_sec")
                )
            except (TypeError, ValueError):
                segundos = 0.0
        return f"{segundos:.0f}" if segundos > 0 else "—"

    @staticmethod
    def _modos(metadados: dict) -> str:
        """Modos registrados no arquivo (calibração + astronomy no mesmo HDF)."""
        modos = [str(modo) for modo in metadados.get("modos") or []]
        if not modos:
            padrao = metadados.get("modo_observacao")
            modos = [str(padrao)] if padrao else ["N/A"]
        return " + ".join(dict.fromkeys(modos))

    def _linhas(self) -> pd.DataFrame:
        """Uma linha por observação; metadados ficam em cache por mtime."""
        linhas = []
        for path in self._arquivos():
            metadados = self._metadados(path)
            inicio = metadados.get("utc_start")
            linhas.append(
                {
                    "Arquivo": path.name,
                    "Início (UTC)": str(inicio or "—").replace("T", " "),
                    "Duração (s)": self._duracao_sec(metadados),
                    "Fonte": metadados.get("fonte", "N/A"),
                    "Freq. (MHz)": metadados.get("frequencia_central_mhz", "N/A"),
                    "NFFT": metadados.get("canais", "N/A"),
                    "Modo": self._modos(metadados),
                    "_path": str(path),
                }
            )
        return pd.DataFrame(linhas)

    def _filtradas(self, df: pd.DataFrame) -> pd.DataFrame:
        modo = self.filtro_modo.value
        if modo and modo != "Todos" and "Modo" in df:
            df = df[df["Modo"] == modo]
        texto = (self.filtro_texto.value or "").strip().lower()
        if texto and not df.empty:
            alvo = df.drop(columns=["_path"], errors="ignore").astype(str)
            achou = alvo.apply(lambda col: col.str.lower().str.contains(texto, regex=False))
            df = df[achou.any(axis=1)]
        return df

    def _atualizar_opcoes(self, event=None) -> None:
        """Recalcula a lista: filtros, 5 linhas e botão de carregar mais."""
        if getattr(self, "_syncing", False):
            return
        self._df = self._linhas()
        modos = sorted(
            {str(modo) for modo in self._df.get("Modo", []) if str(modo) not in {"", "N/A", "None"}}
        )
        if self.filtro_modo.options != ["Todos", *modos]:
            self._syncing = True
            self.filtro_modo.options = ["Todos", *modos]
            if self.filtro_modo.value not in self.filtro_modo.options:
                self.filtro_modo.value = "Todos"
            self._syncing = False

        filtradas = self._filtradas(self._df)
        self._visiveis = filtradas.head(self.visible)
        self.tabela.value = self._visiveis.drop(columns=["_path"], errors="ignore")
        self.btn_mais.visible = len(filtradas) > len(self._visiveis)
        if self.arquivo_selecionado is None and not self._visiveis.empty:
            self.arquivo_selecionado = str(self._visiveis.iloc[0]["_path"])
        self._atualizar_selo()

    def _atualizar_selo(self) -> None:
        """Mostra qual arquivo está selecionado (evita clique às cegas)."""
        if not self.arquivo_selecionado:
            self.selo_selecao.object = "*Nenhuma observação selecionada.*"
            return
        nome = Path(self.arquivo_selecionado).name
        self.selo_selecao.object = (
            f"<span style='color:{PALETTE['texto_suave']};font-size:11px'>"
            f"Selecionada: <b>{nome}</b></span>"
        )

    def _mostrar_mais(self, event=None) -> None:
        """Revela mais cinco observações da lista."""
        self.visible += 5
        self._atualizar_opcoes()

    def _on_linha_click(self, event) -> None:
        """Seleciona a observação clicada na tabela e abre a cachoeira."""
        row = getattr(event, "row", None)
        if row is None or row >= len(self._visiveis):
            return
        self.arquivo_selecionado = str(self._visiveis.iloc[row]["_path"])
        self._atualizar_selo()
        self._atualizar_grafico()

    # -- janela de dados ---------------------------------------------------

    def _montar_matriz(self) -> None:
        """Materializa a matriz exibida (dB cru), aplicando decimação/acúmulo."""
        self._freqs = None
        self._tempos = None
        self._matriz_db = None
        if self._data is None:
            return

        dados = self._data
        freqs = np.asarray(dados.coords["frequency"].values, dtype=float)
        tempos = np.asarray(dados.coords["time"].values, dtype=float)
        passo = max(1, int(self.decim_select.value))
        fator = max(1, int(self.acum_select.value))
        if passo > 1:
            dados = dados.isel(time=slice(None, None, passo))
            tempos = tempos[::passo]
        if fator > 1 and freqs.size > fator:
            dados = dados.coarsen(frequency=fator, boundary="trim").mean()
            freqs = np.asarray(dados.coords["frequency"].values, dtype=float)

        self._freqs = freqs
        self._tempos = tempos
        # float32: metade da memória de um arquivo comprido sem perda visível
        # (o SDHDF já grava em float32 e o gráfico mostra dB com 1 casa).
        self._matriz_db = np.asarray(dados.values, dtype=np.float32)
        self._ultima_janela = None

        # A baseline capturada acompanha o eixo de canais exibido: quando o
        # acúmulo muda a grade, ela não vale mais e é descartada com aviso.
        if self._baseline is not None and self._baseline.size != freqs.size:
            self._baseline = None
            self.baseline_pane.object = (
                "*Baseline descartada (o eixo de frequência mudou); capture novamente.*"
            )

    def _calibracao_ajustada(self) -> Calibracao | None:
        """Calibração recanalizada para o eixo exibido (após acúmulo de canais)."""
        cal = self._calibracao
        if cal is None or self._freqs is None or self._freqs.size == 0:
            return None
        if cal.canais == self._freqs.size:
            return cal
        # Cada canal exibido é a média de um bloco de canais do original.
        if cal.canais % self._freqs.size:
            return None
        fator = cal.canais // self._freqs.size

        def bloco(valores: np.ndarray) -> np.ndarray:
            recorte = np.asarray(valores, dtype=float)[: fator * self._freqs.size]
            return np.nanmean(recorte.reshape(self._freqs.size, fator), axis=1)

        return Calibracao(
            frequencies_mhz=np.asarray(self._freqs, dtype=float),
            hot_db=bloco(cal.hot_db),
            cold_db=bloco(cal.cold_db),
            t_hot_k=cal.t_hot_k,
            t_cold_k=cal.t_cold_k,
        )

    def matriz_visualizada(self, *, calibrada: bool) -> np.ndarray | None:
        """Matriz do waterfall em dB, opcionalmente calibrada."""
        matriz = self._matriz_db
        if matriz is None:
            return None
        if not calibrada:
            return matriz
        cal = self._calibracao_ajustada()
        if cal is None:
            return matriz
        return linear_para_db(cal.calibrar(matriz))

    # -- calibração --------------------------------------------------------

    def _arquivos_por_modo(self, modos: set[str]) -> dict[str, Path]:
        """Arquivos mais recentes do diretório, um por modo."""
        achados: dict[str, Path] = {}
        for path in self._arquivos():
            modo = str(self._metadados(path).get("modo_observacao") or "").upper()
            if modo in modos and modo not in achados:
                achados[modo] = path
            if len(achados) == len(modos):
                break
        return achados

    def _detectar_calibracao(self, path: Path) -> tuple[Calibracao | None, str]:
        """Calibração do arquivo aberto ou dos HOT/COLD mais recentes da pasta."""
        produto = self._produto_atual()
        modos = {str(modo).upper() for modo in self._metadados(path).get("modos") or []}
        if {"HOT", "COLD"} <= modos:
            try:
                return (
                    calibracao_do_arquivo(path, produto=produto),
                    f"blocos HOT/COLD de `{path.name}`",
                )
            except Exception:  # arquivo em gravação: tenta o par de arquivos
                pass
        por_modo = self._arquivos_por_modo({"HOT", "COLD"})
        if set(por_modo) == {"HOT", "COLD"}:
            try:
                calibracao = calibracao_de_arquivos(
                    por_modo["HOT"], por_modo["COLD"], produto=produto
                )
            except Exception:
                return None, ""
            return (
                calibracao,
                f"HOT `{por_modo['HOT'].name}` · COLD `{por_modo['COLD'].name}`",
            )
        return None, ""

    def _aplicar_calibracao(self, calibracao: Calibracao | None, origem: str) -> None:
        """Habilita (ou desabilita) os switches de calibração com um resumo."""
        self._calibracao = calibracao
        disponivel = calibracao is not None
        for widget in (self.chk_calibrate, self.chk_wf_calibrate):
            widget.disabled = not disponivel
            if not disponivel:
                widget.value = False
        if calibracao is None:
            self.calib_pane.object = (
                "*Sem calibração: grave HOT e COLD (podem estar no mesmo HDF) "
                "para habilitar medidas calibradas.*"
            )
            return
        resumo = descrever(calibracao)
        self.calib_pane.object = f"{resumo['texto']}  \n{origem}"

    def _on_detectar_calibracao(self, event=None) -> None:
        """Refaz a busca por HOT/COLD do arquivo aberto."""
        if not self.arquivo_selecionado:
            self.calib_pane.object = "*Abra uma observação primeiro.*"
            return
        calibracao, origem = self._detectar_calibracao(Path(self.arquivo_selecionado))
        self._aplicar_calibracao(calibracao, origem)
        self._push_waterfall()
        self._push_espectro()
        if pn.state.notifications:
            if calibracao is None:
                pn.state.notifications.warning("Nenhuma calibração HOT/COLD encontrada.")
            else:
                pn.state.notifications.success("Calibração carregada.")

    # -- rendering ---------------------------------------------------------

    def _atualizar_grafico(self, event=None) -> None:
        """Abre a observação selecionada: metadados, waterfall e espectro."""
        filepath = self.arquivo_selecionado
        if not filepath:
            self.titulo_obs.object = (
                "<span class='text-emerald-400'>Nenhuma observação disponível.</span>"
            )
            self.painel_metadados.object = ""
            self.pipe_waterfall.send(None)
            self.pipe_espectro.send(None)
            return

        self.btn_carregar.loading = True
        try:
            metadata = self.provider.metadados(filepath)
            problems = self.provider.validar(filepath)
            produto = self._configurar_produtos(metadata, Path(filepath))
            data = self.provider.carregar_lazy(filepath, produto=produto)
            if data.sizes.get("time", 0) == 0:
                raise ValueError("arquivo sem integrações")

            self._data = data
            self._baseline = None
            self._baseline_origem = ""
            self.baseline_pane.object = "*Sem baseline capturada.*"
            self.painel_metadados.object = self._metadata_html(Path(filepath), metadata, problems)
            self.titulo_obs.object = self._titulo_da_observacao(Path(filepath), metadata, produto)
            self._aplicar_calibracao(*self._detectar_calibracao(Path(filepath)))
            self._montar_matriz()
            self._push_waterfall()
            self._push_espectro()
        except Exception as exc:
            self._data = None
            self._montar_matriz()
            self.titulo_obs.object = (
                f"<span style='color:{PALETTE['perigo']}'>Erro ao processar arquivo</span>"
            )
            self.painel_metadados.object = (
                "<div class='obs-meta'><dt>Erro</dt>"
                f"<dd style='color:{PALETTE['perigo']}'>{exc}</dd></div>"
            )
            self.pipe_waterfall.send(None)
            self.pipe_espectro.send(None)
        finally:
            self.btn_carregar.loading = False

    def _on_decimacao_change(self, event=None) -> None:
        """Reaplica decimação/acúmulo ao arquivo aberto."""
        if self._data is None:
            return
        self._montar_matriz()
        self._push_waterfall()
        self._push_espectro()

    # -- conjunto de dados (eixo 1 de astronomy_data/data) ------------------

    def _produto_atual(self) -> int:
        """Índice do conjunto de dados escolhido (0 quando não há escolha)."""
        try:
            return int(self.select_produto.value or 0)
        except (TypeError, ValueError):
            return 0

    def _configurar_produtos(self, metadata: dict, path: Path) -> int:
        """Ajusta o seletor ao arquivo e devolve o conjunto a exibir.

        Arquivos com um único produto — o caso do nosso recorder — escondem o
        seletor. Com mais de um, ele aparece com as opções e o usuário é
        informado de qual está vendo (o padrão é o primeiro).
        """
        total = max(1, int(metadata.get("produtos") or 1))
        atual = self._produto_atual()
        if atual >= total:
            atual = 0
        opcoes = list(range(total))
        if list(self.select_produto.options) != opcoes:
            self.select_produto.options = opcoes
        self.select_produto.value = atual
        self.select_produto.visible = total > 1
        if total > 1 and pn.state.notifications:
            pn.state.notifications.info(
                f"{path.name}: {total} conjuntos de dados; exibindo o "
                f"{atual + 1}º. Escolha outro em 'Conjunto de dados'.",
                duration=6000,
            )
        return atual

    def _titulo_da_observacao(self, path: Path, metadata: dict, produto: int) -> str:
        """Título da observação, com o conjunto de dados quando há mais de um."""
        texto = f"Observação: {path.name}"
        total = max(1, int(metadata.get("produtos") or 1))
        if total > 1:
            texto += (
                f" · conjunto <b>{produto + 1}</b> de {total}"
                f" (eixo 1 de <code>astronomy_data/data</code>)"
            )
        return f"<span class='text-emerald-400'>{texto}</span>"

    def _on_produto_change(self, event=None) -> None:
        """Recarrega a observação no conjunto de dados escolhido."""
        if self._data is None:
            return
        self._atualizar_grafico()

    # -- waterfall ---------------------------------------------------------

    @staticmethod
    def _plot_vazio_espectro(*, titulo: str = "Espectro") -> hv.Overlay:
        """Estado vazio do espectro: ``Overlay`` com uma curva vazia.

        O ``DynamicMap`` recusa trocar de tipo entre frames (``DynamicMap must
        only contain one type of object``), então o estado vazio precisa ser do
        mesmo tipo do estado com dados — aqui, um ``Overlay`` de ``Curve``. Um
        ``Overlay()`` sem elementos derrubava a aba (``SkipRendering``), por isso
        a curva vazia: ela desenha os eixos e reserva o espaço.
        """
        vazia = hv.Curve([], kdims=[_ESP_KDIMS[0]], vdims=_ESP_VDIMS)
        return hv.Overlay([vazia]).opts(
            title=titulo,
            axiswise=True,
            framewise=True,
            responsive=True,
            min_height=_ESP_ALTURA,
            show_grid=True,
            tools=_PLOT_TOOLS,
            hooks=[apply_plot_theme],
        )

    def _plot_vazio_waterfall(self, *, titulo: str = "Waterfall") -> hv.Image:
        """Estado vazio do waterfall: ``Image`` todo NaN (mesmo tipo do real)."""
        vazio = np.full((2, 2), np.nan, dtype=np.float32)
        return hv.Image(
            vazio,
            bounds=(0.0, 0.0, 1.0, 1.0),
            kdims=_WF_KDIMS,
            vdims=_WF_VDIMS,
        ).opts(
            title=titulo,
            cmap=self.cmap_selector.value,
            colorbar=False,
            # Faixa fixa: um ``Image`` todo NaN faria o HoloViews reclamar
            # ("All-NaN slice encountered") ao calcular os limites.
            clim=(-1.0, 1.0),
            axiswise=True,
            framewise=True,
            responsive=True,
            min_height=_WF_ALTURA,
            bgcolor="black",
            tools=_PLOT_TOOLS,
            hooks=[apply_plot_theme],
        )

    def _push_waterfall(self, event=None) -> None:
        """Envia a matriz do waterfall no modo escolhido (cru ou calibrado)."""
        matriz = self.matriz_visualizada(calibrada=bool(self.chk_wf_calibrate.value))
        if matriz is None or self._freqs is None or self._tempos is None:
            self.pipe_waterfall.send(None)
            return
        self.pipe_waterfall.send((self._freqs, self._tempos, matriz))

    def _plot_waterfall(self, data, x_range=None, y_range=None, bounds=None):
        """Waterfall frequência (x) x tempo (y) da observação inteira.

        A matriz completa é rasterizada pelo Datashader na resolução do
        gráfico: um arquivo de horas (milhares de integrações x milhares de
        canais) chega ao navegador como uma imagem pequena, sem decimar a
        observação nem perder a estrutura (linha, RFI, banda passante).
        """
        if not data:
            return self._plot_vazio_waterfall()

        freqs, tempos, matriz = data
        f_low, f_high = float(freqs[0]), float(freqs[-1])
        t_low, t_high = float(tempos[0]), float(tempos[-1])
        if f_high <= f_low:
            f_low, f_high = f_low - 0.5, f_high + 0.5
        if t_high <= t_low:
            t_high = t_low + 1.0

        from holoviews.operation.datashader import rasterize

        imagem = hv.Image(
            matriz,
            bounds=(f_low, t_low, f_high, t_high),
            kdims=_WF_KDIMS,
            vdims=_WF_VDIMS,
        )
        # ``dynamic=False``: raster estático (sem RangeXY) porque o gráfico
        # sempre mostra a observação inteira — zoom é só do navegador.
        raster = rasterize(
            imagem,
            dynamic=False,
            width=_WF_PIXELS_W,
            height=_WF_PIXELS_H,
        )

        calibrado = bool(self.chk_wf_calibrate.value)
        opcoes: dict[str, Any] = {
            "cmap": self.cmap_selector.value,
            "colorbar": True,
            # O Bokeh escreve o título da colorbar na vertical e ele caía sobre
            # os números; o título do gráfico já diz "(cru, dB)".
            "colorbar_opts": {"title": ""},
            "title": "Waterfall · calibrado (dB)" if calibrado else "Waterfall (cru, dB)",
            "axiswise": True,
            # Escala automática a cada arquivo aberto: sem ``framewise`` o
            # HoloViews manteria o clim/ranges da observação anterior.
            "framewise": True,
            "tools": _PLOT_TOOLS,
            "active_tools": ["wheel_zoom"],
            "responsive": True,
            "min_height": _WF_ALTURA,
            "bgcolor": "black",
            "hooks": [apply_plot_theme],
        }
        # Escala de cor robusta calculada no carregamento (percentis do raster).
        limites = limites_robustos(raster.dimension_values(2, flat=False))
        if limites is not None:
            opcoes["clim"] = limites
        return raster.opts(**opcoes)

    def _on_ranges(self, *args: Any, **kwargs: Any) -> None:
        """Guarda a janela visível/selecionada do waterfall.

        Assinantes de ``Stream`` recebem os parâmetros alterados como kwargs
        (``x_range=``, ``y_range=``, ``bounds=``); por isso a assinatura aceita
        ambos e lê sempre o estado atual dos streams.
        """
        x_range = getattr(self.range_stream, "x_range", None)
        y_range = getattr(self.range_stream, "y_range", None)
        bounds = getattr(self.bounds_stream, "bounds", None)
        janela = (tuple(x_range or ()), tuple(y_range or ()), tuple(bounds or ()))
        if janela == self._ultima_janela:
            return
        self._ultima_janela = janela
        if self.view_select.value == "Área visível":
            self._agendar_espectro()

    def _agendar_espectro(self) -> None:
        """Recalcula o espectro fora do render atual (o documento está travado)."""
        curdoc = pn.state.curdoc
        if curdoc is not None:
            curdoc.add_next_tick_callback(self._push_espectro)
        else:
            self._push_espectro()

    # -- espectro ----------------------------------------------------------

    def janela_do_espectro(self) -> tuple[tuple[float, float], tuple[float, float]]:
        """``((f_min, f_max), (t_min, t_max))`` usados para integrar o espectro."""
        freqs = self._freqs
        tempos = self._tempos
        if freqs is None or tempos is None:
            return (0.0, 0.0), (0.0, 0.0)

        faixa_obs = (float(freqs.min()), float(freqs.max()))
        janela_obs = (float(tempos.min()), float(tempos.max()))
        if self.view_select.value != "Área visível":
            return faixa_obs, janela_obs

        # Retângulo desenhado (box select) tem prioridade sobre o zoom.
        bounds = getattr(self.bounds_stream, "bounds", None)
        if bounds and len(bounds) == 4:
            x0, y0, x1, y1 = (float(valor) for valor in bounds)
            return (min(x0, x1), max(x0, x1)), (min(y0, y1), max(y0, y1))

        x_range = getattr(self.range_stream, "x_range", None)
        y_range = getattr(self.range_stream, "y_range", None)
        if x_range and y_range:
            return (float(x_range[0]), float(x_range[1])), (
                float(y_range[0]),
                float(y_range[1]),
            )
        # Sem zoom (ou antes do primeiro render) a janela é a observação toda.
        return faixa_obs, janela_obs

    def espectro_da_janela(self, matriz: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Integra a banda na janela atual (média ou mediana no tempo)."""
        matriz = self._matriz_db if matriz is None else matriz
        if matriz is None or self._freqs is None or self._tempos is None:
            return np.zeros(0), np.zeros(0)

        faixa_freq, janela_tempo = self.janela_do_espectro()
        colunas = (self._freqs >= faixa_freq[0]) & (self._freqs <= faixa_freq[1])
        linhas = (self._tempos >= janela_tempo[0]) & (self._tempos <= janela_tempo[1])
        if not colunas.any():
            colunas = np.ones(self._freqs.size, dtype=bool)
        if not linhas.any():
            linhas = np.ones(self._tempos.size, dtype=bool)

        indices_linhas = np.flatnonzero(linhas)
        indices_colunas = np.flatnonzero(colunas)
        agregador = _ESTATISTICAS.get(self.stat_select.value, np.nanmean)
        with np.errstate(invalid="ignore"):
            if agregador is np.nanmean:
                valores = self._media_no_tempo(matriz, indices_linhas, indices_colunas)
            else:
                # A mediana precisa do bloco inteiro (não dá para acumular).
                valores = np.nanmedian(matriz[np.ix_(indices_linhas, indices_colunas)], axis=0)
        return self._freqs[colunas], np.asarray(valores, dtype=float)

    @staticmethod
    def _media_no_tempo(matriz: np.ndarray, linhas: np.ndarray, colunas: np.ndarray) -> np.ndarray:
        """Média no tempo somando por blocos de linhas.

        Copiar a janela inteira com ``np.ix_`` custava outra matriz completa na
        memória (≈1 GB em 8 h de 4096 canais, ≈3 GB em 24 h). Somando bloco a
        bloco, o pico fica em O(canais).
        """
        soma = np.zeros(colunas.size, dtype=np.float64)
        peso = np.zeros(colunas.size, dtype=np.float64)
        for inicio in range(0, linhas.size, _CHUNK_LINHAS):
            bloco = matriz[np.ix_(linhas[inicio : inicio + _CHUNK_LINHAS], colunas)]
            finitos = np.isfinite(bloco)
            soma += np.where(finitos, bloco, 0.0).sum(axis=0, dtype=np.float64)
            peso += finitos.sum(axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.divide(soma, peso, out=np.full_like(soma, np.nan), where=peso > 0)

    def _push_espectro(self, event=None) -> None:
        """Monta o payload do espectro (calibração, baseline e estatísticas)."""
        if self._matriz_db is None:
            self.pipe_espectro.send(None)
            return

        calibrado = bool(self.chk_calibrate.value) and self._calibracao is not None
        freqs, valores = self.espectro_da_janela()
        if freqs.size < 2:
            self.pipe_espectro.send(None)
            return

        if calibrado:
            cal = self._calibracao_ajustada()
            if cal is None:
                calibrado = False
            else:
                try:
                    valores = linear_para_db(cal.calibrar(valores))
                except ValueError as exc:
                    self.calib_pane.object = f"*Falha ao calibrar:* `{exc}`"
                    calibrado = False

        subtraindo = bool(self.chk_baseline.value)
        baseline = self._baseline_para(freqs, calibrado)
        trace = np.zeros_like(valores) if subtraindo else baseline
        if subtraindo:
            valores = valores - baseline

        stats = self._estatisticas(valores)
        self._stats = stats
        self.estatistica_pane.object = self._stats_markdown(
            stats, subtraindo=subtraindo, calibrado=calibrado
        )
        self.pipe_espectro.send(
            {
                "freqs": freqs,
                "valores": valores,
                "baseline_trace": trace,
                "stats": stats,
                "subtraindo": subtraindo,
                "calibrado": calibrado,
            }
        )

    def _baseline_para(self, freqs: np.ndarray, calibrado: bool) -> np.ndarray:
        """Baseline alinhada ao eixo exibido.

        A baseline capturada (auto/seleção) está em dB cru: no modo calibrado
        ela não vale, então o arPLS é recalculado sobre o próprio espectro.
        """
        capturada = self._baseline
        if (
            capturada is not None
            and not calibrado
            and self._freqs is not None
            and capturada.size == self._freqs.size
        ):
            selecao = (self._freqs >= freqs[0]) & (self._freqs <= freqs[-1])
            recorte = np.asarray(capturada, dtype=float)[selecao]
            if recorte.size == freqs.size:
                return recorte
        _, valores = self.espectro_da_janela(self.matriz_visualizada(calibrada=calibrado))
        if valores.size != freqs.size:
            valores = np.zeros_like(freqs)
        return arpls_baseline(valores)

    @staticmethod
    def _estatisticas(valores: np.ndarray) -> dict[str, float]:
        """Mínimo, mediana e máximo do espectro exibido."""
        finitos = valores[np.isfinite(valores)]
        if finitos.size == 0:
            return {"min": 0.0, "median": 0.0, "max": 0.0}
        return {
            "min": float(finitos.min()),
            "median": float(np.median(finitos)),
            "max": float(finitos.max()),
        }

    def _stats_markdown(self, stats: dict[str, float], *, subtraindo: bool, calibrado: bool) -> str:
        cor = PALETTE["texto_suave"]
        unidade = "dB (calibrado)" if calibrado else "dB"
        sufixo = " *(baseline subtraída)*" if subtraindo else ""
        return (
            f"<span style='color:{cor}'>"
            f"min <b>{stats['min']:.1f}</b> · "
            f"mediana <b>{stats['median']:.1f}</b> · "
            f"max <b>{stats['max']:.1f}</b> {unidade}{sufixo}</span>"
        )

    def _plot_espectro(self, data):
        if not data:
            return self._plot_vazio_espectro(titulo="Espectro")

        freqs = np.asarray(data["freqs"], dtype=float)
        valores = np.asarray(data["valores"], dtype=float)
        stats = data["stats"]
        subtraindo = bool(data.get("subtraindo"))
        calibrado = bool(data.get("calibrado"))

        baseline = np.asarray(data["baseline_trace"], dtype=float)
        if baseline.size != valores.size:
            baseline = np.zeros_like(valores)
        suavizada = suavizar_savitzky(valores)

        titulo = "Espectro da observação"
        if calibrado:
            titulo += " · calibrado (dB)"
        if subtraindo:
            titulo += " (baseline subtraída)"
        if self.view_select.value == "Área visível":
            titulo += " · área visível"

        rotulo_metrica = f"Métrica ({self.stat_select.value})"
        curva = hv.Curve(
            (freqs, valores), kdims=_ESP_KDIMS, vdims=_ESP_VDIMS, label=rotulo_metrica
        ).opts(color=PALETTE["acento_1"], line_width=1.6)
        traco_baseline = hv.Curve(
            (freqs, baseline), kdims=_ESP_KDIMS, vdims=_ESP_VDIMS, label="Baseline"
        ).opts(color=PALETTE["baseline"], line_width=1.6)
        traco_suavizado = hv.Curve(
            (freqs, suavizada), kdims=_ESP_KDIMS, vdims=_ESP_VDIMS, label="Espectro suavizado"
        ).opts(color=PALETTE["suavizada"], line_width=1.4)

        def linha(altura: float, cor: str, estilo: str, rotulo: str):
            return hv.Curve(
                ([float(freqs[0]), float(freqs[-1])], [altura, altura]),
                kdims=_ESP_KDIMS,
                vdims=_ESP_VDIMS,
                label=rotulo,
            ).opts(color=cor, line_dash=estilo, line_width=1.2, alpha=0.9)

        camadas = [
            traco_baseline,
            traco_suavizado,
            linha(stats["min"], PALETTE["minimo"], "dotted", "Mínimo"),
            linha(stats["max"], PALETTE["maximo"], "dotted", "Máximo"),
            curva,
        ]
        # Escala vertical própria do espectro: percentis 1/99 (que servem para
        # ``clim`` de imagem) cortavam o topo da linha de 21 cm, porque a linha
        # ocupa poucos canais. O teto vem da curva suavizada.
        limites = limites_do_espectro(valores, suavizada=suavizada)
        opcoes: dict[str, Any] = {
            "axiswise": True,
            "framewise": True,
            "responsive": True,
            "min_height": _ESP_ALTURA,
            "show_grid": True,
            "show_legend": True,
            "legend_position": "bottom",
            "legend_cols": 4,
            "title": titulo,
            "xlabel": "Frequência (MHz)",
            "ylabel": "Potência calibrada (dB)" if calibrado else "Potência (dB)",
            "tools": _PLOT_TOOLS,
            "active_tools": ["wheel_zoom"],
            "hooks": [apply_plot_theme],
            "default_tools": ["save", "reset"],
        }
        if limites is not None:
            opcoes["ylim"] = limites
        return hv.Overlay(camadas).opts(**opcoes)

    # -- baseline ----------------------------------------------------------

    def _historico_exibido(self) -> list[tuple[float, np.ndarray]]:
        """Histórico no formato esperado por ``application.calibration``."""
        if self._matriz_db is None or self._tempos is None:
            return []
        return [
            (float(tempo), self._matriz_db[indice]) for indice, tempo in enumerate(self._tempos)
        ]

    def _on_capturar_baseline_auto(self, event=None) -> None:
        """Baseline arPLS da janela mais quieta da observação."""
        historico = self._historico_exibido()
        if not historico:
            self.baseline_pane.object = "*Abra uma observação primeiro.*"
            return
        duracao = float(self._tempos[-1] - self._tempos[0]) if self._tempos.size else 0.0
        # Um quinto da observação: janela curta demais só pega ruído, e a
        # observação offline pode ter minutos ou horas.
        baseline, inicio = baseline_da_janela_mais_quieta(
            historico, janela_sec=max(duracao, 1.0) / 5.0
        )
        if baseline is None:
            self.baseline_pane.object = "*Sem integrações para capturar a baseline.*"
            return
        self._baseline = np.asarray(baseline, dtype=float)
        self._baseline_origem = f"automática · janela a partir de {inicio:.0f} s"
        self.baseline_pane.object = (
            f"**Baseline capturada** ({self._baseline_origem}) · "
            f"nível {float(np.nanmedian(self._baseline)):.1f} dB"
        )
        self.chk_baseline.value = True
        self._push_espectro()

    def _on_capturar_baseline_manual(self, event=None) -> None:
        """Baseline do retângulo selecionado (ou da área visível) do waterfall."""
        historico = self._historico_exibido()
        if not historico or self._freqs is None:
            self.baseline_pane.object = "*Abra uma observação primeiro.*"
            return

        faixa_freq, janela_tempo = self.janela_do_espectro()
        if self.view_select.value != "Área visível":
            # Sem "área visível" ativa, o zoom ainda é uma seleção legítima.
            x_range = getattr(self.range_stream, "x_range", None)
            y_range = getattr(self.range_stream, "y_range", None)
            if x_range and y_range:
                faixa_freq = (float(x_range[0]), float(x_range[1]))
                janela_tempo = (float(y_range[0]), float(y_range[1]))

        baseline = baseline_da_selecao(
            historico,
            tempo_min=janela_tempo[0],
            tempo_max=janela_tempo[1],
            freq_min=faixa_freq[0],
            freq_max=faixa_freq[1],
            frequencies_mhz=self._freqs,
        )
        if baseline is None:
            self.baseline_pane.object = (
                "*A seleção não tem integrações; escolha um retângulo dentro do waterfall.*"
            )
            return
        self._baseline = np.asarray(baseline, dtype=float)
        self._baseline_origem = (
            f"seleção · {faixa_freq[0]:.2f}–{faixa_freq[1]:.2f} MHz, "
            f"{janela_tempo[0]:.0f}–{janela_tempo[1]:.0f} s"
        )
        self.baseline_pane.object = (
            f"**Baseline capturada** ({self._baseline_origem}) · "
            f"nível {float(np.nanmedian(self._baseline)):.1f} dB"
        )
        self.chk_baseline.value = True
        self._push_espectro()

    # -- metadados ---------------------------------------------------------

    @staticmethod
    def _metadata_html(path: Path, metadata: dict, problems: list[str]) -> str:
        """Metadados da observação em grade (sem sobreposição de textos)."""
        raw = metadata.get("raw", {})
        validacao = (
            "<span class='ok'>SDHDF válido</span>"
            if not problems
            else "<span class='ruim'>" + "; ".join(problems[:3]) + "</span>"
        )
        modos = metadata.get("modos") or []
        itens = [
            ("Arquivo", path.name),
            ("Operador", metadata.get("operador")),
            ("Antena", metadata.get("antena")),
            ("Fonte RF", metadata.get("fonte")),
            ("Frequência", f"{metadata.get('frequencia_central_mhz')} MHz"),
            ("Modos", " + ".join(str(modo) for modo in modos) or metadata.get("modo_observacao")),
            ("Integração", f"{metadata.get('tempo_integracao_sec')} s"),
            ("Integrações", f"{metadata.get('integracoes')} × {metadata.get('canais')} canais"),
            ("UTC", f"{raw.get('UTC_START')} → {raw.get('UTC_END')}"),
            ("Status", raw.get("OBSERVATION_STATUS")),
            ("Validação", validacao),
        ]
        corpo = "".join(
            f"<dt>{rotulo}</dt><dd>{valor}</dd>"
            for rotulo, valor in itens
            if valor not in (None, "", "None", "N/A")
        )
        return f"<dl class='obs-meta'>{corpo}</dl>"

    # -- layout ------------------------------------------------------------

    def get_layout(self) -> pn.Row:
        """Lista selecionável de observações + análise do arquivo aberto."""
        filtros = pn.Column(
            _titulo("Filtros"),
            self.filtro_texto,
            self.filtro_modo,
            pn.Row(self.btn_atualizar, self.btn_mais, sizing_mode="stretch_width"),
            pn.layout.Divider(margin=(8, 0)),
            _titulo("Metadados da observação"),
            self.painel_metadados,
            pn.layout.Divider(margin=(8, 0)),
            _titulo("Calibração (HOT/COLD)"),
            self.btn_calibracao,
            self.calib_pane,
            css_classes=["science-panel"],
            width=300,
            margin=(0, 0, 0, 0),
        )

        lista = pn.Column(
            _titulo("Observações gravadas", cor="text-emerald-400"),
            self.tabela,
            pn.Row(
                self.selo_selecao,
                self.btn_carregar,
                sizing_mode="stretch_width",
                align="center",
                styles={"gap": "10px"},
            ),
            margin=(0, 0, 0, 0),
        )

        analise = pn.Column(
            _titulo("Waterfall e espectro do arquivo aberto", cor="text-emerald-400"),
            self.grafico_container,
            margin=(0, 0, 0, 0),
            sizing_mode="stretch_width",
        )

        principal = pn.Column(
            lista,
            pn.layout.Divider(margin=(6, 0)),
            analise,
            css_classes=["science-panel"],
            sizing_mode="stretch_width",
        )

        # ``stretch_width`` (como nas abas Planejamento e Mapa): dentro do
        # template do console o ``main`` é um bloco de altura automática e uma
        # Row ``stretch_both`` colapsava a coluna da direita para largura zero,
        # deixando a tabela de observações invisível.
        return pn.Row(
            filtros,
            principal,
            sizing_mode="stretch_width",
            styles={"gap": "12px", "align-items": "flex-start"},
        )
