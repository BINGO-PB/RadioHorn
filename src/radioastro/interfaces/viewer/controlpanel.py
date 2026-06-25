"""Painel de Controle da Observação."""

from __future__ import annotations

import os
import threading
import panel as pn
from radioastro.infrastructure.adapters.sdr_adapter import USRPProvider, USRPStatus
from radioastro.domain.instrument.models import MINIHORN

pn.extension(notifications=True)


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
                    
                    # Tenta remover aspas de strings
                    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                        val = val[1:-1]
                    elif val.lower() == "true":
                        val = True
                    elif val.lower() == "false":
                        val = False
                    else:
                        try:
                            if "." in val:
                                val = float(val)
                            else:
                                val = int(val)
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
    # Primeiro escreve valores globais
    for k, v in settings.items():
        if not isinstance(v, dict):
            if isinstance(v, str):
                lines.append(f'{k} = "{v}"')
            elif isinstance(v, bool):
                lines.append(f'{k} = {"true" if v else "false"}')
            elif isinstance(v, (int, float)):
                lines.append(f'{k} = {v}')
    
    # Depois escreve as seções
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


class ControlPanel:

    def __init__(self) -> None:
        self.config_file = "settings.toml"
        self.settings = load_toml_config(self.config_file)
        
        # Extrai valores com fallbacks seguros
        op_conf     = self.settings.get("operator", {})
        inst_conf   = self.settings.get("instrument", {})
        proc_conf   = self.settings.get("processing", {})
        out_conf    = self.settings.get("output", {})
        
        op_name     = op_conf.get("name", "Raphael")
        ant_name    = op_conf.get("antenna", "Minihorn-01")
        
        freq_mhz    = inst_conf.get("frequency_mhz", 1420.0)
        srate_mhz   = inst_conf.get("sample_rate_mhz", 2.0)
        gain_db     = inst_conf.get("gain_db", 40)
        
        fft_bins    = proc_conf.get("fft_bins", 1024)
        integ_sec   = proc_conf.get("integration_time_sec", 1.0)
        calib_mode  = proc_conf.get("calibration_mode", "SKY")
        
        file_prefix = out_conf.get("filename_prefix", "observation")

        self.usrp             = USRPProvider(
            freq_center = freq_mhz * 1e6,
            sample_rate = srate_mhz * 1e6,
            gain        = float(gain_db)
        )
        self._observando      = False
        self._thread_captura  = None

        # --- Status do Hardware ---
        self.hardware_status = pn.pane.Markdown(
            self._checar_hardware()
        )
        self.btn_checar = pn.widgets.Button(
            name="Verificar Conexão", button_type="light", width=280
        )

        # --- Controle da Observação ---
        self.btn_iniciar = pn.widgets.Button(
            name="Iniciar Observação", button_type="success", width=135,
            disabled=not self.usrp.esta_conectado()
        )
        self.btn_parar = pn.widgets.Button(
            name="Parar Observação", button_type="danger", width=135,
            disabled=True
        )
        self.obs_status = pn.pane.Markdown("**Aguardando início**")

        # --- Formulário de Parâmetros ---
        self.operator_input = pn.widgets.TextInput(
            name="Operador", value=op_name, placeholder="Nome do operador"
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena / Receptor", value=ant_name, placeholder="Minihorn-01"
        )
        self.freq_input = pn.widgets.FloatInput(
            name="Frequência Central (MHz)", value=freq_mhz, step=0.1, start=100.0, end=2000.0
        )
        self.srate_select = pn.widgets.Select(
            name="Taxa de Amostragem (MHz)", options=[1.0, 2.0, 2.4, 3.2], value=srate_mhz
        )
        self.gain_slider = pn.widgets.IntSlider(
            name="Ganho RF (dB)", start=0, end=50, value=int(gain_db), step=1
        )
        self.fft_select = pn.widgets.Select(
            name="Canais FFT", options=[256, 512, 1024, 2048, 4096], value=int(fft_bins)
        )
        self.integ_input = pn.widgets.FloatInput(
            name="Tempo de Integração (s)", value=integ_sec, step=0.1, start=0.1, end=60.0
        )
        self.calib_select = pn.widgets.Select(
            name="Modo de Calibração", options=["SKY", "COLD", "WARM", "HOT"], value=calib_mode
        )
        self.output_input = pn.widgets.TextInput(
            name="Prefixo do Arquivo de Saída", value=file_prefix, placeholder="observation"
        )
        
        self.btn_salvar_config = pn.widgets.Button(
            name="Salvar Configurações", button_type="primary", width=280
        )

        # --- Callbacks ---
        self.btn_checar.on_click(self._on_checar)
        self.btn_iniciar.on_click(self._on_iniciar)
        self.btn_parar.on_click(self._on_parar)
        self.btn_salvar_config.on_click(self._salvar_config_callback)

    def _checar_hardware(self) -> str:
        """Verifica se o USRP está conectado e retorna o texto de status."""
        if self.usrp.esta_conectado():
            return "**USRP/RTLSDR Conectado**"
        else:
            return "**Dispositivo Não Encontrado** — operando em modo simulação/desconectado"

    def _on_checar(self, event) -> None:
        """Verifica a conexão com o hardware."""
        self.btn_checar.loading  = True
        self.hardware_status.object = self._checar_hardware()
        self.btn_iniciar.disabled = not self.usrp.esta_conectado()
        self.btn_checar.loading  = False

    def _salvar_config_callback(self, event) -> None:
        """Salva os parâmetros do formulário no arquivo settings.toml."""
        try:
            settings_to_save = {
                "operator": {
                    "name": self.operator_input.value,
                    "antenna": self.antenna_input.value
                },
                "instrument": {
                    "frequency_mhz": float(self.freq_input.value),
                    "sample_rate_mhz": float(self.srate_select.value),
                    "gain_db": int(self.gain_slider.value)
                },
                "processing": {
                    "fft_bins": int(self.fft_select.value),
                    "integration_time_sec": float(self.integ_input.value),
                    "calibration_mode": self.calib_select.value
                },
                "output": {
                    "filename_prefix": self.output_input.value
                }
            }
            save_toml_config(settings_to_save, self.config_file)
            pn.state.notifications.success("Configurações salvas em settings.toml com sucesso!")
        except Exception as e:
            pn.state.notifications.error(f"Erro ao salvar configurações: {str(e)}")

    def _on_iniciar(self, event) -> None:
        """Inicia a observação em uma thread separada."""
        self._salvar_config_callback(None)
        
        # Atualiza o hardware com os parâmetros do formulário
        self.usrp._freq_center = self.freq_input.value * 1e6
        self.usrp._sample_rate = self.srate_select.value * 1e6
        self.usrp._gain        = float(self.gain_slider.value)

        self._observando = True
        self.btn_iniciar.disabled   = True
        self.btn_parar.disabled     = False
        self.obs_status.object      = "**Capturando...**"

        self._thread_captura = threading.Thread(
            target=self._loop_captura, daemon=True
        )
        self._thread_captura.start()

    def _loop_captura(self) -> None:
        """Loop de captura que roda em background."""
        try:
            self.usrp.ligar()
            fft_size = int(self.fft_select.value)
            while self._observando:
                self.usrp.capturar_amostras(fft_size)
                # Todo: enviar para WaterfallProcessor e HDF5Provider
        except Exception as e:
            pn.state.notifications.error(f"Erro na captura: {str(e)}")
        finally:
            self.usrp.desligar()

    def _on_parar(self, event) -> None:
        """Para a observação com segurança."""
        self._observando            = False
        self.btn_iniciar.disabled   = False
        self.btn_parar.disabled     = True
        self.obs_status.object      = "**Observação encerrada**"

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
            self.output_input,
            pn.layout.Divider(),
            self.btn_salvar_config,
            title="Parâmetros de Aquisição",
            header_background="#2c3e50",
            header_color="white",
            collapsible=False,
            width=320
        )
        
        main_content = pn.Column(
            pn.pane.Markdown("# Controle de Observação"),
            pn.Row(
                pn.Card(
                    self.hardware_status,
                    self.btn_checar,
                    title="Status do Hardware",
                    header_background="#2c3e50",
                    header_color="white",
                    collapsible=False,
                    width=320
                ),
                pn.Card(
                    self.obs_status,
                    pn.Row(self.btn_iniciar, self.btn_parar),
                    title="Status da Observação",
                    header_background="#2c3e50",
                    header_color="white",
                    collapsible=False,
                    width=320
                )
            ),
            pn.layout.Divider(),
            pn.Card(
                pn.pane.Markdown(
                    "### Fluxo de Dados ao Vivo\n"
                    "*(Aguardando o início da observação para renderizar os gráficos de Espectro e Waterfall...)*"
                ),
                title="Espectro e Cachoeira",
                header_background="#2c3e50",
                header_color="white",
                collapsible=False,
                sizing_mode="stretch_width"
            ),
            sizing_mode="stretch_width"
        )
        
        return pn.Row(sidebar, main_content, sizing_mode="stretch_width")