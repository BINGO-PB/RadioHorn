"""Aplicação principal do visualizador Panel."""

from __future__ import annotations

import panel as pn
from radioastro.interfaces.viewer.planning_tab import PlanningTab

def create_app() -> pn.template.FastListTemplate:
    # Habilitar extensões e notificações globais do Panel
    pn.extension(notifications=True)
    
    planning_tab = PlanningTab()
    
    # Abas da suíte - no futuro, seu colega pode adicionar as outras abas aqui
    tabs = pn.Tabs(
        ("📅 Planejamento de Observação", planning_tab.get_layout()),
        # As outras abas (Observação, Real Time, Visualização) serão acopladas aqui futuramente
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
