"""Aba Console: diagnóstico do serviço, telemetria e logs ao vivo.

Reúne o que antes só existia no terminal: informações do sistema, estado da
aquisição, os metadados em vigor, telemetria (amostras processadas por segundo,
perdas e overflows) e o log do próprio console junto com o de ``rfstream`` e o
de ``bingo_sdhdf``.

O log é capturado por um ``logging.Handler`` em memória (anel limitado), então a
aba funciona mesmo quando o console foi iniciado por um serviço sem terminal
visível — e nunca cresce sem limite.
"""

from __future__ import annotations

import logging
import os
import platform
import sys
import time
from collections import deque
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import TYPE_CHECKING, Any

import holoviews as hv
import numpy as np
import panel as pn
from holoviews.streams import Pipe

from radioastro.domain.shared.paths import get_data_dir
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

if TYPE_CHECKING:  # evita importar o painel ao vivo fora da sessão
    from radioastro.interfaces.viewer.controlpanel import ControlPanel

hv.extension("bokeh", logo=False)

_LOG_CAPACITY = 600
"""Linhas de log mantidas em memória (anel)."""

_TELEMETRIA_CAPACITY = 600
"""Amostras de telemetria mantidas no gráfico."""

_TELEMETRIA_PERIOD_MS = 1000
"""Intervalo de coleta da telemetria."""

_CONSOLE_KDIMS = [hv.Dimension("tempo_console_s", label="Tempo (s)")]
_CONSOLE_VDIMS = [hv.Dimension("taxa_console_ms_s", label="Amostras (MS/s)")]
_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
_ORIGENS = ("Tudo", "rfstream", "sdhdf", "radioastro")
# A gravação SDHDF é feita pelo adaptador do Minihorn (``radioastro.sdhdf``),
# não pelo ``bingo_sdhdf`` — que só fornece o ``factory``. O filtro aceita os
# dois prefixos para não esconder log de nenhuma das camadas.
_PREFIXOS_DE_ORIGEM = {
    "rfstream": ("rfstream",),
    "sdhdf": ("radioastro.sdhdf", "bingo_sdhdf"),
    "radioastro": ("radioastro",),
}
_LOGGERS_CAPTURADOS = ("rfstream", "bingo_sdhdf", "radioastro", "radioastro.sdhdf")
"""Bibliotecas cujo nível sobe/desce conforme o filtro escolhido."""

_LOG_CSS = """
.console-log {
    font-family: "JetBrains Mono", "SFMono-Regular", Consolas, monospace;
    font-size: 11px;
    line-height: 1.45;
    color: #cbd5e1;
    background: #05080f;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 8px;
    padding: 10px;
    margin: 0;
    max-height: 340px;
    overflow: auto;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}
.console-log .warn { color: #f59e0b; }
.console-log .err { color: #ef4444; }
.console-log .info { color: #94a3b8; }
.console-grid {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    column-gap: 12px;
    row-gap: 3px;
    font-family: Inter, "Plus Jakarta Sans", system-ui, sans-serif;
    font-size: 11.5px;
    line-height: 1.5;
    color: #cbd5e1;
}
.console-grid dt {
    color: #94a3b8;
    font-size: 9.5px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    white-space: nowrap;
}
.console-grid dd {
    margin: 0;
    color: #e2e8f0;
    overflow-wrap: anywhere;
    word-break: break-word;
}
.console-grid .ok { color: #10b981; }
.console-grid .alerta { color: #f59e0b; }
.console-grid .ruim { color: #ef4444; }
"""


