"""Painel de Controle: plano de controle rfstream + gravação SDHDF.

A interface não simula mais nada por conta própria: todo dado exibido ou
gravado vem do ``RFStreamController``, que fala com o ``RFClient`` do rfstream
(``fake://`` por padrão, ``uhd://`` ou um host com ``rfstreamd``).
"""

from __future__ import annotations

import logging
import re
import time
import tomllib
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import holoviews as hv
import numpy as np
import panel as pn
from holoviews.streams import Pipe

from radioastro.application.calibration import (
    Calibracao,
    baseline_do_minuto_mais_baixo,
    calibracao_de_arquivos,
    calibracao_do_arquivo,
    descrever,
    linear_para_db,
)
from radioastro.application.live_data import LiveDataHub, SpectrumSnapshot
from radioastro.application.spectra import (
    limites_do_espectro,
    limites_robustos,
    mascara_de_clipping,
    suavizar_savitzky,
)
from radioastro.domain.shared.paths import (
    get_data_dir,
    get_observations_dir,
    get_project_root,
)
from radioastro.infrastructure.adapters.rf_sources import (
    RFSource,
    cached_sources,
    refresh_sources,
    source_options,
    sources_version,
)
from radioastro.infrastructure.adapters.rfstream_adapter import (
    RFStreamConfig,
    RFStreamController,
    RFStreamError,
)
from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.design_system import PALETTE, apply_plot_theme

if TYPE_CHECKING:  # evita carregar h5py na abertura do console
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder

pn.extension(notifications=True)
hv.extension("bokeh")

logger = logging.getLogger(__name__)


def _recorder_class():
    """Classe de gravação SDHDF, importada só quando a observação começa."""
    from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfRecorder

    return SdhdfRecorder


_WATERFALL_ROWS = 200
"""Linhas (integrações) mantidas no cache temporal do waterfall."""

# Quanto tempo o botão de varredura espera o rfstream publicar um resultado
# antes de parar o polling: uma rede muda não pode deixar o botão girando.
SOURCE_SCAN_TIMEOUT_S = 120.0

# Taxas oferecidas no seletor do RTL-SDR/simulação. O RTL-SDR satura em
# 3,2 MS/s; o USRP (B210) usa a lista de metades abaixo, que é a escada em que
# a placa reamostra sem sobra.
SAMPLE_RATE_OPTIONS_MHZ = (1.0, 2.0, 2.4, 3.2, 5.0, 10.0, 15.0, 20.0, 25.0)
USRP_RATE_OPTIONS_MHZ = (1.25, 2.5, 5.0, 10.0, 12.5, 20.0, 25.0)
"""Larguras de banda do USRP: metades de 25 (25 / 12,5) e as pares usuais."""

RTL_SDR_MAX_RATE_MHZ = 3.2
"""Teto prático do R820T2; acima disso o dongle perde amostras."""

# Canais espectrais oferecidos no seletor (potências de dois até 8192, o teto
# prático de um FFT em CPU para integração por segundo). Um TOML carregado com
# outro valor continua aceito: o valor entra na lista ao ser aplicado.
FFT_OPTIONS = (256, 512, 1024, 2048, 4096, 8192)


def _fft_options(valor: int | None = None) -> list[int]:
    """Canais espectrais oferecidos, incluindo um valor vindo de configuração.

    Um TOML antigo pode trazer um FFT fora da lista padrão (8096, por exemplo);
    nesse caso ele entra nas opções em vez de o seletor recusar a configuração.
    """
    opcoes = set(FFT_OPTIONS)
    if valor:
        opcoes.add(int(valor))
    return sorted(opcoes)


@dataclass(frozen=True)
class PresetRF:
    """Conjunto curado de fronte end: banda de interesse e taxa que a cobre."""

    nome: str
    frequencia_mhz: float
    taxa_mhz: float
    nota: str = ""

    @property
    def rotulo(self) -> str:
        """Texto do seletor (nome + frequência + taxa)."""
        return f"{self.nome} · {self.frequencia_mhz:g} MHz / {self.taxa_mhz:g} MS/s"


# Conjuntos curados por backend. A taxa nunca passa do teto de BACKEND_LIMITS,
# então trocar de fonte não deixa o seletor num valor inválido.
_PRESETS: dict[str, tuple[PresetRF, ...]] = {
    "rtlsdr-local": (
        PresetRF("HI 21 cm (galáctico)", 1420.4, 2.4, "linha de 21 cm inteira + banda"),
        PresetRF("Contínuo L-band", 1400.0, 2.4, "referência de contínuo"),
        PresetRF("ADS-B 1090 MHz", 1090.0, 2.4, "balizas de aeronaves"),
        PresetRF("GNSS L1 1575 MHz", 1575.42, 2.0, "ruído de referência GNSS"),
        PresetRF("FM comercial 100 MHz", 100.1, 2.4, "teste de front end"),
    ),
    "uhd": (
        PresetRF("HI 21 cm (10 MS/s)", 1420.4, 10.0, "linha de 21 cm com banda larga"),
        PresetRF("HI 21 cm (20 MS/s)", 1420.4, 20.0, "varredura larga em torno de 21 cm"),
        PresetRF("Contínuo L-band", 1400.0, 20.0, "referência de contínuo"),
        PresetRF("ADS-B 1090 MHz", 1090.0, 10.0, "balizas de aeronaves"),
        PresetRF("GNSS L1 1575 MHz", 1575.42, 5.0, "ruído de referência GNSS"),
    ),
    "fake": (
        PresetRF("HI 21 cm (simulado)", 1420.4, 2.4, "bancada: mesma banda do RTL-SDR"),
        PresetRF("ADS-B 1090 MHz (simulado)", 1090.0, 2.4, "teste sem hardware"),
        PresetRF("Banda larga 20 MS/s", 1420.4, 20.0, "teste de decimação/acúmulo"),
    ),
}
# O RTL-SDR remoto tem o mesmo front end do local.
_PRESETS["rtlsdr-host"] = _PRESETS["rtlsdr-local"]

# Guardas por backend: (freq_min_MHz, freq_max_MHz, taxa_max_MS_s).
BACKEND_LIMITS: dict[str, tuple[float, float, float]] = {
    "rtlsdr-local": (24.0, 1766.0, RTL_SDR_MAX_RATE_MHZ),
    "rtlsdr-host": (24.0, 1766.0, RTL_SDR_MAX_RATE_MHZ),
    "uhd": (70.0, 6000.0, 25.0),
    "fake": (100.0, 2000.0, 25.0),
}
_BACKEND_LABELS = {
    "rtlsdr-local": "RTL-SDR",
    "rtlsdr-host": "RTL-SDR",
    "uhd": "USRP",
    "fake": "Simulação",
}

# kdims únicos por gráfico: o HoloViews compartilha ranges entre plots do mesmo
# documento quando as dimensões têm o mesmo nome, o que deixava o espectro
# integrado fora da escala do waterfall/dashboard.
_SPECTRUM_KDIMS = [hv.Dimension("freq_integrada_mhz", label="Frequência (MHz)")]
_SPECTRUM_VDIMS = [hv.Dimension("potencia_integrada_db", label="Potência (dB)")]
_WATERFALL_KDIMS = [
    hv.Dimension("freq_waterfall_mhz", label="Frequência (MHz)"),
    hv.Dimension("tempo_waterfall_s", label="Tempo (s)"),
]
_WATERFALL_VDIMS = [hv.Dimension("potencia_waterfall_db", label="Potência (dB)")]
_PLOT_TOOLS = ["hover", "save", "pan", "wheel_zoom", "reset"]

# O espectro integrado não tem o "reset" do Bokeh: ele volta para o range do
# primeiro frame, que é o quadro vazio. O reenquadramento é feito pelo botão
# *Autoescala* (que recalcula a faixa a partir dos dados atuais).
_SPECTRUM_TOOLS = ["hover", "save", "pan", "wheel_zoom", "box_zoom"]


# Quantas espectros ficam retidos para a integração por janela de tempo.
_HISTORY_LIMIT = 4000
_DEFAULT_INTEGRATION_WINDOW_S = 10

# A baseline manual/automática olha no máximo 15 minutos de observação e usa o
# minuto mais baixo desse recorte.
_BASELINE_MAX_WINDOW_S = 900.0
_BASELINE_SEGMENT_S = 60.0

# O clipping deriva o bandpass dos primeiros 60 s da observação.
_CLIP_REFERENCE_S = 60.0

# Linhas de referência de frequência que podem ser marcadas no espectro.
_C_KM_S = 299792.458
_HI_REST_MHZ = 1420.405751768
"""Rest frequency da linha de 21 cm do hidrogênio neutro."""
_HI_SPEED_KM_S = 300.0
"""Meia-largura (km/s) da faixa galáctica marcada em torno de 21 cm."""
_GNSS_LINES_MHZ = (("GNSS L1", 1575.42), ("GNSS L2", 1227.60))
_ADSB_LINE_MHZ = ("ADS-B", 1090.0)
_COR_MARROM = "#800000"


def _titulo_esmeralda(plot, element) -> None:
    """Pinta o título em verde esmeralda quando a baseline está subtraída."""
    plot.state.title.text_color = PALETTE["sucesso"]


def _faixa_galactica_hi() -> tuple[float, float]:
    """Faixa de frequência do HI galáctico para ±300 km/s (Doppler clássico)."""
    deslocamento = _HI_REST_MHZ * _HI_SPEED_KM_S / _C_KM_S
    return _HI_REST_MHZ - deslocamento, _HI_REST_MHZ + deslocamento


def _rotulo_curto(label: str, limite: int = 32) -> str:
    """Rótulo compacto para o seletor (o detalhe fica no target abaixo dele)."""
    principal = label.split(" — ")[0].strip()
    if len(principal) > limite:
        principal = principal[: limite - 1].rstrip() + "…"
    return principal or label


