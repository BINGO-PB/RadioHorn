import base64
import os
import sys
from pathlib import Path

import panel as pn

from radioastro.application.live_data import LiveDataHub
from radioastro.domain.shared.paths import get_project_root
from radioastro.interfaces.viewer.console_tab import ConsoleTab
from radioastro.interfaces.viewer.controlpanel import ControlPanel
from radioastro.interfaces.viewer.design_system import RAW_CSS
from radioastro.interfaces.viewer.historypanel import HistoryPanel
from radioastro.interfaces.viewer.planning_tab import PlanningTab
from radioastro.interfaces.viewer.service import clear_pid, stop_service, write_pid
from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer


class _ConsoleTemplate(pn.Template):
    """Template que evita o ``repr`` completo do console a cada aba.

    ``Template.add_panel`` re-serializa o template inteiro em string em cada
    chamada (~0,16 s por aba, cinco abas por sessão). Como este HTML embute as
    abas via ``embed(roots.*)``, esse texto nunca chega ao navegador.
    """

    def add_panel(self, name, panel, tags=None):
        items = getattr(self, "_render_items", None)
        if items is None:  # API interna do Panel mudou: usa o caminho oficial
            return super().add_panel(name, panel, tags or [])
        if name in items:
            raise ValueError(f"The name {name} has already been used for another panel.")
        items[name] = (pn.panel(panel), tags or [])


LOGO_FILENAME = "logo_bingo_01.png"


def logo_data_uri() -> str:
    """Logo BINGO embutido como data URI (vazio se o arquivo não existir).

    O cabeçalho do template.html usa ``{{ logo_uri }}``; quando vazio ele cai
    para a marca vetorial interna, então o console nunca fica sem identidade.
    """
    candidates = [
        Path(__file__).parent / "assets" / LOGO_FILENAME,
        get_project_root() / "content" / "00_assets" / "images" / LOGO_FILENAME,
    ]
    for path in candidates:
        if path.is_file():
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            return f"data:image/png;base64,{encoded}"
    return ""


def _deferred(layout: pn.viewable.Viewable, label: str) -> pn.Column:
    """Deixa a aba leve até o cliente carregar, montando os gráficos depois.

    Cada aba com HoloViews custa ~0,5 s de modelo Bokeh por sessão; adiar as
    abas não visíveis faz a primeira pintura sair na hora e transfere esse
    custo para o instante seguinte ao carregamento da página.
    """
    slot = pn.Column(
        pn.pane.Markdown(f"*Carregando {label}…*", margin=(24, 8)),
        sizing_mode="stretch_width",
    )
    montado = False

    def mount() -> None:
        nonlocal montado
        if montado:
            return
        montado = True
        slot[0] = layout

    curdoc = pn.state.curdoc
    if curdoc is None:
        # Sem sessão (testes/notebook): monta na hora.
        mount()
    else:
        # ``pn.serve(fábrica)`` chama ``create_app`` com a sessão já conectada,
        # então um callback registrado em ``pn.state.onload`` nunca dispara e a
        # aba ficava presa em "Carregando…". O próximo tick do documento é
        # garantido; o ``onload`` fica como reforço (o guard evita montar 2x).
        curdoc.add_next_tick_callback(mount)
        pn.state.onload(mount)
    return slot


def create_app() -> pn.Template:
    """Build the five-tab console around a single live-data hub."""
    pn.extension("holoviews", "tabulator", notifications=True, raw_css=[RAW_CSS], theme="dark")

    template_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(template_dir, "template.html")
    with open(template_path, encoding="utf-8") as handle:
        html_template = handle.read()

    template = _ConsoleTemplate(html_template)
    template.add_variable("logo_uri", logo_data_uri())
    hub = LiveDataHub()

    planning_tab = PlanningTab()
    control_panel = ControlPanel(hub=hub)
    skymap = SkyMapViewer()
    history_panel = HistoryPanel()
    console_tab = ConsoleTab(control=control_panel)

    # Carregar uma configuração da suíte (ex.: ``expotec_2026``) atualiza a
    # posição e a janela do evento no Planejamento e na carta celeste — sem
    # isso as três abas discordavam até reiniciar o console.
    def _aplicar_config_nas_abas(settings: dict) -> None:
        planning_tab.aplicar_settings(settings)
        skymap.aplicar_settings(settings)

    control_panel.add_settings_listener(_aplicar_config_nas_abas)

    template.add_panel("tab_planning", planning_tab.get_layout())
    template.add_panel("tab_control", _deferred(control_panel.get_layout(), "painel de controle"))
    # Aba Tempo Real: só waterfall, espectro integrado e os comandos ligados a
    # eles (calibração, clipping, baseline, marcas de frequência).
    template.add_panel("tab_realtime", _deferred(control_panel.get_realtime_layout(), "tempo real"))
    template.add_panel("tab_skymap", _deferred(skymap.get_layout(), "mapa celeste"))
    template.add_panel("tab_history", _deferred(history_panel.get_layout(), "histórico"))
    template.add_panel("tab_console", _deferred(console_tab.get_layout(), "console"))
    return template


def main() -> None:
    """Entry point of the ``radioastro-viewer`` console script.

    Também atende ``radioastro-viewer --stop``: sem a flag o processo sobe o
    servidor Panel; com ela encerra o serviço que já estiver no ar (o mesmo que
    ``radioastro-stop`` faz) e sai.
    """
    argumentos = sys.argv[1:]
    if "--stop" in argumentos:
        encerrou, mensagem = stop_service()
        print(mensagem)
        raise SystemExit(0 if encerrou else 1)

    # ``create_app`` é passada como fábrica: o Panel monta um template por
    # sessão, o que dá a cada cliente seu próprio ``curdoc``. É o que permite
    # adiar as abas pesadas e disparar a descoberta de hardware no carregamento.
    write_pid()
    try:
        pn.serve(
            create_app,
            port=int(os.environ.get("MINIHORN_PORT", "5006")),
            address=os.environ.get("MINIHORN_HOST", "0.0.0.0"),
            show=False,
            title="Minihorn",
        )
    finally:
        clear_pid()


app = create_app()

if pn.state.curdoc:
    app.servable()

if __name__ == "__main__":
    main()
