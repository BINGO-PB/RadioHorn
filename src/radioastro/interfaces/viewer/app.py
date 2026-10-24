import os

import panel as pn

from radioastro.application.live_data import LiveDataHub
from radioastro.interfaces.viewer.controlpanel import ControlPanel
from radioastro.interfaces.viewer.dashboard import Dashboard
from radioastro.interfaces.viewer.design_system import RAW_CSS
from radioastro.interfaces.viewer.historypanel import HistoryPanel
from radioastro.interfaces.viewer.planning_tab import PlanningTab
from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer


def create_app() -> pn.Template:
    """Build the five-tab console around a single live-data hub."""
    pn.extension(
        "holoviews", "tabulator", notifications=True, raw_css=[RAW_CSS], theme="dark"
    )

    template_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(template_dir, "template.html")
    with open(template_path, encoding="utf-8") as handle:
        html_template = handle.read()

    template = pn.Template(html_template)
    hub = LiveDataHub()

    planning_tab = PlanningTab()
    control_panel = ControlPanel(hub=hub)
    dashboard = Dashboard(hub=hub)
    skymap = SkyMapViewer()
    history_panel = HistoryPanel()

    template.add_panel("tab_planning", planning_tab.get_layout())
    template.add_panel("tab_control", control_panel.get_layout())
    template.add_panel("tab_dashboard", dashboard.get_layout())
    template.add_panel("tab_skymap", skymap.get_layout())
    template.add_panel("tab_history", history_panel.get_layout())
    return template


def main() -> None:
    """Entry point of the ``radioastro-viewer`` console script."""
    pn.serve(
        app,
        port=int(os.environ.get("MINIHORN_PORT", "5006")),
        address=os.environ.get("MINIHORN_HOST", "0.0.0.0"),
        show=False,
        title="Minihorn",
    )


app = create_app()

if pn.state.curdoc:
    app.servable()

if __name__ == "__main__":
    main()
