"""Montagem do console: abas pesadas só renderizam depois do cliente carregar."""

from __future__ import annotations

import re
from pathlib import Path

import panel as pn
import pytest
from bokeh.document import Document
from panel.io.state import set_curdoc

from radioastro.interfaces.viewer import app as app_module


class _SessionContext:
    """Contexto mínimo para o Panel tratar a doc como sessão de verdade."""

    id = "test-session"

    def __init__(self, doc: Document) -> None:
        self.document = doc

    def __getattr__(self, name):  # pragma: no cover - só completa a interface
        return lambda *args, **kwargs: None


def _session_document() -> Document:
    doc = Document()
    if not hasattr(doc, "_session_context"):
        pytest.skip("API interna do Bokeh mudou: sem session_context simulado")
    doc._session_context = lambda: _SessionContext(doc)  # type: ignore[attr-defined]
    return doc


def test_deferred_mounts_immediately_without_session():
    """Fora de uma sessão (testes, scripts) a aba entra na hora."""
    layout = pn.pane.Markdown("conteúdo real")

    slot = app_module._deferred(layout, "teste")

    assert slot[0] is layout


def test_non_default_tabs_wait_for_client_load():
    """As abas com gráficos são montadas só no onload da sessão.

    São cinco abas adiadas (painel de controle, tempo real, mapa celeste,
    observações e console). Além delas, o carregamento da sessão também é usado
    para disparar a descoberta de hardware do rfstream.
    """
    doc = _session_document()

    with set_curdoc(doc):
        app_module.create_app()
        queued = list(pn.state._onload.get(doc, []))

    assert len(queued) == 6

    for callback, _threaded in queued:
        callback()

    assert all(callable(cb) for cb, _ in queued)


def test_plots_do_not_share_axis_ranges(settings_file):
    """Nenhum gráfico do console pode compartilhar ranges com outro.

    O HoloViews liga os eixos de plots cujas dimensões têm o mesmo *label*;
    no console isso fazia o espectro integrado herdar a escala de outro
    gráfico e aparecer vazio. O antídoto é ``axiswise=True`` em cada plot.
    """
    from bokeh.models import Plot

    from radioastro.application.live_data import LiveDataHub
    from radioastro.interfaces.viewer.controlpanel import ControlPanel
    from radioastro.interfaces.viewer.planning_tab import PlanningTab
    from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer

    hub = LiveDataHub()
    control = ControlPanel(hub=hub, settings_path=settings_file)
    planning = PlanningTab()
    skymap = SkyMapViewer()
    try:
        root = pn.panel(
            pn.Column(
                # Os gráficos vivos ficam na aba Tempo Real desde a
                # separação entre Painel de Controle e Tempo Real.
                control.get_layout(),
                control.get_realtime_layout(),
                planning.get_layout(),
                skymap.get_layout(),
            )
        ).get_root(Document())

        plots: list[Plot] = []

        def collect(model) -> None:
            if isinstance(model, Plot):
                plots.append(model)
            for attr in ("children", "objects", "center"):
                children = getattr(model, attr, None)
                if isinstance(children, list):
                    for child in children:
                        collect(child)

        collect(root)

        assert len(plots) >= 5
        pairs = [(plot.x_range.id, plot.y_range.id) for plot in plots]
        assert len(set(pairs)) == len(pairs), "plots compartilhando eixos"
    finally:
        control.close()


def test_header_usa_o_logo_bingo():
    """O cabeçalho embute o logo BINGO como data URI (sem depender de rota)."""
    uri = app_module.logo_data_uri()

    assert uri.startswith("data:image/png;base64,")
    assert len(uri) > 1000

    html = (Path(app_module.__file__).parent / "template.html").read_text(encoding="utf-8")
    assert 'src="{{ logo_uri }}"' in html
    assert 'alt="BINGO"' in html


def test_template_embeda_apenas_roots_existentes():
    """Todo ``embed(roots.*)`` do template precisa de um ``add_panel``.

    Foi assim que a aba "Tempo Real" desabilitada quebrou a página com erro
    500: o ``embed`` continuava presente (mesmo dentro de comentário HTML, que
    o Jinja avalia) e o Bokeh não achava o root.
    """
    html = (Path(app_module.__file__).parent / "template.html").read_text(encoding="utf-8")
    # comentários Jinja não são avaliados pelo Panel: ignorá-los aqui também
    sem_comentarios = re.sub(r"\{#.*?#\}", "", html, flags=re.DOTALL)
    embutidos = set(re.findall(r"embed\(roots\.(\w+)\)", sem_comentarios))
    registrados = set(app_module.create_app()._render_items)

    assert embutidos
    assert embutidos <= registrados, f"roots ausentes: {embutidos - registrados}"
    assert "tab_dashboard" not in embutidos
    assert "tab_realtime" in embutidos
