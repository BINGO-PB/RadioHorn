"""Aba Console: diagnóstico, captura de logs (rfstream/bingo_sdhdf) e telemetria."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import panel as pn
from bokeh.document import Document

from radioastro.interfaces.viewer.console_tab import ConsoleTab
from radioastro.interfaces.viewer.controlpanel import ControlPanel


class _ControladorStub:
    """Controlador rfstream mínimo: só o que a telemetria consome."""

    def __init__(self, amostras: list[int]) -> None:
        self._amostras = list(amostras)

    def close(self) -> None:
        """Mesmo contrato do controlador real (o painel fecha ao sair)."""

    def status(self) -> dict:
        atual = self._amostras.pop(0) if len(self._amostras) > 1 else self._amostras[0]
        return {
            "state": "streaming",
            "source": "fake",
            "streaming": True,
            "center_frequency_mhz": 1420.4,
            "sample_rate_mhz": 2.4,
            "gain": 40,
            "samples_received": atual,
            "lost_packets": 0,
            "overflows": 2,
            "recovered": 2,
            "error": None,
        }


def test_console_renderiza_sem_sessao():
    """A aba precisa montar (e desenhar) mesmo sem controlador."""
    console = ConsoleTab(control=None)
    try:
        root = pn.panel(console.get_layout()).get_root(Document())
        assert root is not None
        assert "sem controlador" in console.aquisicao_pane.object
    finally:
        console.close()


def test_metadados_em_vigor_vem_do_painel(settings_file: Path):
    """O cartão de metadados reflete o que está configurado no Controle SDR."""
    control = ControlPanel(settings_path=settings_file)
    console = ConsoleTab(control=control)
    try:
        control.operator_input.value = "Fulana de Tal"
        control.fft_select.value = 8192
        console._atualizar()

        html = console.metadados_pane.object
        assert "Fulana de Tal" in html
        assert "8192" in html
        assert control.selected_target() in html
    finally:
        console.close()
        control.close()


def test_log_captura_rfstream_e_sdhdf():
    """As duas origens aparecem no log, com filtro por origem."""
    console = ConsoleTab(control=None)
    try:
        logging.getLogger("rfstream.discovery").warning("sonda perdida no host X")
        logging.getLogger("radioastro.sdhdf").info("bloco SDHDF gravado")
        # sem sessão não há o timer de 1 s: o redesenho é explícito
        console._redesenhar_log()

        console.origem_select.value = "Tudo"
        log = console.log_pane.object
        assert "sonda perdida no host X" in log
        assert "bloco SDHDF gravado" in log

        # a gravação é do adaptador do Minihorn, não do bingo_sdhdf
        console.origem_select.value = "sdhdf"
        log = console.log_pane.object
        assert "bloco SDHDF gravado" in log
        assert "sonda perdida no host X" not in log

        # o log do próprio bingo_sdhdf também cai na origem "sdhdf"
        logging.getLogger("bingo_sdhdf.application").info("factory abriu o arquivo")
        console._redesenhar_log()
        assert "factory abriu o arquivo" in console.log_pane.object
    finally:
        console.origem_select.value = "Tudo"
        console.close()


def test_cartao_de_gravacao_sdhdf(settings_file: Path, tmp_path: Path):
    """O console mostra o arquivo SDHDF em gravação (nome, integrações, modo)."""
    control = ControlPanel(settings_path=settings_file)
    arquivo = tmp_path / "obs_teste.hdf"
    arquivo.write_bytes(b"0" * 2048)

    class _Gravador:
        path = arquivo
        rows_written = 120
        channels = 4096
        center_frequency_hz = 1420.4e6
        sample_rate_hz = 2.4e6
        metadata = {"modo_observacao": "HOT"}  # noqa: RUF012
        compression = "gzip"
        utc_start = None

    control._recorder = _Gravador()  # type: ignore[assignment]
    console = ConsoleTab(control=control)
    try:
        console._atualizar()

        html = console.sdhdf_pane.object
        assert "obs_teste.hdf" in html
        assert "120" in html
        assert "HOT" in html
        assert "Em gravação" in html
        assert "MB" in html  # tamanho do arquivo
    finally:
        console.close()
        control._recorder = None
        control.close()


def test_log_respeita_o_nivel_minimo():
    """Linhas abaixo do nível escolhido não são exibidas (e DEBUG é liberado)."""
    console = ConsoleTab(control=None)
    logger = logging.getLogger("radioastro.teste")
    try:
        logger.error("falha visível 4711")

        console.nivel_select.value = "INFO"
        console._redesenhar_log()
        assert "falha visível 4711" in console.log_pane.object

        # DEBUG só chega ao buffer depois de liberar o nível das bibliotecas
        console.nivel_select.value = "DEBUG"
        logger.debug("detalhe invisível 4711")
        console._redesenhar_log()
        assert "detalhe invisível 4711" in console.log_pane.object

        # e volta a ser filtrado quando o nível sobe de novo
        console.nivel_select.value = "WARNING"
        console._redesenhar_log()
        assert "detalhe invisível 4711" not in console.log_pane.object
        assert "falha visível 4711" in console.log_pane.object
    finally:
        console.nivel_select.value = "INFO"
        console.close()


def test_botao_limpar_esvazia_o_log():
    console = ConsoleTab(control=None)
    try:
        logging.getLogger("radioastro.teste").warning("linha que será apagada 5150")
        console._redesenhar_log()
        assert "linha que será apagada 5150" in console.log_pane.object

        console._limpar()

        assert "linha que será apagada 5150" not in console.log_pane.object
        assert "sem linhas" in console.log_pane.object
    finally:
        console.close()


def test_telemetria_acompanha_as_amostras(settings_file: Path):
    """Duas leituras de ``samples_received`` viram uma taxa em MS/s."""
    control = ControlPanel(settings_path=settings_file)
    control.controller = _ControladorStub([0, 5_000_000])  # type: ignore[assignment]
    console = ConsoleTab(control=control)
    try:
        console._tick()
        console._tick()

        assert console._taxas, "nenhuma amostra de telemetria coletada"
        assert all(taxa >= 0 for taxa in console._taxas)
        assert console.pipe_telemetria.data is not None
        tempos, taxas = console.pipe_telemetria.data
        assert np.asarray(tempos).size == np.asarray(taxas).size
        assert "MS/s" in console.telemetria_pane.object
    finally:
        console.close()
        control.close()


def test_overflow_aparece_no_cartao_de_aquisicao(settings_file: Path):
    """Overflows e retomadas ficam visíveis (sem derrubar a medida)."""
    control = ControlPanel(settings_path=settings_file)
    control.controller = _ControladorStub([1_000_000])  # type: ignore[assignment]
    console = ConsoleTab(control=control)
    try:
        console._atualizar()

        html = console.aquisicao_pane.object
        assert "Overflows" in html
        assert "retomadas: 2" in html
        assert "streaming" in html
    finally:
        console.close()
        control.close()
