"""Análise offline de observações SDHDF com Datashader."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

import holoviews as hv
import pandas as pd
import panel as pn

from radioastro.domain.shared.paths import get_observations_dir
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

if TYPE_CHECKING:  # h5py/datashader só entram quando há observação para abrir
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider

hv.extension("bokeh", logo=False)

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


class HistoryPanel:
    """Browse and render recorded SDHDF observations."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = (
            Path(data_dir).expanduser() if data_dir else get_observations_dir()
        )
        self._provider: SdhdfProvider | None = None
        self._metadata_cache: dict[tuple[str, float], dict] = {}
        self.visible = 5
        self.arquivo_selecionado: str | None = None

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
            layout="fit_columns",
            stylesheets=[_TABELA_CSS],
            height=250,
            sizing_mode="stretch_width",
        )
        self.btn_mais = pn.widgets.Button(
            name="Carregar mais",
            button_type="light",
            icon="chevron-down",
            sizing_mode="stretch_width",
        )
        self.btn_atualizar = pn.widgets.Button(
            name="Atualizar Lista",
            button_type="default",
            icon="refresh",
            sizing_mode="stretch_width",
        )
        self.btn_carregar = pn.widgets.Button(
            name="Carregar Cachoeira",
            button_type="primary",
            icon="database",
            sizing_mode="stretch_width",
        )
        self.cmap_selector = pn.widgets.Select(
            name="Mapa de Cores",
            options=["inferno", "viridis", "magma", "plasma", "turbo"],
            value="inferno",
        )
        self.painel_metadados = pn.pane.Markdown(
            "*Nenhuma observação carregada.*", sizing_mode="stretch_width"
        )
        self.grafico_container = pn.Column(
            pn.pane.Markdown("*Aguardando seleção de arquivo...*"),
            sizing_mode="stretch_both",
            min_height=500,
        )

        self.btn_atualizar.on_click(self._atualizar_opcoes)
        self.btn_carregar.on_click(self._atualizar_grafico)
        self.cmap_selector.param.watch(self._atualizar_grafico, "value")
        self._syncing = False
        self.filtro_texto.param.watch(self._atualizar_opcoes, "value")
        self.filtro_modo.param.watch(self._atualizar_opcoes, "value")
        self.btn_mais.on_click(self._mostrar_mais)
        self.tabela.on_click(self._on_linha_click)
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
                    datetime.fromisoformat(str(fim))
                    - datetime.fromisoformat(str(inicio))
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
            chave = (str(path), path.stat().st_mtime)
            metadados = self._metadata_cache.get(chave)
            if metadados is None:
                try:
                    metadados = self.provider.metadados(path)
                except Exception:  # gravação em curso ou arquivo corrompido
                    metadados = {}
                self._metadata_cache[chave] = metadados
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
            achou = alvo.apply(
                lambda col: col.str.lower().str.contains(texto, regex=False)
            )
            df = df[achou.any(axis=1)]
        return df

    def _atualizar_opcoes(self, event=None) -> None:
        """Recalcula a lista: filtros, 5 linhas e botão de carregar mais."""
        if getattr(self, "_syncing", False):
            return
        self._df = self._linhas()
        modos = sorted(
            {
                str(modo)
                for modo in self._df.get("Modo", [])
                if str(modo) not in {"", "N/A", "None"}
            }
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

    def _mostrar_mais(self, event=None) -> None:
        """Revela mais cinco observações da lista."""
        self.visible += 5
        self._atualizar_opcoes()

    def _on_linha_click(self, event) -> None:
        """Seleciona a observação clicada na tabela e carrega a cachoeira."""
        row = getattr(event, "row", None)
        if row is None or row >= len(self._visiveis):
            return
        self.arquivo_selecionado = str(self._visiveis.iloc[row]["_path"])
        self._atualizar_grafico()

    # -- rendering ---------------------------------------------------------

    def _atualizar_grafico(self, event=None) -> None:
        import holoviews.operation.datashader as hd

        filepath = self.arquivo_selecionado
        if not filepath:
            self.grafico_container[:] = [
                pn.pane.Markdown("### Nenhuma observação disponível.")
            ]
            return

        self.btn_carregar.loading = True
        self.grafico_container[:] = [pn.indicators.LoadingSpinner(value=True, size=50)]
        try:
            metadata = self.provider.metadados(filepath)
            problems = self.provider.validar(filepath)
            data = self.provider.carregar_lazy(filepath)
            if data.sizes.get("time", 0) == 0:
                raise ValueError("arquivo sem integrações")

            self.painel_metadados.object = self._metadata_markdown(
                Path(filepath), metadata, problems
            )

            image = hv.Image(
                data,
                kdims=["time", "frequency"],
                vdims=["power"],
                rtol=1e-1,
            ).opts(
                xlabel="Tempo desde UTC_START (s)",
                ylabel="Frequência (MHz)",
                title=f"Observação: {Path(filepath).name}",
                hooks=[apply_plot_theme],
            )
            raster = hd.rasterize(image).opts(
                axiswise=True,
                cmap=self.cmap_selector.value,
                colorbar=True,
                tools=["hover"],
                active_tools=["wheel_zoom"],
                responsive=True,
                min_height=400,
                bgcolor="black",
            )
            self.grafico_container[:] = [
                pn.pane.HoloViews(raster, sizing_mode="stretch_both")
            ]
        except Exception as exc:
            self.grafico_container[:] = [
                pn.pane.Markdown(f"**Erro ao processar arquivo:**\n```\n{exc}\n```")
            ]
            self.painel_metadados.object = "*Erro ao carregar metadados.*"
        finally:
            self.btn_carregar.loading = False

    @staticmethod
    def _metadata_markdown(path: Path, metadata: dict, problems: list[str]) -> str:
        raw = metadata.get("raw", {})
        ok_color = PALETTE["sucesso"]
        fail_color = PALETTE["perigo"]
        validation = (
            f"<span style='color:{ok_color}'>SDHDF válido</span>"
            if not problems
            else f"<span style='color:{fail_color}'>"
            + "; ".join(problems[:3])
            + "</span>"
        )
        return (
            "<div style='background-color: rgba(255,255,255,0.03); padding: 10px; "
            "border-radius: 4px; border: 1px solid rgba(255,255,255,0.1);'>"
            f"<p style='margin:2px 0;'><strong>Arquivo:</strong> {path.name}</p>"
            f"<p style='margin:2px 0;'><strong>Operador:</strong> {metadata.get('operador')}</p>"
            f"<p style='margin:2px 0;'><strong>Antena:</strong> {metadata.get('antena')}</p>"
            f"<p style='margin:2px 0;'><strong>Frequência:</strong> "
            f"{metadata.get('frequencia_central_mhz')} MHz</p>"
            f"<p style='margin:2px 0;'><strong>Modo:</strong> {metadata.get('modo_observacao')}</p>"
            f"<p style='margin:2px 0;'><strong>Integração:</strong> "
            f"{metadata.get('tempo_integracao_sec')} s</p>"
            f"<p style='margin:2px 0;'><strong>Integrações:</strong> "
            f"{metadata.get('integracoes')} × {metadata.get('canais')} canais</p>"
            f"<p style='margin:2px 0;'><strong>UTC:</strong> {raw.get('UTC_START')} → "
            f"{raw.get('UTC_END')}</p>"
            f"<p style='margin:2px 0;'><strong>Status:</strong> {raw.get('OBSERVATION_STATUS')} · "
            f"{validation}</p>"
            "</div>"
        )

    def get_layout(self) -> pn.FlexBox:
        """Lista selecionável de observações + análise da cachoeira."""
        sidebar = pn.Column(
            pn.pane.HTML(
                "<h3 class='font-display text-slate-200 font-bold tracking-widest "
                "uppercase text-sm mb-4 border-b border-white/10 pb-2'>Explorador de Arquivos</h3>",
                margin=(0, 0, 10, 0),
            ),
            self.filtro_texto,
            self.filtro_modo,
            self.btn_atualizar,
            self.btn_mais,
            self.cmap_selector,
            self.btn_carregar,
            pn.pane.HTML(
                "<h3 class='font-display text-slate-200 font-bold tracking-widest "
                "uppercase text-sm mt-4 mb-2 border-b border-white/10 pb-2'>Metadados</h3>",
                margin=(10, 0, 5, 0),
            ),
            self.painel_metadados,
            css_classes=["science-panel"],
            width=320,
        )

        main = pn.Column(
            pn.pane.HTML(
                "<h3 class='font-display text-emerald-400 font-bold tracking-widest "
                "uppercase text-sm mb-2 border-b border-emerald-500/30 pb-2'>Observações Gravadas</h3>",
                margin=(0, 0, 8, 0),
            ),
            self.tabela,
            pn.pane.HTML(
                "<h3 class='font-display text-emerald-400 font-bold tracking-widest "
                "uppercase text-sm mt-4 mb-2 border-b border-emerald-500/30 pb-2'>"
                "Análise Offline (SDHDF + Datashader)</h3>",
                margin=(0, 0, 8, 0),
            ),
            self.grafico_container,
            css_classes=["science-panel"],
            sizing_mode="stretch_both",
            scroll=True,
        )

        return pn.FlexBox(
            sidebar,
            main,
            flex_direction="row",
            flex_wrap="wrap",
            align_items="start",
            sizing_mode="stretch_both",
        )
