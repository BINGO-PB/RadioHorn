"""Painel de Controle da Observação."""

from __future__ import annotations

import os
import logging
import threading
from datetime import datetime
import panel as pn
from radioastro.application.observation_service import ObservationService
from radioastro.domain.shared.paths import get_observation_filepath
from radioastro.domain.instrument.models import MINIHORN

pn.extension(notifications=True)

logger = logging.getLogger(__name__)


# -------------------------
# Helpers TOML
# -------------------------

def load_toml_config(filepath: str) -> dict:
    """Carrega as configurações de um arquivo TOML simples."""
    if not os.path.exists(filepath):
        return {}
    settings = {}
    current_section = None
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or line.startswith(";"):
                    continue
                if line.startswith("[") and line.endswith("]"):
                    current_section = line[1:-1].strip()
                    settings[current_section] = {}
                elif "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip()
                    if (val.startswith('"') and val.endswith('"')) or \
                       (val.startswith("'") and val.endswith("'")):
                        val = val[1:-1]
                    elif val.lower() == "true":
                        val = True
                    elif val.lower() == "false":
                        val = False
                    else:
                        try:
                            val = float(val) if "." in val else int(val)
                        except ValueError:
                            pass
                    if current_section:
                        settings[current_section][key] = val
                    else:
                        settings[key] = val
    except Exception:
        pass
    return settings


def save_toml_config(settings: dict, filepath: str) -> None:
    """Salva um dicionário de configurações em formato TOML."""
    lines = []
    for k, v in settings.items():
        if not isinstance(v, dict):
            if isinstance(v, str):
                lines.append(f'{k} = "{v}"')
            elif isinstance(v, bool):
                lines.append(f'{k} = {"true" if v else "false"}')
            elif isinstance(v, (int, float)):
                lines.append(f'{k} = {v}')
    for section_name, section_dict in settings.items():
        if isinstance(section_dict, dict):
            if lines:
                lines.append("")
            lines.append(f"[{section_name}]")
            for k, v in section_dict.items():
                if isinstance(v, str):
                    lines.append(f'{k} = "{v}"')
                elif isinstance(v, bool):
                    lines.append(f'{k} = {"true" if v else "false"}')
                elif isinstance(v, (int, float)):
                    lines.append(f'{k} = {v}')
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# -------------------------
# ControlPanel
# -------------------------