class LogBuffer(logging.Handler):
    """``logging.Handler`` que guarda as últimas linhas em memória.

    Anexado ao logger raiz uma única vez por processo (``instalar_log_buffer``),
    ele alimenta a aba Console sem depender de onde o stderr foi parar.
    """

    def __init__(self, capacity: int = _LOG_CAPACITY) -> None:
        # O filtro por nível é da interface: o handler guarda tudo o que for
        # emitido (inclusive DEBUG) para o seletor poder voltar a mostrá-lo.
        super().__init__(level=logging.DEBUG)
        self._linhas: deque[tuple[str, str, str]] = deque(maxlen=capacity)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            mensagem = record.getMessage()
        except Exception:  # pragma: no cover - formatação quebrada
            mensagem = str(record.msg)
        if len(mensagem) > 400:
            mensagem = mensagem[:397] + "…"
        instante = time.strftime("%H:%M:%S", time.localtime(record.created))
        self._linhas.append((record.levelname, record.name, f"{instante} {mensagem}"))

    def linhas(self) -> list[tuple[str, str, str]]:
        """``(nível, logger, texto)`` das linhas ainda em memória."""
        return list(self._linhas)

    def limpar(self) -> None:
        self._linhas.clear()


_BUFFER: LogBuffer | None = None


def instalar_log_buffer() -> LogBuffer:
    """Anexa o buffer ao logger raiz (idempotente) e devolve o handler.

    Também sobe ``rfstream`` e ``bingo_sdhdf`` para ``INFO``: sem isso os dois
    bibliotecas ficam caladas e a aba não mostraria nada vindo delas.
    """
    global _BUFFER
    if _BUFFER is None:
        _BUFFER = LogBuffer()
        raiz = logging.getLogger()
        if raiz.level == logging.NOTSET or raiz.level > logging.INFO:
            raiz.setLevel(logging.INFO)
        raiz.addHandler(_BUFFER)
    for nome in ("rfstream", "bingo_sdhdf"):
        logger = logging.getLogger(nome)
        if logger.level == logging.NOTSET:
            logger.setLevel(logging.INFO)
    return _BUFFER


def _versao(pacote: str) -> str:
    """Versão instalada de um pacote (``—`` quando não existe)."""
    try:
        return version(pacote)
    except PackageNotFoundError:  # pragma: no cover - ambiente incompleto
        return "—"


def _rss_mb() -> float:
    """Memória residente do processo em MB (via ``/proc`` no Linux)."""
    try:
        with open("/proc/self/statm", encoding="utf-8") as handle:
            paginas = int(handle.read().split()[1])
        return paginas * os.sysconf("SC_PAGE_SIZE") / 1e6
    except (OSError, ValueError, IndexError):  # pragma: no cover - fora do Linux
        return 0.0


def _duracao(segundos: float) -> str:
    """``hh:mm:ss`` a partir de segundos."""
    total = int(max(0.0, segundos))
    horas, resto = divmod(total, 3600)
    minutos, segundos = divmod(resto, 60)
    return f"{horas:02d}:{minutos:02d}:{segundos:02d}"