class ControlPanel:
    """Aquisição RF: configuração, start/stop e monitoramento."""

    def __init__(
        self,
        hub: LiveDataHub | None = None,
        settings_path: str | Path | None = None,
    ) -> None:
        self.hub = hub or LiveDataHub()
        self._settings_path = settings_path
        self.settings = load_settings(settings_path)
        # Abas que dependem da configuração (Planejamento, Mapa Celeste) se
        # registram aqui para acompanhar o carregamento de uma configuração.
        self._settings_listeners: list[Any] = []

        op = self.settings.get("operator", {})
        inst = self.settings.get("instrument", {})
        proc = self.settings.get("processing", {})
        rf = self.settings.get("rfstream", {})
        out = self.settings.get("output", {})

        self._fft_bins = int(proc.get("fft_bins", 4096))
        # Janela da baseline automática: no máximo 15 min, dentro dos quais o
        # painel escolhe o minuto mais baixo (settings pode reduzir o recorte).
        self._baseline_window_sec = min(
            _BASELINE_MAX_WINDOW_S,
            max(_BASELINE_SEGMENT_S, float(proc.get("baseline_window_sec", 900.0))),
        )
        # Clipping: máscara de banda derivada do bandpass do primeiro minuto.
        self._clip_db = abs(float(proc.get("clip_db", 6.0)))
        self._clip_mask: np.ndarray | None = None
        self._clip_origem = ""
        self._freqs_mhz = self._frequency_axis(
            float(inst.get("frequency_mhz", 1420.0)),
            float(inst.get("sample_rate_mhz", 2.0)),
        )
        self._waterfall = np.full((_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32)

        self._waterfall_times = np.zeros(_WATERFALL_ROWS, dtype=np.float32)
        self._history: deque[tuple[float, np.ndarray]] = deque(maxlen=_HISTORY_LIMIT)
        self._elapsed_origin = time.monotonic()
        # A escala do espectro integrado é automática no início da medida e a
        # cada clique em toggle; nos envios seguintes o zoom/pan do usuário vale.
        self._escala_pendente = True
        # Faixa a aplicar no próximo frame (consumida pelo hook de autoescala).
        self._ranges_pedidas: tuple[tuple[float, float], tuple[float, float]] | None = None

        self.pipe_espectro = Pipe(
            data={
                "freqs": self._freqs_mhz,
                "valores": np.zeros(self._fft_bins),
                "stats": {"baseline": 0.0, "min": 0.0, "median": 0.0, "max": 0.0},
                "subtraindo": False,
                "unidade": "dB",
                "calibrado": False,
            }
        )
        self.pipe_waterfall = Pipe(data=(self._freqs_mhz, self._waterfall_times, self._waterfall))

        # -- widgets ------------------------------------------------------
        self.operator_input = pn.widgets.TextInput(
            name="Operador", value=str(op.get("name", "Raphael"))
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena / Receptor", value=str(op.get("antenna", "Minihorn-01"))
        )
        configured_target = str(rf.get("target", "fake://"))
        # A varredura de rede é do rfstream e roda em segundo plano: abrir o
        # console nunca espera por ela. O que já estiver em cache entra agora.
        self._sources: list[RFSource] = cached_sources() or []
        self._source_targets, rotulo_inicial = self._rotulos_das_fontes(
            self._sources, configured_target
        )
        self.source_select = pn.widgets.Select(
            name="Fonte RF",
            options=list(self._source_targets),
            value=rotulo_inicial,
            description=(
                "Detectadas pelo rfstream: simulação, USRP e RTL-SDR "
                "(local ou num host com rfstreamd). O target completo aparece "
                "abaixo do seletor."
            ),
        )
        self.btn_scan = pn.widgets.Button(
            name="",
            icon="refresh",
            width=44,
            button_type="light",
            description="Procurar hardware novamente (rfstream).",
        )
        self.btn_scan.on_click(self._on_scan_sources)
        # Faixa de sintonia/taxa aceita pelo backend escolhido (guards).
        self.limites_pane = pn.pane.Markdown("", styles={"font-size": "10px"})
        self._sources_version = sources_version()
        self._sources_callback = None
        self._poll_deadline = 0.0
        if pn.state.curdoc is not None:
            pn.state.onload(self._start_source_scan)
        # Sem sessão (testes/notebook) nada é disparado: a varredura só roda ao
        # clicar na atualização, para que importar o console nunca toque a rede.
        self.freq_input = pn.widgets.FloatInput(
            name="Frequência Central (MHz)",
            value=float(inst.get("frequency_mhz", 1420.0)),
            step=0.1,
            start=100.0,
            end=2000.0,
        )
        self.srate_select = pn.widgets.Select(
            name="Taxa de Amostragem (MHz)",
            options=list(SAMPLE_RATE_OPTIONS_MHZ),
            value=float(inst.get("sample_rate_mhz", 2.0)),
        )
        self.gain_slider = pn.widgets.IntSlider(
            name="Ganho RF (dB)",
            start=0,
            end=50,
            value=int(inst.get("gain_db", 40)),
        )
        # Conjuntos curados por backend: frequência central e largura de banda
        # que já se sabe que funcionam naquela fonte (a lista é refeita em
        # ``_sync_presets`` sempre que a fonte muda).
        self.preset_select = pn.widgets.Select(
            name="Preset",
            options={"Personalizado": ""},
            value="",
            description=(
                "Preenche frequência central e taxa de amostragem com uma banda "
                "conhecida do backend escolhido."
            ),
        )
        self.fft_select = pn.widgets.Select(
            name="Número de Canais Espectrais",
            options=_fft_options(self._fft_bins),
            value=self._fft_bins,
        )
        self.integ_input = pn.widgets.FloatInput(
            name="Tempo de Integração (s)",
            value=float(proc.get("integration_time_sec", 1.0)),
            step=0.1,
            start=0.1,
            end=60.0,
            description="Acúmulo de tempo para mitigar ruído térmico.",
        )
        # Um front end real entrega um pico de LO no centro da banda; sem remover
        # a média por quadro esse bin domina a escala de cor do waterfall.
        self.chk_remove_dc = pn.widgets.Switch(
            name="Remover DC (pico central)",
            value=bool(proc.get("remove_dc", False)),
        )
        self.calib_select = pn.widgets.Select(
            name="Modo de Observação",
            options=["SKY", "COLD", "WARM", "HOT"],
            value=str(proc.get("calibration_mode", "SKY")),
        )
        # A janela FFT saiu dos parâmetros; o valor salvo segue sendo usado.
        self._window = str(proc.get("window", "hann"))
        # O espectro integrado cobre sempre a banda inteira: o antigo slider de
        # banda não tinha uso prático e saiu da interface.
        self.stat_select = pn.widgets.Select(
            name="Estatística",
            options=["Média", "Mediana"],
            value="Mediana",
            width=140,
        )
        self.chk_baseline = pn.widgets.Switch(
            name="Subtrair baseline",
            value=False,
        )
        # Reenquadra o gráfico nos dados atuais: depois do primeiro desenho a
        # escala só muda aqui (ou ao clicar num toggle).
        self.btn_autoescala = pn.widgets.Button(
            name="Autoescala",
            icon="arrows-maximize",
            button_type="light",
            width=150,
            description=(
                "Reenquadra o espectro nos dados atuais. Depois disso a escala "
                "fica livre para zoom e pan."
            ),
        )
        # Linhas de referência (GNSS, ADS-B e faixa galáctica do HI).
        self.chk_freq_marks = pn.widgets.Toggle(
            name="Marcar frequências conhecidas",
            value=False,
            button_type="light",
            width=240,
        )
        self.stats_pane = pn.pane.Markdown(
            "*Aguardando integração...*", styles={"font-size": "11px"}
        )

        # Calibração (HOT/COLD) e captura de baseline
        self._calibracao: Calibracao | None = None
        self._baseline: np.ndarray | None = None
        # Unidade em que a baseline foi capturada: dB cru ou dB calibrado. Ela
        # não é recalculada sozinha, então trocar de unidade exige capturar de
        # novo (o painel avisa em vez de mostrar uma curva de outra escala).
        self._baseline_calibrada = False
        self._baseline_origem = ""
        self.btn_calibracao = pn.widgets.Button(
            name="Carregar calibração",
            button_type="light",
            width=280,
            description="Lê os arquivos HOT e COLD e habilita as medidas calibradas.",
        )
        self.chk_calibrate = pn.widgets.Switch(name="Calibrado (dB)", value=False, disabled=True)
        # O waterfall também alterna entre cru (raw) e calibrado.
        self.chk_wf_calibrate = pn.widgets.Switch(
            name="Waterfall calibrado", value=False, disabled=True
        )
        # Limites da colobar: automáticos (faixa robusta do dado) ou manuais.
        self.clim_auto = pn.widgets.Switch(name="Colobar automática", value=True)
        self.clim_slider = pn.widgets.RangeSlider(
            name="Limites da colobar (dB)",
            start=-200.0,
            end=200.0,
            value=(-200.0, 200.0),
            step=0.5,
            disabled=True,
        )
        self.calib_pane = pn.pane.Markdown(
            "*Sem calibração carregada.*", styles={"font-size": "11px"}
        )
        self.btn_baseline_auto = pn.widgets.Button(
            name="Capturar baseline",
            button_type="light",
            width=210,
            description=(
                f"Mediana canal a canal do minuto mais baixo dos até "
                f"{self._baseline_window_label()} de observação considerados, "
                "suavizada por Savitzky-Golay."
            ),
        )
        self.baseline_pane = pn.pane.Markdown(
            "*Sem baseline capturada.*", styles={"font-size": "11px"}
        )
        # A baseline é congelada no clique: depois disso ela só muda quando o
        # botão é apertado de novo.
        self.baseline_hint = pn.pane.Markdown(
            f"<span style='color:{PALETTE['texto_fraco']};font-size:10px'>"
            f"Capturar baseline: minuto mais baixo dos até "
            f"{self._baseline_window_label()} de observação. A curva fica "
            "congelada até o próximo clique."
            "</span>",
            margin=(0, 0, 4, 0),
        )
        # Clipping: o bandpass do primeiro minuto vira máscara de canais válidos
        # para o waterfall, para o espectro integrado e para a baseline.
        self.chk_clipping = pn.widgets.Switch(
            name="Clipping (bandpass do 1º minuto)",
            value=bool(proc.get("clip_enabled", False)),
            width=280,
        )
        self.clip_input = pn.widgets.FloatInput(
            name="Limite do clipping (dB)",
            value=self._clip_db,
            step=0.5,
            start=0.5,
            end=40.0,
            width=200,
            description="Distância máxima da mediana do bandpass antes de descartar o canal.",
        )
        self.clip_pane = pn.pane.Markdown("", styles={"font-size": "10px"})
        self.window_slider = pn.widgets.IntSlider(
            name="Janela de integração (s)",
            start=1,
            end=60,
            value=_DEFAULT_INTEGRATION_WINDOW_S,
        )

        self.output_input = pn.widgets.TextInput(
            name="Prefixo do Arquivo",
            value=str(out.get("filename_prefix", "obs")),
            placeholder="obs",
        )
        self.output_dir = pn.pane.Markdown(
            f"**Destino:** `{self._output_directory()}`", styles={"font-size": "11px"}
        )

        # Arquivo HDF que recebe a aquisição: novo (por prefixo) ou existente,
        # o que permite guardar calibração e astronomy no mesmo arquivo.
        self.target_file_select = pn.widgets.Select(
            name="Arquivo HDF da observação",
            options={"Novo arquivo (prefixo abaixo)": ""},
            value="",
            sizing_mode="stretch_width",
        )
        self.btn_atualizar_arquivos = pn.widgets.Button(
            name="Atualizar lista",
            button_type="default",
            icon="refresh",
            width=280,
        )
        # Importa uma observação completa (TOML) e trava os parâmetros
        self.load_input = pn.widgets.FileInput(
            accept=".toml", sizing_mode="stretch_width", margin=(0, 0, 0, 0)
        )
        self.btn_unlock = pn.widgets.Button(
            name="Liberar edição",
            button_type="light",
            width=280,
            visible=False,
        )
        self.chk_lock_import = pn.widgets.Switch(name="Travar parâmetros ao carregar", value=True)
        self._loaded_settings: dict[str, Any] | None = None

        self.btn_checar = pn.widgets.Button(
            name="Verificar Conexão", button_type="light", width=280
        )
        self.btn_iniciar = pn.widgets.Button(
            name="Iniciar Observação",
            button_type="success",
            width=135,
            css_classes=["btn-iniciar"],
            disabled=True,
        )
        self.btn_parar = pn.widgets.Button(
            name="Parar Observação",
            button_type="danger",
            width=135,
            css_classes=["btn-parar"],
            disabled=True,
        )
        # Mesmo comando na aba Tempo Real: quem está olhando o waterfall não
        # precisa trocar de aba para encerrar a aquisição. Widgets não podem
        # aparecer em dois layouts (o Bokeh duplicaria o modelo), então este é
        # um segundo botão ligado ao mesmo callback.
        self.btn_parar_rt = pn.widgets.Button(
            name="Parar Observação",
            button_type="danger",
            icon="player-stop",
            width=200,
            description="Encerra a aquisição em andamento e finaliza o arquivo SDHDF.",
            disabled=True,
        )
        self.btn_salvar_config = pn.widgets.Button(
            name="Salvar nas configurações padrão",
            button_type="light",
            width=280,
            css_classes=["btn-salvar"],
        )

        # -- configurações da suíte (nome + timestamp, cogwheel lateral) -----
        # Botão minúsculo acionado pelo cogwheel do template.html. Precisa estar
        # visível para o Bokeh renderizar o <button> interno que dispara o evento.
        self.btn_config_open = pn.widgets.Button(
            name="Configurações",
            width=1,
            height=1,
            css_classes=["config-open"],
            margin=(0, 0, 0, 0),
        )
        self.config_nome = pn.widgets.TextInput(
            name="Nome da configuração",
            placeholder="bancada-hi",
            width=300,
        )
        self.btn_config_salvar_nomeado = pn.widgets.Button(
            name="Salvar com timestamp",
            button_type="primary",
            width=300,
        )
        self.configs_select = pn.widgets.Select(
            name="Configurações salvas",
            options={},
            width=300,
        )
        self.btn_config_carregar_nomeado = pn.widgets.Button(
            name="Carregar configuração",
            button_type="light",
            width=300,
        )
        self.config_status = pn.pane.Markdown("", styles={"font-size": "11px"})
        self.btn_config_fechar = pn.widgets.Button(name="Fechar", button_type="light", width=110)
        # Overlay próprio: o pn.Modal não renderiza os filhos dentro do shadow
        # DOM do Bokeh 3.10, então a "janela" é uma Column fixa sobre a página.
        self.config_overlay = pn.Column(
            pn.Column(
                pn.pane.HTML(
                    "<div class='font-display text-[11px] uppercase font-bold text-amber-500 "
                    "tracking-[0.18em] mb-2'>Configurações do RadioHorn Suite</div>",
                    margin=(0, 0, 6, 0),
                ),
                pn.pane.Markdown(
                    "A configuração da observação (TOML do rfstream) é carregada "
                    "no bloco *Observação*.",
                    styles={"font-size": "11px"},
                ),
                self.config_nome,
                self.btn_config_salvar_nomeado,
                pn.layout.Divider(margin=(8, 0)),
                self.configs_select,
                self.btn_config_carregar_nomeado,
                pn.layout.Divider(margin=(8, 0)),
                self.btn_salvar_config,
                pn.Row(
                    self.btn_config_fechar,
                    self.config_status,
                    sizing_mode="stretch_width",
                    align="center",
                ),
                css_classes=["config-card"],
                width=380,
            ),
            css_classes=["config-overlay", "config-hidden"],
            sizing_mode="stretch_width",
            margin=(0, 0, 0, 0),
        )
        self.hardware_status = pn.pane.Markdown(
            "**Conexão não verificada.** Clique em *Verificar Conexão*."
        )
        self.obs_status = pn.pane.Markdown("**Aguardando início da aquisição.**")
        # Mensagem mais recente da observação; sobrevive aos ciclos de *poll*
        # para o cartão não voltar a falar do passo anterior.
        self._obs_mensagem = ""
        # Cartão compacto da aba Tempo Real (mesmo estado, sem os comandos).
        self.rt_status = pn.pane.Markdown(
            "*Sem aquisição em andamento.*", styles={"font-size": "11px"}
        )

        self.window_slider.param.watch(self._on_integration_change, "value")
        self.stat_select.param.watch(self._on_integration_change, "value")
        self.chk_baseline.param.watch(self._on_integration_change, "value")
        self.chk_freq_marks.param.watch(self._on_integration_change, "value")
        self.chk_calibrate.param.watch(self._on_integration_change, "value")
        self.chk_clipping.param.watch(self._on_clipping_change, "value")
        self.clip_input.param.watch(self._on_clipping_change, "value")
        self.chk_wf_calibrate.param.watch(self._on_waterfall_toggle, "value")
        self.clim_auto.param.watch(self._on_clim_change, "value")
        self.clim_slider.param.watch(self._on_clim_change, "value")
        self.calib_select.param.watch(self._on_calib_mode_change, "value")
        self.source_select.param.watch(self._on_source_change, "value")
        self.preset_select.param.watch(self._on_preset_change, "value")
        self.btn_calibracao.on_click(self._on_carregar_calibracao)
        self.btn_baseline_auto.on_click(self._on_capturar_baseline_auto)
        self.btn_autoescala.on_click(self._on_autoescala)

        self.load_input.param.watch(self._on_load_observation, "value")
        self.btn_atualizar_arquivos.on_click(self._atualizar_arquivos_alvo)
        self.btn_unlock.on_click(self._on_unlock_observation)

        self.btn_checar.on_click(self._on_checar)
        self.btn_iniciar.on_click(self._on_iniciar)
        self.btn_parar.on_click(self._on_parar)
        self.btn_parar_rt.on_click(self._on_parar)
        self.btn_salvar_config.on_click(self._on_salvar)
        self.btn_config_open.on_click(self._abrir_configuracoes)
        self.btn_config_fechar.on_click(self._fechar_configuracoes)
        self.btn_config_salvar_nomeado.on_click(self._salvar_config_nomeada)
        self.btn_config_carregar_nomeado.on_click(self._carregar_config_nomeada)

        # Os blocos de parâmetros ficam em linha: cada controle ocupa a largura
        # da sua caixa (260 px) em vez do width fixo padrão de 300 px.
        for widget in (
            self.operator_input,
            self.antenna_input,
            self.source_select,
            self.preset_select,
            self.freq_input,
            self.srate_select,
            self.gain_slider,
            self.fft_select,
            self.integ_input,
            self.calib_select,
            self.load_input,
            self.target_file_select,
            self.output_input,
            self.btn_atualizar_arquivos,
            self.btn_calibracao,
            self.btn_unlock,
            self.btn_salvar_config,
            self.window_slider,
            self.clim_slider,
        ):
            widget.sizing_mode = "stretch_width"

        self.limites_pane.object = self._apply_backend_guards()
        self.configs_select.options = self._config_entries()

        self.controller: RFStreamController | None = None
        self._recorder: SdhdfRecorder | None = None
        self._callback = None
        self._unsubscribe = self.hub.subscribe(self._on_snapshot)

    # -- live data ---------------------------------------------------------

    def _baseline_window_label(self) -> str:
        """Texto do recorte máximo da baseline (min quando a janela é inteira)."""
        segundos = self._baseline_window_sec
        if segundos >= 60 and abs(segundos % 60) < 1e-6:
            return f"{segundos / 60:.0f} min"
        return f"{segundos:.0f} s"

    def _atualizar_dica_de_baseline(self) -> None:
        """Reescreve tooltip e dica do botão quando o recorte muda."""
        rotulo = self._baseline_window_label()
        self.btn_baseline_auto.description = (
            f"Mediana canal a canal do minuto mais baixo dos até {rotulo} "
            "de observação considerados, suavizada por Savitzky-Golay."
        )
        self.baseline_hint.object = (
            f"<span style='color:{PALETTE['texto_fraco']};font-size:10px'>"
            f"Capturar baseline: minuto mais baixo dos até {rotulo} de observação. "
            "A curva fica congelada até o próximo clique."
            "</span>"
        )

    def _frequency_axis(self, center_mhz: float, rate_mhz: float) -> np.ndarray:
        return np.linspace(
            center_mhz - rate_mhz / 2,
            center_mhz + rate_mhz / 2,
            self._fft_bins,
            dtype=np.float32,
        )

    def _on_snapshot(self, snapshot: SpectrumSnapshot) -> None:
        if snapshot.frequencies_mhz.size != self.fft_select.value:
            self._fft_bins = int(snapshot.frequencies_mhz.size)
            self._waterfall = np.full((_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32)
        self._freqs_mhz = np.asarray(snapshot.frequencies_mhz, dtype=np.float32)

        # A primeira integração depois de iniciar enquadra o gráfico nos dados
        # reais; as seguintes não mexem mais na escala.
        primeira = not self._history
        elapsed = time.monotonic() - self._elapsed_origin
        self._waterfall = np.roll(self._waterfall, -1, axis=0)
        self._waterfall[-1, :] = snapshot.power_db
        self._waterfall_times = np.roll(self._waterfall_times, -1)
        self._waterfall_times[-1] = elapsed

        self._history.append((elapsed, np.asarray(snapshot.power_db, dtype=np.float32)))
        self._push_waterfall()
        self._push_integrated(reescalar=primeira)

    def _push_waterfall(self) -> None:
        """Envia o waterfall no modo escolhido (raw ou calibrado)."""
        self.pipe_waterfall.send((self._freqs_mhz, self._waterfall_times, self.waterfall_data()))

    def waterfall_data(self) -> np.ndarray:
        """Matriz do waterfall em dB cru ou calibrado (T_A convertida em dB)."""
        matriz = self._waterfall
        calibracao = self._calibracao
        if (
            bool(self.chk_wf_calibrate.value)
            and calibracao is not None
            and calibracao.canais == matriz.shape[1]
        ):
            convertido = np.full(matriz.shape, np.nan, dtype=np.float32)
            for linha, dados in enumerate(matriz):
                if not np.isfinite(dados).any():
                    continue
                convertido[linha] = linear_para_db(calibracao.calibrar(dados))
            matriz = convertido
        # O clipping vale para o waterfall nos dois modos (cru e calibrado).
        return self._com_clipping(matriz)

    def _on_waterfall_toggle(self, event=None) -> None:
        """Redesenha o waterfall ao alternar raw/calibrado."""
        self._push_waterfall()

    def _on_clim_change(self, event=None) -> None:
        """Liga/desliga os limites automáticos da colobar."""
        self.clim_slider.disabled = bool(self.clim_auto.value)
        self._push_waterfall()

    def _sync_clim_slider(self, limites: tuple[float, float]) -> None:
        """Espelha os limites automáticos no slider, sem disparar redesenho."""
        baixo = max(-200.0, min(200.0, float(limites[0])))
        alto = max(-200.0, min(200.0, float(limites[1])))
        alvo = (round(baixo, 1), round(alto, 1))
        if self.clim_slider.disabled and np.allclose(self.clim_slider.value, alvo, atol=0.2):
            return
        self.clim_slider.disabled = True
        self.clim_slider.value = alvo

    # -- clipping (bandpass do primeiro minuto) ---------------------------

    def limpar_clipping(self) -> None:
        """Descarta a máscara de clipping (nova observação, nova FFT)."""
        self._clip_mask = None
        self._clip_origem = ""
        self.clip_pane.object = ""

    def _referencia_de_clipping(self) -> np.ndarray | None:
        """Bandpass de referência: mediana dos primeiros 60 s da observação."""
        if not self._history:
            return None
        inicio = self._history[0][0]
        linhas = [
            espectro
            for instante, espectro in self._history
            if instante <= inicio + _CLIP_REFERENCE_S
        ]
        if len(linhas) < 2:
            return None
        matriz = np.vstack(linhas)
        with np.errstate(invalid="ignore"):
            # A média dos primeiros segundos pode oscilar com o AGC; a mediana
            # canal a canal é o bandpass estável que o clipping precisa.
            return np.nanmedian(matriz, axis=0)

    def mascara_ativa(self) -> np.ndarray | None:
        """Máscara de canais válidos (``None`` com o clipping desligado).

        A referência é o bandpass do primeiro minuto; a máscara é calculada uma
        vez por observação e reaproveitada, para que o recorte não mude a cada
        integração.
        """
        if not bool(self.chk_clipping.value):
            return None
        if self._clip_mask is not None and self._clip_mask.size == self._fft_bins:
            return self._clip_mask
        referencia = self._referencia_de_clipping()
        if referencia is None or referencia.size != self._fft_bins:
            return None
        mascara = mascara_de_clipping(referencia, limite_db=self._clip_db)
        if not mascara.any():
            return None
        self._clip_mask = mascara
        self._clip_origem = f"bandpass dos primeiros {_CLIP_REFERENCE_S:.0f} s"
        descartados = int((~mascara).sum())
        self.clip_pane.object = (
            f"*Clipping ativo:* {descartados} de {mascara.size} canais fora de "
            f"±{self._clip_db:g} dB do {self._clip_origem}."
        )
        return mascara

    def _com_clipping(self, valores: np.ndarray) -> np.ndarray:
        """Aplica a máscara (NaN nos canais descartados) em 1D ou 2D."""
        dados = np.array(valores, copy=True)
        if dados.dtype.kind != "f":  # entradas inteiras (testes) viram float
            dados = dados.astype(float)
        mascara = self.mascara_ativa()
        if mascara is None or dados.shape[-1] != mascara.size:
            return dados
        # A cópia preserva o dtype do waterfall (float32): mascarar não precisa
        # custar uma matriz float64 nova a cada integração.
        dados[..., ~mascara] = np.nan
        return dados

    def _on_clipping_change(self, event=None) -> None:
        """Liga/desliga o clipping e redesenha os dois gráficos."""
        self._clip_db = abs(float(self.clip_input.value))
        self._clip_mask = None
        self._push_integrated(reescalar=True)
        self._push_waterfall()

    # -- espectro integrado (banda x janela temporal) ----------------------

    def _on_integration_change(self, event=None) -> None:
        """Recalcula o espectro integrado quando os controles mudam.

        Trocar métrica, janela, baseline, calibração, clipping ou marcas muda o
        conteúdo do gráfico; nesse caso a escala volta a se ajustar aos dados.
        """
        self._push_integrated(reescalar=True)

    def integrated_spectrum(self) -> tuple[np.ndarray, np.ndarray]:
        """Integra a banda inteira ao longo da janela temporal escolhida.

        A agregação no tempo segue o seletor *Estatística* (média ou mediana):
        a mediana descarta spikes de RFI, a média preserva o valor esperado.
        """
        freqs = np.asarray(self._freqs_mhz, dtype=float)
        window = float(self.window_slider.value)
        if self._history:
            newest = self._history[-1][0]
            cutoff = newest - window
            rows = [power for stamp, power in self._history if stamp >= cutoff]
        else:
            rows = []
        if not rows:
            rows = [np.zeros(self._fft_bins, dtype=np.float32)]
        matrix = np.vstack(rows)
        aggregator = np.nanmedian if self.stat_select.value == "Mediana" else np.nanmean
        return freqs, aggregator(matrix, axis=0)

    def spectrum_stats(self, power: np.ndarray) -> dict[str, float]:
        """Mínimo, mediana e máximo do espectro integrado.

        A baseline sai daqui de fora: com a captura congelada ela é um dado da
        sessão (``_baseline``) e não um valor recalculado a cada integração.
        """
        values = np.asarray(power, dtype=float)
        finite = values[np.isfinite(values)]
        if finite.size == 0:
            return {"min": 0.0, "median": 0.0, "max": 0.0}
        return {
            "min": float(finite.min()),
            "median": float(np.median(finite)),
            "max": float(finite.max()),
        }

    # -- calibração e baseline ---------------------------------------------

    def _atualizar_arquivos_alvo(self, event=None) -> None:
        """Recarrega a lista de HDF disponíveis para anexar."""
        raiz = Path(self._output_directory()).expanduser()
        opcoes: dict[str, str] = {"Novo arquivo (prefixo abaixo)": ""}
        if raiz.is_dir():
            for caminho in sorted(
                [*raiz.glob("*.hdf"), *raiz.glob("*.h5")],
                key=lambda item: item.stat().st_mtime,
                reverse=True,
            ):
                opcoes[caminho.name] = str(caminho)
        atual = self.target_file_select.value
        self.target_file_select.options = opcoes
        if atual not in opcoes.values():
            self.target_file_select.value = ""

    def _arquivo_da_observacao(self) -> tuple[Path, bool]:
        """Caminho de gravação e se ele deve ser anexado (resume)."""
        alvo = str(self.target_file_select.value or "")
        if alvo and Path(alvo).is_file():
            return Path(alvo), True
        return self._observation_path(), False

    def _provider(self):
        """Leitor SDHDF sob demanda (h5py fora do caminho de abertura)."""
        from radioastro.infrastructure.adapters.sdhdf_adapter import SdhdfProvider

        if not hasattr(self, "_sdhdf_provider"):
            self._sdhdf_provider = SdhdfProvider()
        return self._sdhdf_provider

    def _arquivos_por_modo(self, modos: set[str]) -> dict[str, Path]:
        """Arquivos mais recentes do diretório de observações por modo."""
        raiz = Path(self._output_directory()).expanduser()
        if not raiz.is_dir():
            return {}
        achados: dict[str, Path] = {}
        for caminho in sorted(
            [*raiz.glob("*.hdf"), *raiz.glob("*.h5")],
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        ):
            try:
                modo = str(self._provider().metadados(caminho).get("modo_observacao") or "").upper()
            except Exception:  # arquivo em gravação/corrompido
                continue
            if modo in modos and modo not in achados:
                achados[modo] = caminho
            if len(achados) == len(modos):
                break
        return achados

    def _on_carregar_calibracao(self, event=None) -> None:
        """Calibra com um HDF que já tem HOT+COLD, ou com dois arquivos."""
        raiz = Path(self._output_directory()).expanduser()
        arquivos = (
            sorted(
                [*raiz.glob("*.hdf"), *raiz.glob("*.h5")],
                key=lambda item: item.stat().st_mtime,
                reverse=True,
            )
            if raiz.is_dir()
            else []
        )

        calibracao: Calibracao | None = None
        origem = ""
        # 1) um único arquivo com calibração e astronomy juntos
        for caminho in arquivos:
            try:
                metadados = self._provider().metadados(caminho)
            except Exception:
                continue
            modos = set(metadados.get("modos") or [metadados.get("modo_observacao")])
            if {"HOT", "COLD"} <= {str(modo).upper() for modo in modos}:
                try:
                    calibracao = calibracao_do_arquivo(caminho)
                    origem = f"arquivo único `{caminho.name}`"
                    break
                except Exception:
                    continue

        # 2) dois arquivos separados (HOT e COLD mais recentes)
        if calibracao is None:
            por_modo = self._arquivos_por_modo({"HOT", "COLD"})
            if set(por_modo) == {"HOT", "COLD"}:
                try:
                    calibracao = calibracao_de_arquivos(por_modo["HOT"], por_modo["COLD"])
                    origem = f"HOT `{por_modo['HOT'].name}` · COLD `{por_modo['COLD'].name}`"
                except Exception as exc:
                    self.calib_pane.object = f"*Falha ao calibrar:* `{exc}`"

        if calibracao is None:
            self._calibracao = None
            self._sync_calibration_switches()
            if not origem:
                self.calib_pane.object = (
                    "*Grave observações HOT e COLD (podem estar no mesmo HDF) para calibrar.*"
                )
            if pn.state.notifications:
                pn.state.notifications.warning(
                    "Sem calibração: grave HOT e COLD antes de calibrar."
                )
            return

        self._calibracao = calibracao
        resumo = descrever(calibracao)
        self.calib_pane.object = f"{resumo['texto']}  \n{origem}"
        self._sync_calibration_switches()
        self._push_integrated(reescalar=True)
        self._push_waterfall()
        if pn.state.notifications:
            pn.state.notifications.success("Calibração carregada.")

    def calibracao_disponivel(self) -> bool:
        """Calibração carregada e modo SKY: habilita raw/calibrado nos gráficos."""
        return self._calibracao is not None and (str(self.calib_select.value).upper() == "SKY")

    def _sync_calibration_switches(self) -> None:
        """Habilita os switches só com calibração carregada em modo SKY."""
        disponivel = self.calibracao_disponivel()
        for widget in (self.chk_calibrate, self.chk_wf_calibrate):
            widget.disabled = not disponivel
            if not disponivel:
                widget.value = False

    def _on_calib_mode_change(self, event=None) -> None:
        """Calibrar só faz sentido em modo SKY (céu) com calibração carregada."""
        self._sync_calibration_switches()
        self._push_integrated()
        self._push_waterfall()

    def _on_capturar_baseline_auto(self, event=None) -> None:
        """Mediana do minuto mais baixo dos até 15 min de observação.

        A captura é um evento: a curva obtida aqui fica guardada em
        ``_baseline`` e só muda quando o botão é apertado de novo. Recalcular a
        cada integração fazia o traço "andar" junto com o céu e a subtração
        deixava de ser uma referência fixa.
        """
        baseline, inicio = baseline_do_minuto_mais_baixo(
            self._history,
            janela_max_sec=self._baseline_window_sec,
            segmento_sec=_BASELINE_SEGMENT_S,
        )
        if baseline is None:
            self.baseline_pane.object = "*Sem histórico suficiente para capturar a baseline.*"
            return
        baseline = np.asarray(baseline, dtype=float)
        # O histórico guarda dB cru; no modo calibrado a baseline acompanha a
        # mesma transformação do espectro (senão ela ficaria em outra escala).
        calibrado = self.calibracao_disponivel() and bool(self.chk_calibrate.value)
        if calibrado and self._calibracao is not None:
            if self._calibracao.canais != baseline.size:
                self.baseline_pane.object = (
                    f"*Calibração com {self._calibracao.canais} canais não casa com "
                    f"o espectro de {baseline.size}; recalibre com a mesma FFT.*"
                )
                return
            baseline = linear_para_db(self._calibracao.calibrar(baseline))
        self._baseline = baseline
        self._baseline_calibrada = calibrado
        self._baseline_origem = (
            f"minuto mais baixo a partir de {inicio:.0f} s "
            f"(recorte de {self._baseline_window_label()}, Savitzky-Golay)"
        )
        self.baseline_pane.object = (
            f"**Baseline capturada** ({self._baseline_origem}) · "
            f"nível {float(np.nanmedian(self._baseline)):.1f} dB"
        )
        self.chk_baseline.value = True
        self._push_integrated()

    def _on_autoescala(self, event=None) -> None:
        """Reenquadra o espectro nos dados atuais (uma vez, sem travar a escala)."""
        self._push_integrated(reescalar=True)

    def _stats_markdown(
        self, stats: dict[str, float], subtraindo: bool, unidade: str = "dB"
    ) -> str:
        cor = PALETTE["texto_suave"]
        sufixo = " *(baseline subtraída)*" if subtraindo else ""
        # Sem captura não existe baseline: o cartão mostra "—" em vez de um
        # número que parecia ter sido medido.
        nivel = stats.get("baseline")
        baseline = f"{nivel:.1f}" if nivel is not None else "—"
        return (
            f"<span style='color:{cor}'>"
            f"baseline <b>{baseline}</b> {unidade} · "
            f"min <b>{stats['min']:.1f}</b> · "
            f"mediana <b>{stats['median']:.1f}</b> · "
            f"max <b>{stats['max']:.1f}</b> {unidade}{sufixo}</span>"
        )

    def _push_integrated(self, *, reescalar: bool = False) -> None:
        """Aplica calibração, clipping e a baseline congelada; envia ao gráfico.

        A baseline não é recalculada aqui: ela existe só depois de um clique em
        *Capturar baseline* e fica fixa até o próximo clique (antes o arPLS era
        refeito a cada integração e a curva acompanhava o céu).

        A escala do gráfico também não é automática a cada integração: ela só é
        recalculada quando :meth:`_on_autoescala` é pedido (início da medida e
        clique nos toggles). Fora isso o zoom/pan do usuário manda.

        Args:
            reescalar: Reenquadra os eixos nos dados deste envio.
        """
        freqs, power = self.integrated_spectrum()
        subtraindo = bool(self.chk_baseline.value)

        valores = np.asarray(power, dtype=float)
        unidade = "dB"
        calibrado = bool(self.chk_calibrate.value) and self.calibracao_disponivel()
        if calibrado and self._calibracao is not None:
            if self._calibracao.canais != valores.size:
                self.calib_pane.object = (
                    f"*Calibração com {self._calibracao.canais} canais não casa com "
                    f"o espectro atual de {valores.size}; recalibre com a mesma FFT.*"
                )
                calibrado = False
            else:
                try:
                    # T_A em kelvin -> dB, a unidade das medidas no console
                    valores = linear_para_db(self._calibracao.calibrar(valores))
                except ValueError as exc:
                    self.calib_pane.object = f"*Falha ao calibrar:* `{exc}`"
                    calibrado = False

        # O clipping vale para o espectro e para a baseline: canais fora do
        # bandpass do primeiro minuto não entram em nenhuma das duas medidas.
        valores = self._com_clipping(valores)

        baseline = self.baseline_para(valores.size, calibrado=calibrado)
        # Depois de subtrair, o traço da baseline é o zero de referência.
        trace = None
        if baseline is not None:
            trace = np.zeros_like(valores) if subtraindo else baseline
            if subtraindo:
                valores = valores - baseline

        stats = self.spectrum_stats(valores)
        if baseline is not None:
            finitos = baseline[np.isfinite(baseline)]
            stats["baseline"] = float(np.median(finitos)) if finitos.size else 0.0
        self.stats_pane.object = self._stats_markdown(stats, subtraindo, unidade)
        # Um pedido pendente (início da medida, clique em toggle) vale para este
        # envio e é consumido aqui: os envios seguintes não mexem na escala.
        autoescala = bool(reescalar or self._escala_pendente)
        self._escala_pendente = False
        self.pipe_espectro.send(
            {
                "freqs": freqs,
                "valores": valores,
                "baseline_trace": trace,
                "stats": stats,
                "subtraindo": subtraindo and baseline is not None,
                "unidade": unidade,
                "calibrado": calibrado,
                "autoescala": autoescala,
            }
        )

    def baseline_para(self, canais: int, *, calibrado: bool | None = None) -> np.ndarray | None:
        """Baseline capturada aplicável a este espectro (``None`` se não houver).

        A curva é guardada na unidade em que foi capturada. Um espectro com
        outro número de canais (FFT trocada) ou na outra unidade (raw ↔
        calibrado) não pode usá-la: nesse caso o painel pede uma nova captura
        em vez de plotar uma reta em escala errada.
        """
        baseline = self._baseline
        if baseline is None:
            return None
        if calibrado is None:
            calibrado = bool(self.chk_calibrate.value) and self.calibracao_disponivel()
        if baseline.size != canais or bool(self._baseline_calibrada) != bool(calibrado):
            return None
        return baseline

    def _marcas_de_frequencia(self) -> list:
        """Linhas de referência do espectro: GNSS, ADS-B e faixa galáctica do HI."""
        if not self.chk_freq_marks.value:
            return []

        def vline(posicao: float, cor: str, estilo: str) -> hv.VLine:
            # Anotação com as kdims padrão: o HoloViews só sabe sobrepor
            # VLine/HLine a uma Curva quando ela não redefine as dimensões.
            return hv.VLine(posicao, label="").opts(color=cor, line_dash=estilo, line_width=1.0)

        marcas = [
            vline(frequencia, PALETTE["texto_fraco"], "dashed")
            for _rotulo, frequencia in (*_GNSS_LINES_MHZ, _ADSB_LINE_MHZ)
        ]
        hi_min, hi_max = _faixa_galactica_hi()
        marcas.extend(
            [
                vline(hi_min, _COR_MARROM, "solid"),
                vline(hi_max, _COR_MARROM, "solid"),
            ]
        )
        return marcas

    def _plot_espectro(self, data):
        dados = data
        if isinstance(dados, tuple):  # payload antigo (testes/retrocompatibilidade)
            freqs, valores = dados[0], dados[1]
            dados = {
                "freqs": freqs,
                "valores": valores,
                "baseline_trace": None,
                "stats": self.spectrum_stats(valores),
                "subtraindo": False,
                "unidade": "dB",
                "calibrado": False,
            }

        freqs = np.asarray(dados["freqs"], dtype=float)
        valores = np.asarray(dados["valores"], dtype=float)
        stats = dados["stats"]
        unidade = dados.get("unidade", "dB")
        subtraindo = bool(dados.get("subtraindo"))
        # ``framewise`` só liga no envio que pediu autoescala: com ele desligado
        # o HoloViews preserva o range atual, então zoom e pan sobrevivem às
        # integrações seguintes (antes cada frame reenquadrava o gráfico).
        autoescala = bool(dados.get("autoescala", True))

        # Sem captura não há traço de baseline: a curva é congelada no clique e
        # o gráfico não inventa uma para preencher a legenda.
        baseline = dados.get("baseline_trace")
        if baseline is not None:
            baseline = np.asarray(baseline, dtype=float)
            if baseline.size != valores.size:
                baseline = None

        suavizada = suavizar_savitzky(valores)

        titulo = "Espectro Integrado"
        if dados.get("calibrado"):
            titulo += " · calibrado (dB)"
        elif subtraindo:
            titulo += " (baseline subtraída)"

        # Título em esmeralda quando a baseline foi subtraída.
        hooks = [apply_plot_theme, self._hook_autoescala]
        if subtraindo:
            hooks.insert(1, _titulo_esmeralda)

        curva = hv.Curve(
            (freqs, valores),
            kdims=_SPECTRUM_KDIMS,
            vdims=_SPECTRUM_VDIMS,
            label=f"Métrica ({self.stat_select.value})",
        ).opts(
            color=PALETTE["acento_1"],
            title=titulo,
            xlabel="Frequência (MHz)",
            ylabel=(
                "Potência calibrada (dB)" if dados.get("calibrado") else f"Potência ({unidade})"
            ),
            # axiswise evita o compartilhamento de ranges entre plots do console
            axiswise=True,
            # Escala fixa: o reenquadramento é feito pelo hook de autoescala,
            # que só age no envio que o pediu (zoom/pan ficam livres).
            framewise=False,
            responsive=True,
            min_height=500,
            show_grid=True,
            tools=_SPECTRUM_TOOLS,
            active_tools=["wheel_zoom"],
            hooks=hooks,
            default_tools=["save"],
        )
        if freqs.size < 2:
            return curva

        def linha(
            altura: float,
            cor: str,
            estilo: str,
            rotulo: str,
            alpha: float = 1.0,
        ):
            return hv.Curve(
                ([float(freqs[0]), float(freqs[-1])], [altura, altura]),
                kdims=_SPECTRUM_KDIMS,
                vdims=_SPECTRUM_VDIMS,
                label=rotulo,
            ).opts(
                color=cor,
                line_dash=estilo,
                alpha=alpha,
                line_width=1.2,
            )

        # Baseline contínua em azul e métrica suavizada (Savitzky-Golay) em um
        # tom mais escuro da cor da métrica.
        camadas: list = []
        if baseline is not None:
            camadas.append(
                hv.Curve(
                    (freqs, baseline),
                    kdims=_SPECTRUM_KDIMS,
                    vdims=_SPECTRUM_VDIMS,
                    label="Baseline",
                ).opts(color=PALETTE["baseline"], line_width=1.6)
            )
        traco_suavizado = hv.Curve(
            (freqs, suavizada),
            kdims=_SPECTRUM_KDIMS,
            vdims=_SPECTRUM_VDIMS,
            label="Espectro suavizado",
        ).opts(
            color=PALETTE["suavizada"],
            line_width=1.4,
        )

        camadas.extend(
            [
                traco_suavizado,
                linha(stats["min"], PALETTE["minimo"], "dotted", "Mínimo", 0.9),
                linha(stats["max"], PALETTE["maximo"], "dotted", "Máximo", 0.9),
                curva,
            ]
        )
        camadas = self._marcas_de_frequencia() + camadas
        # O reenquadramento pedido neste envio é aplicado pelo hook, não por
        # ``ylim``: um ``ylim`` fixo faria o HoloViews reaplicar a faixa em toda
        # integração, desfazendo qualquer zoom do usuário.
        if autoescala:
            self._ranges_pedidas = self._ranges_do_espectro(freqs, valores, baseline, suavizada)
        return hv.Overlay(camadas).opts(
            axiswise=True,
            framewise=False,
            responsive=True,
            min_height=500,
            show_grid=True,
            show_legend=True,
            legend_position="bottom",
            legend_cols=5,
            title=titulo,
            xlabel="Frequência (MHz)",
            ylabel=(
                "Potência calibrada (dB)" if dados.get("calibrado") else f"Potência ({unidade})"
            ),
            tools=_SPECTRUM_TOOLS,
            active_tools=["wheel_zoom"],
            hooks=hooks,
            default_tools=["save"],
        )

    def _ranges_do_espectro(
        self,
        freqs: np.ndarray,
        valores: np.ndarray,
        baseline: np.ndarray | None,
        suavizada: np.ndarray,
    ) -> tuple[tuple[float, float], tuple[float, float]] | None:
        """Faixa ``(x, y)`` que reenquadra o espectro nos dados atuais."""
        eixo_x = np.asarray(freqs, dtype=float)
        if not np.isfinite(eixo_x).any() or eixo_x.size < 2:
            return None
        x0, x1 = float(np.nanmin(eixo_x)), float(np.nanmax(eixo_x))
        if not x1 > x0:
            return None
        series = [valores, suavizada] + ([baseline] if baseline is not None else [])
        limites = self._adaptive_ylim(series)
        if limites is None:
            return None
        return (x0, x1), limites

    def _hook_autoescala(self, plot, element) -> None:
        """Reenquadra o plot uma única vez, quando o envio pediu autoescala.

        Roda a cada frame (é um hook do HoloViews), mas só age quando há um
        pedido pendente em :attr:`_ranges_pedidas`; nos demais frames os eixos
        ficam exatamente como o usuário deixou no zoom/pan.
        """
        limites = self._ranges_pedidas
        if limites is None:
            return
        self._ranges_pedidas = None
        (x0, x1), (y0, y1) = limites
        estado = plot.state
        for eixo, inicio, fim in (
            (estado.x_range, x0, x1),
            (estado.y_range, y0, y1),
        ):
            if hasattr(eixo, "start"):
                eixo.start, eixo.end = inicio, fim

    @staticmethod
    def _robust_limits(
        values: Any, *, low_pct: float = 1.0, high_pct: float = 99.0, pad: float = 0.08
    ) -> tuple[float, float] | None:
        """Faixa de cor robusta (delegada a ``application.spectra``).

        Mantida como método para que a análise offline e os testes continuem
        usando o mesmo ponto de entrada do painel ao vivo.
        """
        return limites_robustos(values, low_pct=low_pct, high_pct=high_pct, pad=pad)

    @staticmethod
    def _adaptive_ylim(
        series: list[np.ndarray],
    ) -> tuple[float, float] | None:
        """Faixa vertical adaptativa, preservando as linhas do espectro.

        Robusta a picos isolados (um canal de DC não achata a escala), mas o
        teto vem da curva suavizada: percentis 1/99 puros cortavam o topo da
        linha de 21 cm, que ocupa poucos canais de 4096.

        ``series`` chega como ``[espectro, espectro_suavizado, baseline?]``.
        """
        if not series:
            return None
        valores = np.asarray(series[0], dtype=float)
        suavizada = np.asarray(series[1], dtype=float) if len(series) > 1 else None
        return limites_do_espectro(valores, suavizada=suavizada)

    def _plot_waterfall(self, data):
        freqs, times, matrix = data
        # Eixos degenerados (antes da primeira integração) fariam o hv.Image
        # dividir por zero ao calcular a densidade da grade.
        f_low, f_high = float(freqs[0]), float(freqs[-1])
        t_low, t_high = float(times[0]), float(times[-1])
        if f_high <= f_low:
            f_low, f_high = f_low - 0.5, f_high + 0.5
        if t_high <= t_low:
            t_low, t_high = t_low, t_low + 1.0
        switch = getattr(self, "chk_wf_calibrate", None)
        calibrado = bool(switch and switch.value)
        opcoes: dict[str, Any] = {
            "cmap": "viridis",
            "colorbar": True,
            "title": "Waterfall · calibrado (dB)" if calibrado else "Waterfall",
            "axiswise": True,
            "tools": _PLOT_TOOLS,
            "active_tools": ["wheel_zoom"],
            "responsive": True,
            "min_height": 600,
            "hooks": [apply_plot_theme],
        }
        # Sem ``clim`` o Bokeh escala pela matriz inteira e um único pico de LO no
        # centro achata todo o resto, o que aparece como faixas "curvas" no
        # waterfall. ``clim=None`` não é aceito pelo parâmetro, então só entra
        # quando há dado finito.
        auto = self.clim_auto.value
        if auto:
            limites = self._robust_limits(matrix)
            if limites is not None:
                opcoes["clim"] = limites
                self._sync_clim_slider(limites)
        else:
            baixo, alto = (float(v) for v in self.clim_slider.value)
            if alto > baixo:
                opcoes["clim"] = (baixo, alto)
        return hv.Image(
            matrix,
            bounds=(f_low, t_low, f_high, t_high),
            kdims=_WATERFALL_KDIMS,
            vdims=_WATERFALL_VDIMS,
        ).opts(**opcoes)

    # -- commands ----------------------------------------------------------

    def selected_target(self) -> str:
        """Target rfstream correspondente à fonte escolhida na interface."""
        label = str(self.source_select.value or "")
        return self._source_targets.get(label, "fake://")

    def selected_kind(self) -> str:
        """Tipo da fonte escolhida (``fake``, ``uhd``, ``rtlsdr-host``...).

        Olha o target, não o rótulo: um target digitado à mão no
        ``settings.toml`` também precisa ser reconhecido.
        """
        target = self.selected_target()
        for source in self._sources:
            if source.target == target:
                return source.kind
        if target.startswith("uhd://"):
            return "uhd"
        if target.startswith("tcp://"):
            return "rtlsdr-host"
        return "fake" if target.startswith("fake://") else ""

    def validated_sample_rate(self) -> float:
        """Taxa escolhida em MHz, recusando o que a fonte não entrega.

        Returns:
            A taxa em MHz, pronta para virar ``sample_rate_hz``.

        Raises:
            ValueError: Se um RTL-SDR foi escolhido com taxa acima do teto.
        """
        rate = float(self.srate_select.value)
        _freq_min, _freq_max, taxa_max = self._backend_limits()
        if rate > taxa_max:
            nome = _BACKEND_LABELS.get(self.selected_kind(), self.selected_kind() or "backend")
            raise ValueError(
                f"{nome} aceita no máximo {taxa_max:.1f} MS/s "
                f"(pedido: {rate:.1f} MHz). Reduza a taxa ou escolha outro backend."
            )
        return rate

    def validated_center_frequency(self) -> float:
        """Frequência central em MHz, respeitando a faixa de sintonia do backend.

        Raises:
            ValueError: Se o centro pedido está fora da faixa do backend.
        """
        centro = float(self.freq_input.value)
        freq_min, freq_max, _taxa_max = self._backend_limits()
        if not freq_min <= centro <= freq_max:
            nome = _BACKEND_LABELS.get(self.selected_kind(), self.selected_kind() or "backend")
            raise ValueError(
                f"{centro:.1f} MHz está fora da faixa do {nome} "
                f"({freq_min:.0f}–{freq_max:.0f} MHz)."
            )
        return centro

    def _backend_limits(self) -> tuple[float, float, float]:
        """``(freq_min, freq_max, taxa_max)`` do backend selecionado."""
        return BACKEND_LIMITS.get(self.selected_kind(), BACKEND_LIMITS["fake"])

    def _rotulos_das_fontes(
        self, sources: list[RFSource] | None, configured: str | None
    ) -> tuple[dict[str, str], str]:
        """Opções do seletor com rótulos curtos e o rótulo do target configurado."""
        brutos = source_options(sources, configured)
        opcoes: dict[str, str] = {}
        for rotulo, target in brutos.items():
            curto = _rotulo_curto(rotulo)
            if curto in opcoes and opcoes[curto] != target:
                curto = f"{curto} ({target})"
            opcoes[curto] = target
        valor = next((rotulo for rotulo, target in opcoes.items() if target == configured), None)
        return opcoes, valor or next(iter(opcoes))

    def _rate_options(self, valor: float | None = None) -> list[float]:
        """Taxas que o backend atual entrega, preservando a escolhida.

        Cada backend tem sua escada: o RTL-SDR para em 3,2 MS/s e o USRP usa as
        metades de 25 MS/s (25, 12,5) e as pares usuais. Um valor vindo de
        configuração/TOML entra na lista em vez de o seletor ficar sem opção
        selecionada — era o que fazia os campos parecerem vazios ao carregar.
        """
        _freq_min, _freq_max, taxa_max = self._backend_limits()
        base = USRP_RATE_OPTIONS_MHZ if self.selected_kind() == "uhd" else SAMPLE_RATE_OPTIONS_MHZ
        opcoes = {taxa for taxa in base if taxa <= taxa_max}
        if valor is not None and 0 < float(valor) <= taxa_max:
            opcoes.add(float(valor))
        return sorted(opcoes) or [taxa_max]

    def _apply_backend_guards(self) -> str:
        """Ajusta os limites dos widgets ao backend e devolve um resumo legível."""
        freq_min, freq_max, taxa_max = self._backend_limits()
        self.freq_input.start = freq_min
        self.freq_input.end = freq_max
        centro = float(self.freq_input.value)
        if not freq_min <= centro <= freq_max:
            self.freq_input.value = min(max(centro, freq_min), freq_max)
        self.srate_select.options = self._rate_options(float(self.srate_select.value))
        if float(self.srate_select.value) > taxa_max:
            self.srate_select.value = self.srate_select.options[-1]
        self._sync_presets()
        nome = _BACKEND_LABELS.get(self.selected_kind(), self.selected_kind() or "fonte")
        return (
            f"*{nome}: {freq_min:.0f}–{freq_max:.0f} MHz · até {taxa_max:.1f} MS/s*"
            f"  \n`{self.selected_target()}`"
        )

    # -- conjuntos curados por backend -------------------------------------

    def presets_do_backend(self) -> dict[str, PresetRF]:
        """Conjuntos curados disponíveis para a fonte escolhida (rótulo → preset)."""
        return {preset.rotulo: preset for preset in _PRESETS.get(self.selected_kind(), ())}

    def _sync_presets(self) -> None:
        """Refaz a lista de conjuntos quando o backend muda (sem perder a escolha)."""
        opcoes: dict[str, str] = {"Personalizado": ""}
        opcoes.update({rotulo: rotulo for rotulo in self.presets_do_backend()})
        atual = str(self.preset_select.value or "")
        self.preset_select.options = opcoes
        self.preset_select.value = atual if atual in opcoes.values() else ""

    def _on_preset_change(self, event=None) -> None:
        """Aplica frequência e taxa do conjunto curado escolhido."""
        rotulo = str(self.preset_select.value or "")
        preset = self.presets_do_backend().get(rotulo)
        if preset is None:
            return
        freq_min, freq_max, taxa_max = self._backend_limits()
        if not freq_min <= preset.frequencia_mhz <= freq_max:
            self.preset_select.value = ""
            if pn.state.notifications:
                pn.state.notifications.warning(
                    f"{preset.nome} está fora da faixa do backend escolhido."
                )
            return
        if preset.taxa_mhz > taxa_max:
            self.preset_select.value = ""
            if pn.state.notifications:
                pn.state.notifications.warning(
                    f"{preset.nome} pede {preset.taxa_mhz:g} MS/s; este backend "
                    f"aceita até {taxa_max:g} MS/s."
                )
            return

        self.freq_input.value = float(preset.frequencia_mhz)
        self.srate_select.options = self._rate_options(float(preset.taxa_mhz))
        self.srate_select.value = float(preset.taxa_mhz)
        if pn.state.notifications:
            detalhe = f" — {preset.nota}" if preset.nota else ""
            pn.state.notifications.info(f"{preset.nome}{detalhe}")

    def _on_source_change(self, event=None) -> None:
        """Reaplica os guards de frequência/taxa ao trocar de backend."""
        resumo = self._apply_backend_guards()
        self.limites_pane.object = resumo
        if pn.state.notifications:
            pn.state.notifications.info(resumo.replace("*", "").replace("`", ""))

    # -- observação importada (TOML) ---------------------------------------

    def _select_target(self, target: str) -> None:
        """Seleciona o rótulo cuja fonte aponta para ``target``."""
        for label, value in self._source_targets.items():
            if value == target:
                self.source_select.value = label
                return
        label = f"Configurado ({target})"
        self._source_targets[label] = target
        self.source_select.options = list(self._source_targets)
        self.source_select.value = label

    def _parse_toml(self, raw) -> dict[str, Any] | None:
        """Decodifica o upload do ``FileInput`` (bytes) em um dicionário."""
        if not raw:
            return None
        try:
            return tomllib.loads(raw.decode("utf-8") if isinstance(raw, bytes) else str(raw))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
            if pn.state.notifications:
                pn.state.notifications.error(f"TOML inválido: {exc}")
            return None

    def _on_load_observation(self, event=None) -> None:
        """Carrega um TOML (observação ou configuração completa).

        Travar os parâmetros é opcional: ligado serve para gravar dados SKY e
        calibração do mesmo experimento, desligado serve para editar/ajustar a
        sequência carregada.
        """
        data = self._parse_toml(getattr(event, "new", None))
        if data is None:
            return
        travar = bool(self.chk_lock_import.value)
        self._apply_loaded_settings(data, lock=travar)
        self.settings = {**self.settings, **data}
        self.output_dir.object = f"**Destino:** `{self._output_directory()}`"
        # o controlador guarda publish_hz/history_rows/timeout: descarta o atual
        # para que a sequência carregada valha na próxima conexão
        if self.controller is not None and not self.controller.running:
            self.controller.close()
            self.controller = None
        if pn.state.notifications:
            pn.state.notifications.success(
                "Observação carregada: parâmetros travados, só o modo é editável."
                if travar
                else "Configuração carregada: sequência completa pronta para aquisição."
            )

    def _apply_loaded_settings(self, data: dict[str, Any], *, lock: bool) -> None:
        """Repassa os valores do TOML para os widgets (sem abrir hardware)."""
        self._aplicar_configuracao(data)
        self._loaded_settings = data
        self.limites_pane.object = self._apply_backend_guards()
        self._lock_parameters(locked=lock)

    def _aplicar_configuracao(self, data: dict[str, Any]) -> None:
        """Aplica todos os campos conhecidos de uma configuração aos widgets.

        É o único ponto de leitura de configuração: a observação avulsa (TOML do
        rfstream) e a configuração salva da suíte passam por aqui, com a mesma
        lista de campos. Antes cada carregador tinha a sua própria cópia e os
        parâmetros de análise (métrica, janela de integração, baseline, marcas
        de frequência e limites da colobar) só existiam no sentido
        widget → arquivo: salvavam, mas não voltavam.
        """
        operator = data.get("operator", {})
        instrument = data.get("instrument", {})
        processing = data.get("processing", {})
        rfstream = data.get("rfstream", {})
        output = data.get("output", {})

        if operator.get("name"):
            self.operator_input.value = str(operator["name"])
        if operator.get("antenna"):
            self.antenna_input.value = str(operator["antenna"])
        if rfstream.get("target"):
            self._select_target(str(rfstream["target"]))
        if "frequency_mhz" in instrument:
            self.freq_input.value = float(instrument["frequency_mhz"])
        if "sample_rate_mhz" in instrument:
            taxa = float(instrument["sample_rate_mhz"])
            self.srate_select.options = self._rate_options(taxa)
            self.srate_select.value = taxa
        if "gain_db" in instrument:
            self.gain_slider.value = int(instrument["gain_db"])
        if "fft_bins" in processing:
            canais = int(processing["fft_bins"])
            self.fft_select.options = _fft_options(canais)
            self.fft_select.value = canais
        if "integration_time_sec" in processing:
            self.integ_input.value = float(processing["integration_time_sec"])
        if processing.get("window"):
            self._window = str(processing["window"])
        if processing.get("calibration_mode"):
            self.calib_select.value = str(processing["calibration_mode"])
        if "remove_dc" in processing:
            self.chk_remove_dc.value = bool(processing["remove_dc"])
        if "clip_enabled" in processing:
            self.chk_clipping.value = bool(processing["clip_enabled"])
        if "clip_db" in processing:
            self._clip_db = abs(float(processing["clip_db"]))
            self.clip_input.value = self._clip_db

        # -- parâmetros de análise (espectro integrado e waterfall) ---------
        if "integration_window_sec" in processing:
            janela = float(processing["integration_window_sec"])
            self.window_slider.value = int(
                min(self.window_slider.end, max(self.window_slider.start, round(janela)))
            )
        if processing.get("statistics") in self.stat_select.options:
            self.stat_select.value = str(processing["statistics"])
        if "baseline_subtract" in processing:
            self.chk_baseline.value = bool(processing["baseline_subtract"])
        if "freq_marks" in processing:
            self.chk_freq_marks.value = bool(processing["freq_marks"])
        if "baseline_window_sec" in processing:
            self._baseline_window_sec = min(
                _BASELINE_MAX_WINDOW_S,
                max(_BASELINE_SEGMENT_S, float(processing["baseline_window_sec"])),
            )
            self._atualizar_dica_de_baseline()
        if "clim_auto" in processing:
            self.clim_auto.value = bool(processing["clim_auto"])
        if "clim_db" in processing:
            limites = [float(valor) for valor in processing["clim_db"]][:2]
            if len(limites) == 2 and limites[1] > limites[0]:
                self.clim_slider.value = (
                    max(self.clim_slider.start, limites[0]),
                    min(self.clim_slider.end, limites[1]),
                )
                self.clim_slider.disabled = bool(self.clim_auto.value)

        # -- saída ----------------------------------------------------------
        if output.get("filename_prefix"):
            self.output_input.value = str(output["filename_prefix"])
        if output.get("directory"):
            self.settings = {
                **self.settings,
                "output": {**self.settings.get("output", {}), "directory": output["directory"]},
            }
        if output.get("target_file"):
            alvo = Path(str(output["target_file"])).expanduser()
            if alvo.is_file():
                opcoes = dict(self.target_file_select.options)
                opcoes.setdefault(alvo.name, str(alvo))
                self.target_file_select.options = opcoes
                self.target_file_select.value = str(alvo)
        self.output_dir.object = f"**Destino:** `{self._output_directory()}`"
        self.limites_pane.object = self._apply_backend_guards()

    def _lock_parameters(self, locked: bool) -> None:
        """Trava tudo menos o modo de observação (sky/cold/warm/hot)."""
        for widget in (
            self.source_select,
            self.btn_scan,
            self.preset_select,
            self.freq_input,
            self.srate_select,
            self.gain_slider,
            self.fft_select,
            self.integ_input,
            self.chk_remove_dc,
            self.output_input,
            self.load_input,
        ):
            widget.disabled = locked
        self.calib_select.disabled = False
        self.btn_unlock.visible = locked

    def _on_unlock_observation(self, event=None) -> None:
        """Devolve a edição dos parâmetros sem perder a sequência carregada."""
        self._lock_parameters(locked=False)
        if pn.state.notifications:
            pn.state.notifications.info("Parâmetros liberados para edição.")

    def _start_source_scan(self) -> None:
        """Dispara a varredura do rfstream e arma a coleta do resultado."""
        refresh_sources(self.settings)
        self._arm_source_poll()

    def _arm_source_poll(self) -> None:
        """Cria o polling que aplica o resultado da varredura quando ele chega."""
        if pn.state.curdoc is None:
            return
        self._poll_deadline = time.monotonic() + SOURCE_SCAN_TIMEOUT_S
        if self._sources_callback is not None:
            return
        self._sources_callback = pn.state.add_periodic_callback(self._sync_sources, period=500)

    def _stop_source_poll(self) -> None:
        """Encerra o polling da descoberta e libera o botão de varredura."""
        if self._sources_callback is not None:
            self._sources_callback.stop()
            self._sources_callback = None
        self.btn_scan.loading = False

    def _sync_sources(self) -> None:
        """Aplica o último resultado da descoberta ao seletor de fontes."""
        sources = cached_sources()
        if sources is None or sources_version() == self._sources_version:
            # Nada novo ainda: espera, mas não para sempre — uma varredura
            # travada não pode deixar o botão girando indefinidamente.
            if time.monotonic() < self._poll_deadline:
                return
            self._stop_source_poll()
            return
        configured = self.selected_target()
        self._sources = sources
        self._source_targets, rotulo = self._rotulos_das_fontes(sources, configured)
        self.source_select.options = list(self._source_targets)
        self.source_select.value = rotulo
        self._sources_version = sources_version()
        self._stop_source_poll()
        self.limites_pane.object = self._apply_backend_guards()
        if pn.state.notifications:
            remotas = sum(1 for fonte in sources if fonte.kind != "fake")
            pn.state.notifications.info(
                f"{len(sources)} fonte(s) RF disponível(is), {remotas} além da simulação."
            )

    def _on_scan_sources(self, event=None) -> None:
        """Rede, UHD e RTL-SDR: pede uma varredura nova ao rfstream.

        A varredura (rede local, UHD e SSH) roda numa thread do adaptador, então
        o clique responde na hora: o botão fica em ``loading`` e o resultado
        entra por :meth:`_sync_sources` assim que a thread publicar.
        """
        self.btn_scan.loading = True
        refresh_sources(self.settings)
        self._arm_source_poll()

    def _controller_for_target(self) -> RFStreamController:
        target = self.selected_target()
        if self.controller is not None and self.controller.config.target == target:
            return self.controller
        if self.controller is not None:
            self.controller.close()
        rf = self.settings.get("rfstream", {})
        self.controller = RFStreamController(
            RFStreamConfig(
                target=target,
                publish_hz=float(rf.get("publish_hz", 5.0)),
                history_rows=int(rf.get("history_rows", 300)),
                timeout=float(rf.get("control_timeout", 2.0)),
            ),
            hub=self.hub,
        )
        return self.controller

    def _status_markdown(self) -> str:
        if self.controller is None:
            return "**Sem controlador.**"
        status = self.controller.status()
        state = str(status.get("state") or "idle")
        if state.lower() in {"streaming", "running", "acquiring"}:
            # Em aquisição o estado aparece em verde esmeralda
            state_md = f"<span style='color:{PALETTE['sucesso']};font-weight:600'>{state}</span>"
        else:
            state_md = f"`{state}`"
        lines = [
            f"**Estado:** {state_md}",
            f"**Fonte:** `{status.get('source')}`",
        ]
        if "center_frequency_mhz" in status:
            lines.append(
                f"**Centro:** {status['center_frequency_mhz']:.3f} MHz · "
                f"**Taxa:** {status['sample_rate_mhz']:.3f} MS/s · "
                f"**Ganho:** {status.get('gain')}"
            )
            lines.append(
                f"**Amostras:** {status.get('samples_received', 0):,} · "
                f"**Pacotes perdidos:** {status.get('lost_packets', 0)}"
            )
        if status.get("overflows"):
            # Overflow não interrompe a medida: a integração incompleta é
            # descartada e o rfstream é reconfigurado automaticamente.
            lines.append(
                f"<span style='color:{PALETTE['secundaria']}'>"
                f"**Overflows:** {status['overflows']} · "
                f"retomadas: {status.get('recovered', 0)}</span>"
            )
        if status.get("error"):
            lines.append(
                f"<span style='color:{PALETTE['perigo']}'>**Erro:** {status['error']}</span>"
            )
        return "  \n".join(lines)

    def _gravacao_markdown(self) -> str:
        """Arquivo SDHDF em gravação e quantas integrações já entraram."""
        gravador = self._recorder
        caminho = getattr(gravador, "path", None)
        if gravador is None or caminho is None:
            return ""
        return (
            f"**Gravando:** `{Path(caminho).name}` · "
            f"{getattr(gravador, 'rows_written', 0)} integrações"
        )

    def _observacao_markdown(self) -> str:
        """Última mensagem da observação + status + arquivo, sempre juntos.

        Antes o cartão era reescrito a cada *poll* só com o estado: a mensagem
        de início e o nome do arquivo desapareciam no primeiro ciclo (o painel
        parecia mostrar sempre a informação anterior). Agora o texto é composto
        de novo a partir do estado atual a cada atualização.
        """
        partes = []
        if self._obs_mensagem:
            partes.append(self._obs_mensagem)
        gravacao = self._gravacao_markdown()
        if gravacao:
            partes.append(gravacao)
        partes.append(self._status_markdown())
        return "  \n".join(partes)

    def _rt_status_markdown(self) -> str:
        """Uma linha de estado para a aba Tempo Real (sem comandos)."""
        if self.controller is None:
            # Sem controlador ainda há o que contar: a última mensagem e o
            # arquivo em gravação continuam válidos para quem olha a aba.
            partes = [self._obs_mensagem] if self._obs_mensagem else []
            gravacao = self._gravacao_markdown()
            if gravacao:
                partes.append(gravacao)
            return "  \n".join(partes) if partes else "*Sem aquisição em andamento.*"
        status = self.controller.status()
        estado = str(status.get("state") or "idle")
        cor = (
            PALETTE["sucesso"]
            if estado.lower() in {"streaming", "running", "acquiring"}
            else PALETTE["texto_suave"]
        )
        partes = [f"<span style='color:{cor};font-weight:600'>{estado}</span>"]
        if "center_frequency_mhz" in status:
            partes.append(f"{status['center_frequency_mhz']:.3f} MHz")
            partes.append(f"{status['sample_rate_mhz']:.3f} MS/s")
        gravador = self._recorder
        caminho = getattr(gravador, "path", None)
        if caminho is not None:
            partes.append(f"`{Path(caminho).name}` · {gravador.rows_written} integrações")
        return " · ".join(partes)

    def _refresh_status(self) -> None:
        """Atualiza os cartões de status com o estado mais recente.

        Chamado logo depois de cada comando (conectar/configurar/iniciar/parar)
        e pelo *poll*: o painel nunca fica um passo atrás do controlador.
        """
        agora = datetime.now().strftime("%H:%M:%S")
        hardware = (
            f"{self._status_markdown()}  \n<span style='font-size:10px'>atualizado {agora}</span>"
        )
        if hardware != self.hardware_status.object:
            self.hardware_status.object = hardware
        observacao = self._observacao_markdown()
        if observacao != self.obs_status.object:
            self.obs_status.object = observacao
        tempo_real = self._rt_status_markdown()
        if tempo_real != self.rt_status.object:
            self.rt_status.object = tempo_real

    def _on_checar(self, event=None) -> None:
        self._sync_sources()
        self._arm_source_poll()
        self.btn_checar.loading = True
        try:
            self._controller_for_target().connect()
            self._obs_mensagem = "**Control plane conectado.**"
            self._refresh_status()
            self.btn_iniciar.disabled = False
            if pn.state.notifications:
                pn.state.notifications.success("Control plane conectado.")
        except RFStreamError as exc:
            self.hardware_status.object = f"**Falha:** {exc}"
            if pn.state.notifications:
                pn.state.notifications.error(str(exc))
        finally:
            self.btn_checar.loading = False

    def _on_iniciar(self, event=None) -> None:
        if self.controller is not None and self.controller.running:
            return
        self.btn_iniciar.loading = True
        try:
            controller = self._controller_for_target()
            processing = self._effective_processing()
            taxa_mhz = self.validated_sample_rate()
            centro_mhz = self.validated_center_frequency()
            controller.configure(
                center_frequency_hz=centro_mhz * 1e6,
                sample_rate_hz=taxa_mhz * 1e6,
                gain=float(self.gain_slider.value),
                fft_size=int(self.fft_select.value),
                integration_s=float(self.integ_input.value),
                window=str(processing.get("window", self._window)),
                remove_dc=bool(self.chk_remove_dc.value),
            )
            self._fft_bins = int(self.fft_select.value)
            self._freqs_mhz = self._frequency_axis(centro_mhz, taxa_mhz)
            # Nova observação: zera waterfall/histórico
            self._elapsed_origin = time.monotonic()
            self._waterfall_times = np.zeros(_WATERFALL_ROWS, dtype=np.float32)
            self._waterfall = np.full((_WATERFALL_ROWS, self._fft_bins), np.nan, dtype=np.float32)
            self._history.clear()
            self.limpar_clipping()
            # A primeira integração da nova medida reenquadra o espectro.
            self._escala_pendente = True
            path, anexando = self._arquivo_da_observacao()
            self._recorder = _recorder_class()(
                path,
                channels=self._fft_bins,
                center_frequency_hz=centro_mhz * 1e6,
                sample_rate_hz=taxa_mhz * 1e6,
                gain=float(self.gain_slider.value),
                metadata={
                    "operador": self.operator_input.value,
                    "antena": self.antenna_input.value,
                    "modo_observacao": self.calib_select.value,
                    "tempo_integracao_sec": float(self.integ_input.value),
                    "fonte": self.selected_target(),
                },
                resume=anexando,
            )
            self._recorder.open()
            controller.start(self._recorder)
            self._sync_controles_de_aquisicao(adquirindo=True)
            acao = "Anexando a" if anexando else "Gravando"
            self._obs_mensagem = f"**Observação iniciada** ({acao.lower()} `{path.name}`)."
            # Status imediato: o cartão já mostra o estado real da aquisição no
            # mesmo clique, sem esperar o próximo ciclo de *poll*.
            self._refresh_status()
            self._callback = pn.state.add_periodic_callback(self._poll, period=200)
            if pn.state.notifications:
                pn.state.notifications.success(f"Observação iniciada: {path.name}")
        except (RFStreamError, OSError, ValueError) as exc:
            self._recorder = None
            self._obs_mensagem = (
                f"<span style='color:{PALETTE['perigo']}'>**Falha ao iniciar:** {exc}</span>"
            )
            self._refresh_status()
            if pn.state.notifications:
                pn.state.notifications.error(str(exc))
        finally:
            self.btn_iniciar.loading = False

    def _poll(self) -> None:
        if self.controller is None:
            return
        try:
            self.controller.poll()
        except Exception as exc:
            self._obs_mensagem = (
                f"<span style='color:{PALETTE['perigo']}'>**Erro de aquisição:** {exc}</span>"
            )
            self._on_parar()
            return
        # Um único ponto de escrita: estado, arquivo e integrações saem sempre
        # do mesmo instante (antes, cada cartão era escrito em ordem diferente).
        self._refresh_status()
        if self.controller.status().get("error"):
            self._on_parar()

    def _sync_controles_de_aquisicao(self, *, adquirindo: bool) -> None:
        """Espelha o estado dos comandos nas duas abas.

        *Iniciar* existe só no Painel de Controle; *Parar* aparece também na
        aba Tempo Real (``btn_parar_rt``), então os dois botões precisam seguir
        o mesmo estado para não oferecer um comando que não vale.
        """
        self.btn_iniciar.disabled = adquirindo
        for botao in (self.btn_parar, self.btn_parar_rt):
            botao.disabled = not adquirindo

    def _on_parar(self, event=None) -> None:
        if self._callback is not None:
            self._callback.stop()
            self._callback = None
        if self.controller is None:
            self._sync_controles_de_aquisicao(adquirindo=False)
            return
        try:
            self.controller.poll()
            self.controller.stop()
            rows = self._recorder.rows_written if self._recorder else 0
            path = self._recorder.path if self._recorder else None
            self._obs_mensagem = f"**Aquisição encerrada.** {rows} integrações gravadas" + (
                f" em `{path.name}`." if path else "."
            )
            if pn.state.notifications:
                pn.state.notifications.success("Arquivo SDHDF finalizado.")
        except Exception as exc:
            self._obs_mensagem = (
                f"<span style='color:{PALETTE['perigo']}'>**Erro ao parar:** {exc}</span>"
            )
        finally:
            self._recorder = None
            self._sync_controles_de_aquisicao(adquirindo=False)
            self._refresh_status()

    def _on_salvar(self, event=None) -> None:
        target = save_settings(self._settings_payload(), self._settings_path)
        self.settings = load_settings(self._settings_path)
        self.output_dir.object = f"**Destino:** `{self._output_directory()}`"
        self.configs_select.options = self._config_entries()
        if pn.state.notifications:
            pn.state.notifications.success(f"Configurações salvas em {target.name}.")

    def _settings_payload(self) -> dict[str, Any]:
        """Configuração atual da suíte, preservando as seções desconhecidas."""
        settings: dict[str, Any] = {
            section: dict(values) for section, values in self.settings.items()
        }
        settings["operator"] = {
            "name": self.operator_input.value,
            "antenna": self.antenna_input.value,
        }
        settings["instrument"] = {
            "frequency_mhz": float(self.freq_input.value),
            "sample_rate_mhz": float(self.srate_select.value),
            "gain_db": int(self.gain_slider.value),
        }
        settings["processing"] = {
            **settings.get("processing", {}),
            "fft_bins": int(self.fft_select.value),
            "integration_time_sec": float(self.integ_input.value),
            "calibration_mode": self.calib_select.value,
            "window": self._effective_processing().get("window", self._window),
            "remove_dc": bool(self.chk_remove_dc.value),
            "baseline_window_sec": float(self._baseline_window_sec),
            "clip_enabled": bool(self.chk_clipping.value),
            "clip_db": float(self._clip_db),
        }
        settings["rfstream"] = {
            **settings.get("rfstream", {}),
            "target": self.selected_target(),
        }
        settings["output"] = {
            **settings.get("output", {}),
            "filename_prefix": self.output_input.value or "obs",
        }
        return settings

    # -- configurações da suíte (nome + timestamp) -------------------------

    def _configs_dir(self) -> Path:
        """Pasta das configurações da suíte (``data/configs``)."""
        pasta = get_data_dir() / "configs"
        pasta.mkdir(parents=True, exist_ok=True)
        return pasta

    def _config_entries(self) -> dict[str, Path]:
        """Rótulo ``nome · timestamp`` → arquivo, do mais recente ao mais antigo."""
        entradas: dict[str, Path] = {}
        for path in sorted(self._configs_dir().glob("*.toml"), reverse=True):
            nome, _, carimbo = path.stem.partition("__")
            rotulo = f"{nome} · {carimbo}" if carimbo else path.stem
            entradas[rotulo] = path
        return entradas

    def _abrir_configuracoes(self, event=None) -> None:
        """Abre o painel do cogwheel (salvar/carregar configurações)."""
        self.configs_select.options = self._config_entries()
        self.config_status.object = (
            "*Nenhuma configuração salva ainda.*" if not self.configs_select.options else ""
        )
        self.config_overlay.css_classes = ["config-overlay"]

    def _fechar_configuracoes(self, event=None) -> None:
        """Fecha o painel de configurações."""
        self.config_overlay.css_classes = ["config-overlay", "config-hidden"]

    def _salvar_config_nomeada(self, event=None) -> None:
        """Grava a configuração atual como ``nome__timestamp.toml``."""
        nome = str(self.config_nome.value or "").strip()
        if not nome:
            self.config_status.object = (
                f"<span style='color:{PALETTE['perigo']}'>Informe um nome.</span>"
            )
            return
        slug = re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-") or "config"
        carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
        destino = self._configs_dir() / f"{slug}__{carimbo}.toml"
        save_settings(self._settings_payload(), destino)
        self.settings = load_settings(self._settings_path)
        rotulo = f"{slug} · {carimbo}"
        self.configs_select.options = self._config_entries()
        self.configs_select.value = rotulo
        self.config_status.object = f"**Salvo:** `{destino.name}`"
        if pn.state.notifications:
            pn.state.notifications.success(f"Configuração salva em {destino.name}.")

    def _carregar_config_nomeada(self, event=None) -> None:
        """Aplica aos widgets uma configuração salva da suíte."""
        path = self._config_entries().get(str(self.configs_select.value))
        if path is None:
            self.config_status.object = "*Selecione uma configuração salva.*"
            return
        data = load_settings(path)
        # A configuração da suíte é a base nova: sem isso o destino da gravação
        # e as seções não editáveis continuavam vindo do settings anterior e o
        # painel parecia não ter carregado.
        self.settings = data
        self._loaded_settings = None
        self._aplicar_config_suite(data)
        self.output_dir.object = f"**Destino:** `{self._output_directory()}`"
        # handle do controlador guarda publish_hz/timeout: descarta
        if self.controller is not None and not self.controller.running:
            self.controller.close()
            self.controller = None
        self.config_status.object = f"**Carregada:** `{path.name}`"
        for callback in self._settings_listeners:
            try:
                callback(data)
            except Exception:  # uma aba com problema não trava o carregamento
                logger.exception("Falha ao aplicar a configuração em uma aba")
        if pn.state.notifications:
            pn.state.notifications.success(f"Configuração {path.name} carregada.")

    def add_settings_listener(self, callback: Any) -> None:
        """Registra ``callback(settings)`` para quando uma configuração for carregada."""
        self._settings_listeners.append(callback)

    def _aplicar_config_suite(self, data: dict[str, Any]) -> None:
        """Repassa uma configuração da suíte para os widgets, sem travar nada."""
        self._aplicar_configuracao(data)

    # -- helpers -----------------------------------------------------------

    def _effective_processing(self) -> dict[str, Any]:
        """Processamento em vigor: o do TOML carregado, senão o das configurações."""
        if self._loaded_settings:
            return dict(self._loaded_settings.get("processing", {}))
        return dict(self.settings.get("processing", {}))

    def _output_directory(self) -> Path:
        configured = self.settings.get("output", {}).get("directory")
        if configured:
            path = Path(str(configured)).expanduser()
            # Caminho relativo é resolvido na raiz do projeto: o serviço pode
            # ser iniciado de qualquer diretório e "data/observations" precisa
            # apontar sempre para o mesmo lugar.
            if not path.is_absolute():
                path = get_project_root() / path
            try:
                path.mkdir(parents=True, exist_ok=True)
                return path
            except OSError as exc:
                # Destino de produção fora do alcance do processo não pode
                # derrubar o painel na construção: cai para a pasta padrão.
                logger.warning(
                    "destino %s inacessível (%s); usando %s", path, exc, get_observations_dir()
                )
        return get_observations_dir()

    def _observation_path(self) -> Path:
        prefix = (self.output_input.value or "obs").strip().strip("/")
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self._output_directory() / f"{prefix}_{stamp}.hdf"

    def close(self) -> None:
        """Release the worker and the hub subscription."""
        if self._callback is not None:
            self._callback.stop()
            self._callback = None
        self._unsubscribe()
        if self.controller is not None:
            self.controller.close()
            self.controller = None

    # -- layout ------------------------------------------------------------

    def get_layout(self) -> pn.Column:
        def box(title: str, *items, width: int = 260) -> pn.Column:
            """Área delimitada da coluna de parâmetros (uma caixa por bloco)."""
            return pn.Column(
                pn.pane.HTML(
                    "<div class='font-display text-[10px] uppercase font-bold text-amber-500 "
                    "tracking-[0.18em] mb-2 border-b border-white/5 pb-1'>" + title + "</div>",
                    margin=(0, 0, 4, 0),
                ),
                *items,
                css_classes=["param-box"],
                width=width,
                margin=(0, 0, 0, 0),
            )

        # Os blocos de parâmetros ficam em linha e quebram em quantas linhas
        # couberem; a área de gráficos ocupa a linha inferior inteira.
        blocos = pn.FlexBox(
            box("Identificação", self.operator_input, self.antenna_input),
            box(
                "Observação",
                self.calib_select,
                pn.pane.HTML(
                    "<div class='text-[10px] uppercase font-semibold text-slate-500 "
                    "tracking-wider mt-2 mb-1'>Observação avançada (TOML)</div>",
                    margin=(0, 0, 0, 0),
                ),
                self.load_input,
                self.chk_lock_import,
                self.btn_unlock,
                pn.pane.HTML(
                    "<div class='text-[10px] uppercase font-semibold text-slate-500 "
                    "tracking-wider mt-2 mb-1'>Calibração (HOT/COLD)</div>",
                    margin=(0, 0, 0, 0),
                ),
                self.btn_calibracao,
                self.calib_pane,
            ),
            box(
                "Fonte RF",
                self.source_select,
                pn.Row(
                    self.btn_scan,
                    self.limites_pane,
                    sizing_mode="stretch_width",
                    align="center",
                ),
                width=320,
            ),
            box(
                "Frontend RF",
                self.preset_select,
                self.freq_input,
                self.srate_select,
                self.gain_slider,
            ),
            box(
                "Backend Digital",
                self.fft_select,
                self.integ_input,
                self.chk_remove_dc,
            ),
            box(
                "Registro (SDHDF)",
                self.target_file_select,
                self.btn_atualizar_arquivos,
                self.output_input,
                self.output_dir,
            ),
            sizing_mode="stretch_width",
            styles={"gap": "12px", "align-items": "flex-start"},
        )

        titulo_status = (
            "<h3 class='font-display text-amber-500 font-bold tracking-widest "
            "uppercase text-sm mb-4 border-b border-amber-500/20 pb-2'>"
        )
        status = pn.Row(
            pn.Column(
                pn.pane.HTML(
                    titulo_status + "Status do Control Plane</h3>",
                    margin=(0, 0, 10, 0),
                ),
                self.hardware_status,
                self.btn_checar,
                css_classes=["param-box"],
                width=320,
            ),
            pn.Column(
                pn.pane.HTML(
                    titulo_status + "Status da Observação</h3>",
                    margin=(0, 0, 10, 0),
                ),
                self.obs_status,
                pn.Row(self.btn_iniciar, self.btn_parar),
                css_classes=["param-box"],
                width=320,
            ),
            sizing_mode="stretch_width",
        )

        return pn.Column(
            pn.pane.HTML(
                "<h3 class='font-display text-slate-200 font-bold tracking-widest "
                "uppercase text-sm mb-3 border-b border-white/10 pb-2'>"
                "Painel de Controle · ajustes</h3>",
                margin=(0, 0, 6, 0),
            ),
            blocos,
            pn.Spacer(height=10),
            status,
            pn.Spacer(height=10),
            pn.pane.Markdown(
                f"<span style='color:{PALETTE['texto_fraco']};font-size:11px'>"
                "Waterfall, espectro integrado e comandos de análise ficam na aba "
                "<b>Tempo Real</b>.</span>",
                margin=(0, 0, 6, 0),
            ),
            self.btn_config_open,
            self.config_overlay,
            sizing_mode="stretch_width",
        )

    def get_realtime_layout(self) -> pn.Column:
        """Aba Tempo Real: só os gráficos vivos e os comandos de análise."""
        espectro = hv.DynamicMap(self._plot_espectro, streams=[self.pipe_espectro])
        waterfall = hv.DynamicMap(self._plot_waterfall, streams=[self.pipe_waterfall])
        return pn.Column(
            pn.pane.HTML(
                "<h3 class='font-display text-slate-200 font-bold tracking-widest "
                "uppercase text-sm mb-2 border-b border-white/10 pb-2'>Tempo Real</h3>",
                margin=(0, 0, 6, 0),
            ),
            pn.Row(
                self.rt_status,
                self.btn_parar_rt,
                sizing_mode="stretch_width",
                align="center",
                styles={"gap": "12px"},
            ),
            pn.Spacer(height=6),
            pn.Column(
                pn.Row(
                    self.chk_wf_calibrate,
                    self.clim_auto,
                    self.clim_slider,
                    sizing_mode="stretch_width",
                    align="center",
                ),
                pn.Row(
                    self.chk_clipping,
                    self.clip_input,
                    self.clip_pane,
                    sizing_mode="stretch_width",
                    align="center",
                ),
                pn.pane.HoloViews(waterfall, sizing_mode="stretch_width", min_height=600),
                css_classes=["science-panel"],
                sizing_mode="stretch_width",
            ),
            pn.Spacer(height=8),
            pn.Column(
                pn.Row(
                    self.window_slider,
                    self.stat_select,
                    self.chk_baseline,
                    self.chk_calibrate,
                    self.btn_autoescala,
                    sizing_mode="stretch_width",
                    align="center",
                ),
                pn.Row(
                    self.btn_baseline_auto,
                    self.chk_freq_marks,
                    sizing_mode="stretch_width",
                    align="center",
                ),
                self.baseline_hint,
                self.baseline_pane,
                self.stats_pane,
                pn.pane.HoloViews(espectro, sizing_mode="stretch_width", min_height=500),
                css_classes=["science-panel"],
                sizing_mode="stretch_width",
            ),
            sizing_mode="stretch_width",
        )
