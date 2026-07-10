import os
import panel as pn
from radioastro.interfaces.viewer.planning_tab import PlanningTab
from radioastro.interfaces.viewer.controlpanel import ControlPanel
from radioastro.interfaces.viewer.dashboard import Dashboard
from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer
from radioastro.interfaces.viewer.historypanel import HistoryPanel  # Nova importação
from radioastro.interfaces.viewer.design_system import RAW_CSS

def create_app() -> pn.Template:
    # Adicionada a extensão 'holoviews' aqui para garantir que os gráficos funcionem
    pn.extension('holoviews', notifications=True, raw_css=[RAW_CSS], theme='dark')
    pn.extension('tabulator', notifications=True)
    # Carregar o arquivo de template HTML
    template_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(template_dir, "template.html")
    with open(template_path, "r", encoding="utf-8") as f:
        html_template = f.read()
        
    template = pn.Template(html_template)
    
    planning_tab  = PlanningTab()
    control_panel = ControlPanel()
    dashboard     = Dashboard()
    skymap        = SkyMapViewer()
    history_panel = HistoryPanel()  # Instancia a nova aba
    
    # Mapear abas individuais para as variáveis no Jinja2
    template.add_panel("tab_planning", planning_tab.get_layout())
    template.add_panel("tab_control", control_panel.get_layout())
    template.add_panel("tab_dashboard", dashboard.get_layout())
    template.add_panel("tab_skymap", skymap.get_layout())
    template.add_panel("tab_history", history_panel.get_layout())  # Mapeia para o HTML
    
    return template

app = create_app()

if pn.state.curdoc:
    app.servable()
elif __name__ == "__main__":
    app.show(port=5006)