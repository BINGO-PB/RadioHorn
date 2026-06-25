"""Aplicação principal do visualizador Panel."""

from __future__ import annotations

import panel as pn
from radioastro.interfaces.viewer.planning_tab import PlanningTab
from radioastro.interfaces.viewer.controlpanel import ControlPanel
from radioastro.interfaces.viewer.dashboard import Dashboard
from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer
from radioastro.interfaces.viewer.design_system import RAW_CSS

def create_app() -> pn.template.FastListTemplate:
    pn.extension(notifications=True, raw_css=[RAW_CSS])
    
    planning_tab  = PlanningTab()
    control_panel = ControlPanel()
    dashboard     = Dashboard()
    skymap        = SkyMapViewer()
    
    tabs = pn.Tabs(
        ("Planejamento de Observação", planning_tab.get_layout()),
        ("Controle de Observação",     control_panel.get_layout()),
        ("Gráficos em Tempo Real",      dashboard.get_layout()),
        ("Mapa de Apontamento",        skymap.get_layout()),
        dynamic=True
    )
    
    template = pn.template.FastListTemplate(
        title="RadioHorn Suite",
        header_background="#0f172a",
        header_color="#f8fafc",
        main=[tabs],
        accent_base_color="#06b6d4",
        theme="dark",
        theme_toggle=False
    )
    
    return template

app = create_app()

if pn.state.curdoc:
    app.servable()
elif __name__ == "__main__":
    app.show(port=5006)