class ConsoleTab:
    """Diagnóstico do console: sistema, aquisição, metadados, log e telemetria."""

    def __init__(self, control: ControlPanel | None = None) -> None:
        self.control = control
        self.buffer = instalar_log_buffer()
        self._inicio = time.monotonic()
        self._amostras_anterior: int | None = None
        self._instante_anterior = time.monotonic()
        self._callback: Any = None

        self._taxas: deque[float] = deque(maxlen=_TELEMETRIA_CAPACITY)
        self._tempos: deque[float] = deque(maxlen=_TELEMETRIA_CAPACITY)
        self.pipe_telemetria: Pipe = Pipe(data=None)

        # -- controles -------------------------------------------------------
        self.filtro_texto = pn.widgets.TextInput(
            name="Filtrar log", placeholder="ex: overflow, sdhdf, calibração"
        )
        self.nivel_select = pn.widgets.Select(
            name="Nível mínimo", options=list(_LOG_LEVELS), value="INFO", width=140
        )
        self.origem_select = pn.widgets.Select(
            name="Origem", options=list(_ORIGENS), value="Tudo", width=170
        )
        self.btn_limpar = pn.widgets.Button(name="Limpar", button_type="light", width=110)
        self.btn_atualizar = pn.widgets.Button(
            name="Atualizar agora", button_type="light", icon="refresh", width=180
        )
        self.auto_select = pn.widgets.Switch(name="Atualizar a cada 1 s", value=True)

        # -- painéis ---------------------------------------------------------
        self.sistema_pane = pn.pane.HTML("", stylesheets=[_LOG_CSS], sizing_mode="stretch_width")
        self.aquisicao_pane = pn.pane.HTML("", stylesheets=[_LOG_CSS], sizing_mode="stretch_width")
        self.metadados_pane = pn.pane.HTML("", stylesheets=[_LOG_CSS], sizing_mode="stretch_width")
        self.sdhdf_pane = pn.pane.HTML("", stylesheets=[_LOG_CSS], sizing_mode="stretch_width")
        self.log_pane = pn.pane.HTML(
            "<pre class='console-log'>—</pre>",
            stylesheets=[_LOG_CSS],
            sizing_mode="stretch_width",
        )
        self.telemetria_pane = pn.pane.Markdown(
            "*Aguardando telemetria...*", styles={"font-size": "11px"}
        )

        self.btn_atualizar.on_click(self._atualizar)
        self.btn_limpar.on_click(self._limpar)
        self.filtro_texto.param.watch(self._redesenhar_log, "value")
        self.nivel_select.param.watch(self._on_nivel_change, "value")
        self.origem_select.param.watch(self._redesenhar_log, "value")
        self.auto_select.param.watch(self._on_auto_change, "value")

        self._atualizar()

    # -- ciclo de vida -----------------------------------------------------

    def agendar(self) -> None:
        """Liga a coleta periódica de telemetria (só quando há sessão)."""
        if self._callback is not None:
            return
        if pn.state.curdoc is None:
            return
        self._callback = pn.state.add_periodic_callback(self._tick, period=_TELEMETRIA_PERIOD_MS)

    def close(self) -> None:
        """Para a coleta periódica."""
        if self._callback is not None:
            self._callback.stop()
            self._callback = None

    def _on_nivel_change(self, event=None) -> None:
        """Ajusta o nível capturado pelas bibliotecas e redesenha o log.

        O filtro da interface só pode mostrar o que foi emitido: para ver
        ``DEBUG`` de ``rfstream``/``bingo_sdhdf`` os loggers dessas bibliotecas
        precisam desse nível. Fora do modo DEBUG eles voltam para ``INFO``.
        """
        detalhado = str(self.nivel_select.value) == "DEBUG"
        for nome in _LOGGERS_CAPTURADOS:
            logging.getLogger(nome).setLevel(logging.DEBUG if detalhado else logging.INFO)
        self._redesenhar_log()

    def _on_auto_change(self, event=None) -> None:
        if bool(self.auto_select.value):
            self.agendar()
        else:
            self.close()

    def _tick(self) -> None:
        """Uma amostra de telemetria + redesenho dos cartões."""
        status = self._status()
        agora = time.monotonic()
        amostras = status.get("samples_received")
        if isinstance(amostras, (int, float)):
            if self._amostras_anterior is not None:
                delta = max(0.0, float(amostras) - float(self._amostras_anterior))
                intervalo = max(1e-6, agora - self._instante_anterior)
                self._taxas.append(delta / intervalo / 1e6)
                self._tempos.append(agora - self._inicio)
                self.pipe_telemetria.send(
                    (np.fromiter(self._tempos, dtype=float), np.fromiter(self._taxas, dtype=float))
                )
            self._amostras_anterior = float(amostras)
            self._instante_anterior = agora
        self._atualizar()

    def _atualizar(self, event=None) -> None:
        self.sistema_pane.object = self._sistema_html()
        self.aquisicao_pane.object = self._aquisicao_html()
        self.metadados_pane.object = self._metadados_html()
        self.sdhdf_pane.object = self._sdhdf_html()
        self.telemetria_pane.object = self._telemetria_markdown()
        self._redesenhar_log()

    def _limpar(self, event=None) -> None:
        self.buffer.limpar()
        self._redesenhar_log()

    # -- dados -------------------------------------------------------------

    def _status(self) -> dict[str, Any]:
        """Status da aquisição (vazio quando o painel de controle não existe)."""
        if self.control is None or self.control.controller is None:
            return {}
        try:
            return dict(self.control.controller.status())
        except Exception:  # pragma: no cover - controle em transição
            return {}

    def _sistema_html(self) -> str:
        """Sistema, versões e recursos do processo."""
        disco = get_data_dir()
        try:
            uso = os.statvfs(disco)
            livre_gb = uso.f_bavail * uso.f_frsize / 1e9
        except (OSError, AttributeError):  # pragma: no cover - sem statvfs
            livre_gb = 0.0
        try:
            carga = os.getloadavg()
            carga_txt = f"{carga[0]:.2f} · {carga[1]:.2f} · {carga[2]:.2f}"
        except (OSError, AttributeError):  # pragma: no cover - sem getloadavg
            carga_txt = "—"

        itens = [
            ("Servidor", platform.node()),
            ("Sistema", platform.platform()),
            ("Python", sys.version.split()[0]),
            ("minihorn", _versao("minihorn")),
            ("rfstream", _versao("rfstream")),
            ("bingo-sdhdf", _versao("bingo_sdhdf")),
            ("PID", str(os.getpid())),
            ("No ar há", _duracao(time.monotonic() - self._inicio)),
            ("Memória (RSS)", f"{_rss_mb():.0f} MB"),
            ("Carga média", carga_txt),
            ("Disco livre", f"{livre_gb:.1f} GB em {disco}"),
        ]
        return self._grade(itens)

    def _aquisicao_html(self) -> str:
        """Estado da aquisição segundo o controlador rfstream."""
        status = self._status()
        if not status:
            return self._grade([("Estado", "<span class='info'>sem controlador</span>")])
        estado = str(status.get("state") or "idle")
        cor = "ok" if estado.lower() in {"streaming", "running", "acquiring"} else ""
        itens = [
            ("Estado", f"<span class='{cor}'>{estado}</span>" if cor else estado),
            ("Fonte", str(status.get("source"))),
        ]
        if "center_frequency_mhz" in status:
            itens += [
                ("Centro", f"{status['center_frequency_mhz']:.3f} MHz"),
                ("Taxa", f"{status['sample_rate_mhz']:.3f} MS/s"),
                ("Ganho", str(status.get("gain"))),
                ("Amostras", f"{status.get('samples_received', 0):,}"),
                ("Pacotes perdidos", str(status.get("lost_packets", 0))),
            ]
        if status.get("overflows"):
            itens.append(
                (
                    "Overflows",
                    f"<span class='alerta'>{status['overflows']} "
                    f"(retomadas: {status.get('recovered', 0)})</span>",
                )
            )
        erro = status.get("error")
        if erro:
            itens.append(("Erro", f"<span class='ruim'>{erro}</span>"))
        return self._grade(itens)

    def _metadados_html(self) -> str:
        """Metadados em vigor (settings + observação aberta)."""
        if self.control is None:
            return self._grade([("Configuração", "<span class='info'>indisponível</span>")])
        control = self.control
        itens: list[tuple[str, str]] = [
            ("Operador", str(control.operator_input.value)),
            ("Antena", str(control.antenna_input.value)),
            ("Modo", str(control.calib_select.value)),
            ("Centro", f"{float(control.freq_input.value):.3f} MHz"),
            ("Taxa", f"{float(control.srate_select.value):g} MS/s"),
            ("Ganho", f"{int(control.gain_slider.value)} dB"),
            ("Canais", str(int(control.fft_select.value))),
            ("Integração", f"{float(control.integ_input.value):g} s"),
            ("Remover DC", "sim" if control.chk_remove_dc.value else "não"),
            ("Baseline", f"janela de {control._baseline_window_sec:.0f} s"),
            ("Target", str(control.selected_target())),
            ("Destino", str(control._output_directory())),
        ]
        gravador = getattr(control, "_recorder", None)
        if gravador is not None and getattr(gravador, "path", None) is not None:
            itens.append(("Gravando", Path(gravador.path).name))
        return self._grade(itens)

    def _sdhdf_html(self) -> str:
        """Estado do arquivo SDHDF: caminho, integrações, tamanho e modo."""
        gravador = getattr(self.control, "_recorder", None) if self.control else None
        caminho = getattr(gravador, "path", None)
        if caminho is None:
            ultimo = self._ultimo_sdhdf()
            if ultimo is None:
                return self._grade([("Gravação", "<span class='info'>nenhum SDHDF aberto</span>")])
            caminho = ultimo
            rotulo = "Último arquivo"
        else:
            rotulo = "Em gravação"
        caminho = Path(caminho)
        itens: list[tuple[str, str]] = [
            ("Arquivo", caminho.name),
            ("Pasta", str(caminho.parent)),
        ]
        try:
            tamanho = caminho.stat().st_size / 1e6
            itens.append(("Tamanho", f"{tamanho:.2f} MB"))
        except OSError:  # pragma: no cover - arquivo recém-criado/removido
            pass
        if gravador is not None and getattr(gravador, "path", None) is not None:
            itens += [
                ("Integrações", f"{gravador.rows_written:,}"),
                ("Canais", str(gravador.channels)),
                ("Centro", f"{gravador.center_frequency_hz / 1e6:.3f} MHz"),
                ("Taxa", f"{gravador.sample_rate_hz / 1e6:.3f} MS/s"),
                ("Modo", str(gravador.metadata.get("modo_observacao", "—"))),
                ("Compressão", str(gravador.compression or "nenhuma")),
            ]
            inicio = gravador.utc_start
            if inicio is not None:
                itens.append(("UTC início", inicio.strftime("%Y-%m-%dT%H:%M:%S")))
        return self._grade([(rotulo, ""), *itens])

    def _ultimo_sdhdf(self) -> Path | None:
        """SDHDF mais recente da pasta de observações (contexto sem gravação)."""
        if self.control is None:
            return None
        try:
            raiz = Path(self.control._output_directory())
        except Exception:  # pragma: no cover - configuração incompleta
            return None
        arquivos = sorted(
            [*raiz.glob("*.hdf"), *raiz.glob("*.h5")],
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        return arquivos[0] if arquivos else None

    def _telemetria_markdown(self) -> str:
        if not self._taxas:
            return "*Sem amostras ainda — inicie uma observação para ver a telemetria.*"
        atual = self._taxas[-1]
        media = float(np.mean(self._taxas))
        pico = float(np.max(self._taxas))
        return (
            f"<span style='color:{PALETTE['texto_suave']};font-size:11px'>"
            f"atual <b>{atual:.3f}</b> MS/s · média <b>{media:.3f}</b> · "
            f"pico <b>{pico:.3f}</b> · {len(self._taxas)} amostras</span>"
        )

    @staticmethod
    def _grade(itens: list[tuple[str, str]]) -> str:
        """Grade rótulo/valor no padrão das outras abas."""
        corpo = "".join(f"<dt>{rotulo}</dt><dd>{valor}</dd>" for rotulo, valor in itens)
        return f"<dl class='console-grid'>{corpo}</dl>"

    # -- log ---------------------------------------------------------------

    def _redesenhar_log(self, event=None) -> None:
        """Filtra o buffer e desenha o log mais recente por último."""
        nivel_minimo = _LOG_LEVELS.index(str(self.nivel_select.value))
        origem = str(self.origem_select.value)
        texto = (self.filtro_texto.value or "").strip().lower()

        linhas = []
        for nivel, logger_nome, linha in self.buffer.linhas():
            if nivel not in _LOG_LEVELS or _LOG_LEVELS.index(nivel) < nivel_minimo:
                continue
            if origem != "Tudo":
                prefixos = _PREFIXOS_DE_ORIGEM.get(origem, (origem,))
                if not any(logger_nome.startswith(prefixo) for prefixo in prefixos):
                    continue
            if texto and texto not in linha.lower():
                continue
            linhas.append((nivel, linha))

        if not linhas:
            self.log_pane.object = "<pre class='console-log'>— sem linhas —</pre>"
            return
        corpo = []
        for nivel, linha in linhas[-200:]:
            classe = {"WARNING": "warn", "ERROR": "err", "CRITICAL": "err"}.get(nivel, "info")
            corpo.append(
                f"<span class='{classe}'>{linha.replace('<', '&lt;').replace('>', '&gt;')}</span>"
            )
        self.log_pane.object = "<pre class='console-log'>" + "\n".join(corpo) + "</pre>"

    # -- gráfico -----------------------------------------------------------

    def _plot_telemetria(self, data):
        """Taxa de amostras processadas ao longo do tempo."""
        if not data or len(data[0]) == 0:
            return hv.Curve([], kdims=[_CONSOLE_KDIMS[0]], vdims=_CONSOLE_VDIMS).opts(
                title="Telemetria · amostras por segundo",
                axiswise=True,
                responsive=True,
                min_height=220,
                show_grid=True,
                hooks=[apply_plot_theme],
            )
        tempos, taxas = data
        return hv.Curve((tempos, taxas), kdims=_CONSOLE_KDIMS, vdims=_CONSOLE_VDIMS).opts(
            color=PALETTE["acento_1"],
            line_width=1.6,
            title="Telemetria · amostras por segundo",
            xlabel="Tempo desde a abertura (s)",
            ylabel="Amostras (MS/s)",
            axiswise=True,
            framewise=True,
            responsive=True,
            min_height=220,
            show_grid=True,
            tools=["hover", "save", "reset"],
            hooks=[apply_plot_theme],
        )

    # -- layout ------------------------------------------------------------

    def get_layout(self) -> pn.Column:
        """Cartões de diagnóstico + log + telemetria."""
        self.agendar()

        def cartao(titulo: str, conteudo: pn.viewable.Viewable) -> pn.Column:
            return pn.Column(
                pn.pane.HTML(
                    "<div class='font-display text-[10px] uppercase font-bold text-amber-500 "
                    f"tracking-[0.18em] mb-2 border-b border-white/5 pb-1'>{titulo}</div>",
                    margin=(0, 0, 4, 0),
                ),
                conteudo,
                css_classes=["param-box"],
                margin=(0, 0, 0, 0),
            )

        return pn.Column(
            pn.pane.HTML(
                "<h3 class='font-display text-slate-200 font-bold tracking-widest "
                "uppercase text-sm mb-3 border-b border-white/10 pb-2'>Console de diagnóstico</h3>",
                margin=(0, 0, 6, 0),
            ),
            pn.FlexBox(
                cartao("Sistema", self.sistema_pane),
                cartao("Aquisição", self.aquisicao_pane),
                cartao("Metadados em vigor", self.metadados_pane),
                cartao("Gravação SDHDF", self.sdhdf_pane),
                sizing_mode="stretch_width",
                styles={"gap": "12px", "align-items": "flex-start"},
            ),
            pn.Spacer(height=8),
            pn.Column(
                pn.pane.HTML(
                    "<div class='font-display text-[10px] uppercase font-bold text-emerald-400 "
                    "tracking-[0.18em] mb-2'>Log (console · rfstream · bingo_sdhdf)</div>",
                    margin=(0, 0, 4, 0),
                ),
                pn.FlexBox(
                    self.filtro_texto,
                    self.nivel_select,
                    self.origem_select,
                    self.auto_select,
                    self.btn_atualizar,
                    self.btn_limpar,
                    sizing_mode="stretch_width",
                    styles={"gap": "10px", "align-items": "flex-end"},
                ),
                self.log_pane,
                css_classes=["science-panel"],
                sizing_mode="stretch_width",
            ),
            pn.Spacer(height=8),
            pn.Column(
                pn.pane.HTML(
                    "<div class='font-display text-[10px] uppercase font-bold text-emerald-400 "
                    "tracking-[0.18em] mb-2'>Telemetria</div>",
                    margin=(0, 0, 4, 0),
                ),
                self.telemetria_pane,
                pn.pane.HoloViews(
                    hv.DynamicMap(self._plot_telemetria, streams=[self.pipe_telemetria]),
                    sizing_mode="stretch_width",
                    min_height=220,
                ),
                css_classes=["science-panel"],
                sizing_mode="stretch_width",
            ),
            sizing_mode="stretch_width",
        )
