import os
import glob
import panel as pn
import holoviews as hv
from pathlib import Path
import dask.array as da
import h5py
import holoviews.operation.datashader as hd
import xarray as xr
from radioastro.infrastructure.adapters.hdf5_provider import HDF5Provider

# Inicializa o HoloViews com o backend Bokeh
hv.extension('bokeh', logo=False)

class HistoryPanel:
    def __init__(self, data_dir=None):
        if data_dir is None:
            # .resolve().parents[3] sobe 4 níveis na árvore de pastas para chegar na raiz do repositório
            raiz_do_repo = Path(__file__).resolve().parents[4] 
            
            # Ajusta o número de parents se necessário para bater na pasta raiz onde fica a pasta 'observacoes'
            # Se 'observacoes' estiver na raiz do projeto, so fazer:
            self.data_dir = raiz_do_repo / "observacoes"
        else:
            self.data_dir = Path(data_dir).expanduser()
        
        # --- 1. Controles da Interface ---
        self.file_selector = pn.widgets.Select(
            name="Selecione a Observação (.h5)", 
            options=self._listar_arquivos(),
            sizing_mode="stretch_width"
        )

        self.btn_atualizar = pn.widgets.Button(
            name="Atualizar Lista", 
            button_type="default",
            icon="refresh",
            sizing_mode="stretch_width"
        )
        self.btn_atualizar.on_click(self._atualizar_opcoes)
        
        self.btn_carregar = pn.widgets.Button(
            name="Carregar Cachoeira", 
            button_type="primary",
            icon="database",
            sizing_mode="stretch_width"
        )
        
        self.cmap_selector = pn.widgets.Select(
            name="Mapa de Cores",
            options=["viridis", "inferno", "magma", "plasma", "turbo"],
            value="inferno"
        )

        # --- 2. Painel de Metadados ---
        # Criado o widget Markdown para exibir os metadados extraídos do arquivo HDF5
        self.painel_metadados_markdown = pn.pane.Markdown(
            "*Nenhuma observação carregada.*",
            sizing_mode="stretch_width"
        )

        # Onde o gráfico será injetado
        self.grafico_container = pn.Column(
            pn.pane.Markdown("*Aguardando seleção de arquivo...*"), 
            sizing_mode="stretch_both", 
            min_height=500
        )
        
        # Conecta o botão à função de renderização
        self.btn_carregar.on_click(self._atualizar_grafico)

    def _listar_arquivos(self) -> list:
        """Busca arquivos .h5 no diretório especificado de forma robusta."""
        caminho_busca = Path(self.data_dir).expanduser()
        
        if not caminho_busca.exists():
            return [f"Diretório não encontrado: {caminho_busca}"]
        
        arquivos = list(Path(self.data_dir).expanduser().glob("*.h5"))
        arquivos.sort(reverse=True)
        
        return [str(arq) for arq in arquivos] if arquivos else ["Nenhum arquivo encontrado..."]

    def _atualizar_opcoes(self, event=None):
        """Lê a pasta novamente e atualiza o menu suspenso."""
        arquivos_atualizados = self._listar_arquivos()
        self.file_selector.options = arquivos_atualizados
        
        if arquivos_atualizados and not arquivos_atualizados[0].startswith("Nenhum") and not arquivos_atualizados[0].startswith("Diretório"):
            self.file_selector.value = arquivos_atualizados[0]

    def _carregar_dados_lazy(self, filepath: str) -> xr.DataArray:
        """Carrega os dados via Xarray usando Dask (Lazy Load) através do HDF5Provider."""
        provider = HDF5Provider()
        return provider.carregar_lazy(filepath)

    def _atualizar_grafico(self, event=None):
        """Callback que lê o arquivo, extrai metadados e monta o pipeline do Datashader."""
        filepath = self.file_selector.value
        
        if not filepath or filepath.startswith("Nenhum") or filepath.startswith("Diretório"):
            self.grafico_container[:] = [pn.pane.Markdown("### Arquivo inválido ou não encontrado.")]
            self.painel_metadados_markdown.object = "*Arquivo inválido.*"
            return

        # Indicador de carregamento
        self.btn_carregar.loading = True
        self.grafico_container[:] = [pn.indicators.LoadingSpinner(value=True, size=50)]
        
        try:
            # Carrega o DataArray lazy
            da = self._carregar_dados_lazy(filepath)
            
            # --- EXTRAÇÃO E EXIBIÇÃO DE METADADOS ---
            # O Xarray traz os atributos globais do HDF5 diretamente no dicionário .attrs
            metadados = da.attrs
            
            markdown_texto = f"""
                <div style="background-color: rgba(255,255,255,0.03); padding: 10px; border-radius: 4px; border: 1px solid rgba(255,255,255,0.1);">
                <p style="margin: 2px 0;"><strong>Operador:</strong> {metadados.get('operador', 'Não informado')}</p>
                <p style="margin: 2px 0;"><strong>Antena:</strong> {metadados.get('antena', 'Não informada')}</p>
                <p style="margin: 2px 0;"><strong>Frequência:</strong> {metadados.get('frequencia_central_mhz', 'N/A')} MHz</p>
                <p style="margin: 2px 0;"><strong>Modo:</strong> {metadados.get('modo_observacao', 'N/A')}</p>
                <p style="margin: 2px 0;"><strong>Integração:</strong> {metadados.get('tempo_integracao_sec', 'N/A')} s</p>
                </div>
                """
            self.painel_metadados_markdown.object = markdown_texto
            # ----------------------------------------
            
            # Cria o objeto HoloViews Image base
            img = hv.Image(
                da, 
                kdims=["time", "frequency"], 
                vdims=["amplitude"]
            ).opts(
                xlabel="Tempo (s)", 
                ylabel="Frequência (MHz)",
                title=f"Observação: {os.path.basename(filepath)}"
            )
            
            # Aplica o Datashader (rasterize)
            rasterizado = hd.rasterize(img).opts(
                cmap=self.cmap_selector.value,
                colorbar=True,
                tools=['hover'],
                active_tools=['wheel_zoom'],
                responsive=True,
                min_height=400,
                bgcolor="black"
            )
            
            # Atualiza a tela (Injeta o HoloViews Pane dentro da Coluna)
            self.grafico_container[:] = [pn.pane.HoloViews(rasterizado, sizing_mode="stretch_both")]
            
        except Exception as e:
            self.grafico_container[:] = [pn.pane.Markdown(f"**Erro ao processar arquivo:**\n```python\n{e}\n```")]
            self.painel_metadados_markdown.object = "*Erro ao carregar metadados.*"
        finally:
            self.btn_carregar.loading = False

    def get_layout(self) -> pn.FlexBox:
        """Monta o layout da interface usando o seu design system."""

        # Adicionado o cabeçalho "Metadados" e o widget markdown dentro do sidebar
        sidebar = pn.Column(
            pn.pane.HTML("<h3 class='font-display text-slate-200 font-bold tracking-widest uppercase text-sm mb-4 border-b border-white/10 pb-2'>Explorador de Arquivos</h3>", margin=(0,0,10,0)),
            self.file_selector,
            self.btn_atualizar,
            self.cmap_selector,
            self.btn_carregar,
            pn.pane.HTML("<h3 class='font-display text-slate-200 font-bold tracking-widest uppercase text-sm mt-4 mb-2 border-b border-white/10 pb-2'>Metadados do Arquivo</h3>", margin=(10,0,5,0)),
            self.painel_metadados_markdown,
            css_classes=["science-panel"],
            width=320
        )
        
        main_content = pn.Column(
            pn.pane.HTML("<h3 class='font-display text-emerald-400 font-bold tracking-widest uppercase text-sm mb-4 border-b border-emerald-500/30 pb-2'>Análise Offline (Datashader)</h3>", margin=(0,0,10,0)),
            self.grafico_container, 
            css_classes=["science-panel"],
            sizing_mode="stretch_both"
        )

        return pn.FlexBox(
            sidebar, main_content, 
            flex_direction="row", 
            flex_wrap="wrap", 
            align_items="start", 
            sizing_mode="stretch_both"
        )