class ControlPanel:

    def __init__(self) -> None:
        # Arquivo na raiz do projeto — integração back e front
        self.config_file = "settings.toml"
        self.settings    = load_toml_config(self.config_file)

        self._service      = None
        self._thread_parar = None

        # Extrai valores com fallbacks seguros
        op_conf    = self.settings.get("operator",   {})
        inst_conf  = self.settings.get("instrument", {})
        proc_conf  = self.settings.get("processing", {})
        out_conf   = self.settings.get("output",     {})

        op_name    = op_conf.get("name",              "Raphael")
        ant_name   = op_conf.get("antenna",           "Minihorn-01")
        freq_mhz   = inst_conf.get("frequency_mhz",   1420.0)
        srate_mhz  = inst_conf.get("sample_rate_mhz", 2.0)
        gain_db    = inst_conf.get("gain_db",          40)
        fft_bins   = proc_conf.get("fft_bins",         1024)
        integ_sec  = proc_conf.get("integration_time_sec", 1.0)
        calib_mode = proc_conf.get("calibration_mode", "SKY")
        file_prefix= out_conf.get("filename_prefix",  "observation")

        # --- Formulário de Parâmetros ---
        self.operator_input = pn.widgets.TextInput(
            name="Operador", value=op_name, placeholder="Nome do operador"
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena / Receptor", value=ant_name, placeholder="Minihorn-01"
        )
        self.freq_input = pn.widgets.FloatInput(
            name="Frequência Central (MHz)", value=freq_mhz,
            step=0.1, start=100.0, end=2000.0
        )
        self.srate_select = pn.widgets.Select(
            name="Taxa de Amostragem (MHz)",
            options=[1.0, 2.0, 2.4, 3.2], value=srate_mhz
        )
        self.gain_slider = pn.widgets.IntSlider(
            name="Ganho RF (dB)", start=0, end=50,
            value=int(gain_db), step=1
        )
        self.fft_select = pn.widgets.Select(
            name="Canais FFT",
            options=[256, 512, 1024, 2048, 4096], value=int(fft_bins)
        )
        self.integ_input = pn.widgets.FloatInput(
            name="Tempo de Integração (s)", value=integ_sec,
            step=0.1, start=0.1, end=60.0
        )
        self.calib_select = pn.widgets.Select(
            name="Modo de Calibração",
            options=["SKY", "COLD", "WARM", "HOT"], value=calib_mode
        )
        self.btn_salvar_config = pn.widgets.Button(
            name="💾 Salvar Configurações", button_type="primary", width=280
        )

        # --- DummySource toggle ---
        self.dummy_toggle = pn.widgets.Toggle(
            name  = "🧪 Usar fonte simulada (DummySource) — Desativado 🔴",
            value = False,
            width = 400
        )

        # --- Status do Hardware ---
        self.hardware_status = pn.pane.Markdown("🔴 **Hardware não verificado**")
        self.btn_checar = pn.widgets.Button(
            name="🔄 Verificar Conexão", button_type="light", width=280
        )

        # --- Arquivo de saída ---
        self.filepath_input = pn.widgets.TextInput(
            name        = "📁 Arquivo de saída",
            value       = get_observation_filepath(),
            placeholder = "caminho/para/arquivo.h5",
            width       = 400
        )

        # --- Controle da Observação ---
        self.btn_iniciar = pn.widgets.Button(
            name="▶️ Iniciar Observação", button_type="success", width=200,
            disabled=True
        )
        self.btn_parar = pn.widgets.Button(
            name="⏹️ Parar Observação", button_type="danger", width=200,
            disabled=True
        )
        self.obs_status = pn.pane.Markdown("⏸️ **Aguardando início**")
        self.obs_info   = pn.pane.Markdown("")

        # --- Callbacks ---
        self.btn_checar.on_click(self._on_checar)
        self.btn_iniciar.on_click(self._on_iniciar)
        self.btn_parar.on_click(self._on_parar)
        self.btn_salvar_config.on_click(self._salvar_config_callback)
        self.dummy_toggle.param.watch(self._on_toggle_dummy, "value")

    # -------------------------
    # Config
    # -------------------------

    def _salvar_config_callback(self, event) -> None:
        """Salva os parâmetros do formulário no arquivo settings.toml."""
        try:
            settings_to_save = {
                "operator": {
                    "name":    self.operator_input.value,
                    "antenna": self.antenna_input.value
                },
                "instrument": {
                    "frequency_mhz":   float(self.freq_input.value),
                    "sample_rate_mhz": float(self.srate_select.value),
                    "gain_db":         int(self.gain_slider.value)
                },
                "processing": {
                    "fft_bins":             int(self.fft_select.value),
                    "integration_time_sec": float(self.integ_input.value),
                    "calibration_mode":     self.calib_select.value
                },
                "output": {
                    "filename_prefix": self.filepath_input.value
                }
            }
            save_toml_config(settings_to_save, self.config_file)
            pn.state.notifications.success("✅ Configurações salvas em settings.toml!")
        except Exception as e:
            pn.state.notifications.error(f"Erro ao salvar configurações: {str(e)}")

    # -------------------------
    # Hardware
    # -------------------------

    def _on_toggle_dummy(self, event) -> None:
        if event.new:
            self.dummy_toggle.name      = "🧪 Usar fonte simulada (DummySource) — Ativado 🟢"
            self.hardware_status.object = "🟢 **Fonte simulada (DummySource) pronta**"
            self.btn_iniciar.disabled   = False
        else:
            self.dummy_toggle.name      = "🧪 Usar fonte simulada (DummySource) — Desativado 🔴"
            self.hardware_status.object = "🔴 **Hardware não verificado**"
            self.btn_iniciar.disabled   = True

    def _on_checar(self, event) -> None:
        """Verifica conexão com o hardware real."""
        self.btn_checar.loading = True
        if self.dummy_toggle.value:
            self.hardware_status.object = "🟢 **Fonte simulada (DummySource) pronta**"
            self.btn_iniciar.disabled   = False
        else:
            try:
                from radioastro.infrastructure.adapters.sdr_adapter import USRPProvider
                usrp = USRPProvider(
                    freq_center = self.freq_input.value * 1e6,
                    sample_rate = self.srate_select.value * 1e6,
                    gain        = float(self.gain_slider.value)
                )
                if usrp.esta_conectado():
                    self.hardware_status.object = "🟢 **USRP Conectado**"
                    self.btn_iniciar.disabled   = False
                else:
                    self.hardware_status.object = "🔴 **USRP Não Encontrado** — verifique o cabo e o driver"
                    self.btn_iniciar.disabled   = True
            except Exception as e:
                self.hardware_status.object = f"🔴 **Erro: {str(e)}**"
                self.btn_iniciar.disabled   = True
        self.btn_checar.loading = False

    # -------------------------
    # Observação
    # -------------------------

    def _on_iniciar(self, event) -> None:
        """Inicia a observação via ObservationService com parâmetros do formulário."""
        # Salva config antes de iniciar
        self._salvar_config_callback(None)

        # Gera novo filepath com timestamp atual
        self.filepath_input.value = get_observation_filepath()

        self.btn_iniciar.disabled = True
        self.btn_parar.disabled   = False
        self.obs_status.object    = "🟡 **Capturando...**"
        self.obs_info.object      = ""

        try:
            # Usa os valores do formulário em vez dos valores fixos do MINIHORN
            self._service = ObservationService(
                filepath         = self.filepath_input.value,
                sample_rate      = self.srate_select.value * 1e6,
                center_freq      = self.freq_input.value * 1e6,
                fft_size         = int(self.fft_select.value),
                integration      = int(self.integ_input.value * self.srate_select.value * 1e6 / self.fft_select.value),
                use_dummy_source = self.dummy_toggle.value,
            )
            self._service.iniciar()
            self.obs_info.object = f"📁 Salvando em: `{self.filepath_input.value}`"

        except Exception as e:
            logger.error(f"Erro ao iniciar: {e}")
            self.obs_info.object      = f"🔴 **Erro ao iniciar: {str(e)}**"
            self.btn_iniciar.disabled = False
            self.btn_parar.disabled   = True
            self.obs_status.object    = "🔴 **Erro ao iniciar**"

    def _on_parar(self, event) -> None:
        """Para a observação com segurança em thread separada."""
        self.btn_parar.loading = True
        self.obs_status.object = "🟠 **Encerrando...**"

        self._thread_parar = threading.Thread(
            target=self._parar_service, daemon=True
        )
        self._thread_parar.start()

    def _parar_service(self) -> None:
        """Para o serviço e atualiza a interface."""
        try:
            if self._service:
                waterfall = self._service.parar()
                if waterfall is not None:
                    n_espectros = waterfall.shape[0]
                    self.obs_info.object = (
                        f"✅ Observação salva em `{self.filepath_input.value}`\n\n"
                        f"📊 **{n_espectros} espectros** capturados | "
                        f"**{waterfall.shape[1]} canais**"
                    )
                else:
                    self.obs_info.object = "⚠️ Nenhum espectro capturado."
        except Exception as e:
            logger.error(f"Erro ao parar observação: {e}")
            self.obs_info.object = f"🔴 **Erro ao parar: {str(e)}**"
        finally:
            self.btn_iniciar.disabled = False
            self.btn_parar.disabled   = True
            self.btn_parar.loading    = False
            self.obs_status.object    = "⏸️ **Observação encerrada**"

    # -------------------------
    # Layout
    # -------------------------

    def get_layout(self) -> pn.Row:
        sidebar = pn.Card(
            self.operator_input,
            self.antenna_input,
            pn.layout.Divider(),
            self.freq_input,
            self.srate_select,
            self.gain_slider,
            pn.layout.Divider(),
            self.fft_select,
            self.integ_input,
            self.calib_select,
            pn.layout.Divider(),
            self.btn_salvar_config,
            title="⚙️ Parâmetros de Aquisição",
            header_background="#2c3e50",
            header_color="white",
            collapsible=False,
            width=320
        )

        main_content = pn.Column(
            pn.pane.Markdown("# 🎙️ Controle de Observação"),
            pn.Row(
                pn.Card(
                    self.dummy_toggle,
                    self.hardware_status,
                    self.btn_checar,
                    title="📡 Status do Hardware",
                    header_background="#2c3e50",
                    header_color="white",
                    collapsible=False,
                    width=400
                ),
                pn.Card(
                    self.filepath_input,
                    self.obs_status,
                    self.obs_info,
                    pn.Row(self.btn_iniciar, self.btn_parar),
                    title="🎙️ Status da Observação",
                    header_background="#2c3e50",
                    header_color="white",
                    collapsible=False,
                    width=500
                )
            ),
            pn.layout.Divider(),
            pn.Card(
                pn.pane.Markdown(
                    "### Fluxo de Dados ao Vivo\n"
                    "*(Aguardando o início da observação para renderizar "
                    "os gráficos de Espectro e Waterfall...)*"
                ),
                title="📊 Espectro e Waterfall",
                header_background="#2c3e50",
                header_color="white",
                collapsible=False,
                sizing_mode="stretch_width"
            ),
            sizing_mode="stretch_width"
        )

        return pn.Row(sidebar, main_content, sizing_mode="stretch_width")