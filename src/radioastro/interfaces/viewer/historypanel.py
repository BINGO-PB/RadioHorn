"""Análise offline de observações SDHDF com Datashader."""

from __future__ import annotations

from pathlib import Path

import holoviews as hv
import holoviews.operation.datashader as hd
import panel as pn

from radioastro.domain.shared.paths import get_observations_dir
from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

hv.extension("bokeh", logo=False)


class HistoryPanel:
    """Browse and render recorded SDHDF observations."""

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = Path(data_dir).expanduser() if data_dir else get_observations_dir()
        self.provider = SdhdfProvider()

        self.file_selector = pn.widgets.Select(
            name="Selecione a Observação (.hdf)",
            options=self._listar_arquivos(),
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

    # -- file list ---------------------------------------------------------

    def _listar_arquivos(self) -> list[str]:
        arquivos = self.provider.listar_arquivos(self.data_dir)
        if not arquivos:
            return [f"Nenhum arquivo em {self.data_dir}"]
        return [str(path) for path in arquivos]

    def _atualizar_opcoes(self, event=None) -> None:
        options = self._listar_arquivos()
        self.file_selector.options = options
        if options and not options[0].startswith("Nenhum"):
            self.file_selector.value = options[0]

    # -- rendering ---------------------------------------------------------

    def _atualizar_grafico(self, event=None) -> None:
        filepath = self.file_selector.value
        if not filepath or filepath.startswith("Nenhum"):
            self.grafico_container[:] = [pn.pane.Markdown("### Nenhuma observação disponível.")]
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
                cmap=self.cmap_selector.value,
                colorbar=True,
                tools=["hover"],
                active_tools=["wheel_zoom"],
                responsive=True,
                min_height=400,
                bgcolor="black",
            )
            self.grafico_container[:] = [pn.pane.HoloViews(raster, sizing_mode="stretch_both")]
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
        sidebar = pn.Column(
            pn.pane.HTML(
                "<h3 class='font-display text-slate-200 font-bold tracking-widest "
                "uppercase text-sm mb-4 border-b border-white/10 pb-2'>Explorador de Arquivos</h3>",
                margin=(0, 0, 10, 0),
            ),
            self.file_selector,
            self.btn_atualizar,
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
                "uppercase text-sm mb-4 border-b border-emerald-500/30 pb-2'>Análise Offline (SDHDF + Datashader)</h3>",
                margin=(0, 0, 10, 0),
            ),
            self.grafico_container,
            css_classes=["science-panel"],
            sizing_mode="stretch_both",
        )

        return pn.FlexBox(
            sidebar,
            main,
            flex_direction="row",
            flex_wrap="wrap",
            align_items="start",
            sizing_mode="stretch_both",
        )
