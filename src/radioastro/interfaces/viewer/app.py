"""Aplicação principal do visualizador Panel."""

from __future__ import annotations

import panel as pn
from radioastro.interfaces.viewer.planning_tab import PlanningTab
from radioastro.interfaces.viewer.controlpanel import ControlPanel

def create_app() -> pn.template.FastListTemplate:
    pn.extension(notifications=True)
    
    planning_tab  = PlanningTab()
    control_panel = ControlPanel()
    
    tabs = pn.Tabs(
        ("📅 Planejamento de Observação", planning_tab.get_layout()),
        ("🖥️ Controle de Observação",     control_panel.get_layout()),
        dynamic=True
    )
    
    template = pn.template.FastListTemplate(
        title="RadioHorn Suite",
        header_background="#2c3e50",
        header_color="white",
        main=[tabs],
        accent_base_color="#00a8cc",
    )
    
    return template

app = create_app()

if pn.state.curdoc:
    app.servable()
elif __name__ == "__main__":
    app.show(port=5006)