"""Painel de Controle da Observação."""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from pathlib import Path
import traceback
import panel as pn
import xarray as xr
from radioastro.infrastructure.adapters.sdr_adapter import USRPProvider, USRPStatus
from radioastro.domain.instrument.models import MINIHORN
from radioastro.domain.data_product.mockusrp import MockUSRP
from radioastro.infrastructure.adapters.zmq_subscriber import ZMQSubscriber
from radioastro.infrastructure.adapters.hdf5_handler import HDF5Handler
import numpy as np
import holoviews as hv
from holoviews.streams import Pipe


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

MODO_SIMULACAO = True
class ControlPanel:
    
    def __init__(self) -> None:
        self._callback_captura = None  # Guardará o agendador do Panel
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

        

        # Descobre a pasta HOME e monta o caminho dinâmico para qualquer PC
        pasta_home = Path.home()
        caminho_dinamico = pasta_home / "MiniHorn" / "observacoes" / file_prefix

        if MODO_SIMULACAO:
            self.usrp = MockUSRP()
        else:
            # Se MODO_SIMULACAO for False mas o USRP não estiver
            # espetado no PC, evitamos que o programa dê crash logo no boot.
            try:
                self.usrp             = USRPProvider(
                    freq_center = freq_mhz * 1e6,
                    sample_rate = srate_mhz * 1e6,
                    gain        = float(gain_db)
                )
            except Exception:
                self.usrp = None

        self._observando      = False
        self._thread_captura  = None

        # --- Status do Hardware ---
        # No primeiro boot, isto gera apenas o texto inicial do Markdown.
        self.hardware_status = pn.pane.Markdown(
            self._checar_hardware()
        )
        self.btn_checar = pn.widgets.Button(
            name="Verificar Conexão", button_type="light", width=280
        )

        # Controle da Observação 
        self._observando = False
        self._thread_captura = None

        # --- Variáveis para Gráficos Real-Time ---
        self.waterfall_history = 100  # Quantidade de linhas no tempo
        self._current_fft_bins = int(fft_bins)
        
        # Buffer circular em 2D para a Waterfall
        self._waterfall_data = np.zeros((self.waterfall_history, self._current_fft_bins))
        
        # Pipes do HoloViews (Canais de comunicação reativos)
        self.pipe_espectro = Pipe(data=np.zeros(self._current_fft_bins))
        self.pipe_waterfall = Pipe(data=self._waterfall_data)

        # Instancia o ZMQSubscriber de forma segura
        if isinstance(self.usrp, MockUSRP):
            # Criei uma classe dummy local para simular o ZMQ sem dar crash no WSL ou derivados
            class DummyZMQ:
                def iniciar(self, *args, **kwargs): pass
                def parar(self, *args, **kwargs): pass
                def start(self, *args, **kwargs): pass
                def stop(self, *args, **kwargs): pass
            
            self.zmq_sub = DummyZMQ()
        else:
            self.zmq_sub = ZMQSubscriber(
                fft_size=self._current_fft_bins,
                address="tcp://127.0.0.1:5555", # 127.0.0.1 evita problemas de resolução
                taxa_hz=5.0, # Atualização a 5Hz
                callback=self._on_zmq_frame
            )

        self.btn_iniciar = pn.widgets.Button(
            name="Iniciar Observação", 
            button_type="success", 
            width=135, 
            css_classes=["btn-iniciar"],
            disabled=True 
        )

        self.btn_parar = pn.widgets.Button(
            name="Parar Observação", 
            button_type="danger", 
            width=135, 
            css_classes=["btn-parar"],
            disabled=True
        )

        self.obs_status = pn.pane.Markdown("**Aguardando verificação do hardware**")

        # Formulário de Parâmetros
        self.operator_input = pn.widgets.TextInput(
            name="Operador", 
            value=op_name, 
            placeholder="Nome do operador"
        )
        self.antenna_input = pn.widgets.TextInput(
            name="Antena / Receptor", 
            value=ant_name, 
            placeholder="Minihorn-01"
        )
        self.freq_input = pn.widgets.FloatInput(
            name="Frequência Central (MHz)", 
            value=freq_mhz, 
            step=0.1, 
            start=100.0, 
            end=2000.0
        )
        self.srate_select = pn.widgets.Select(
            name="Taxa de Amostragem (MHz)", 
            options=[1.0, 2.0, 2.4, 3.2], 
            value=srate_mhz
        )
        self.gain_slider = pn.widgets.IntSlider(
            name="Ganho RF (dB)", 
            start=0, 
            end=50, 
            value=int(gain_db), 
            step=1
        )
        self.fft_select = pn.widgets.Select(
            name="Canais FFT", 
            options=[256, 512, 1024, 2048, 4096], 
            value=int(fft_bins)
        )
        self.integ_input = pn.widgets.FloatInput(
            name="Tempo de Integração (s)", 
            value=integ_sec, 
            step=0.1, 
            start=0.1, 
            end=60.0
        )

        self.calib_select = pn.widgets.Select(
            name="Modo de Calibração", 
            options=["SKY", "COLD", "WARM", "HOT"], 
            value=calib_mode
        )
        # Atualiza a criação do widget de saída usando o caminho dinâmico
        self.output_input = pn.widgets.TextInput(
            name="Prefixo do Arquivo de Saída", 
            value=str(caminho_dinamico), # Usando a inteligência do pathlib!
            placeholder="~/MiniHorn/observacoes/observation"
        )

        
        self.btn_salvar_config = pn.widgets.Button(
            name="Salvar Configurações", 
            button_type="primary", 
            width=280, 
            css_classes=["btn-salvar"]
        )

        # --- Callbacks ---
        self.btn_checar.on_click(self._on_checar)
        self.btn_iniciar.on_click(self._on_iniciar)
        self.btn_parar.on_click(self._on_parar)
        self.btn_salvar_config.on_click(self._salvar_config_callback)

    def _on_zmq_frame(self, espectro: np.ndarray) -> None:
            """Callback acionado pelo ZMQSubscriber com o novo espectro recebido."""
            if not self._observando:
                return

            # Envia os dados crus para atualizar a linha do Espectro
            self.pipe_espectro.send(espectro)

            # Atualiza o buffer circular da Waterfall (desloca as linhas antigas para cima)
            self._waterfall_data = np.roll(self._waterfall_data, -1, axis=0)
            self._waterfall_data[-1, :] = espectro
            self.pipe_waterfall.send(self._waterfall_data)

    def _plot_espectro(self, data: np.ndarray) -> hv.Curve:
        """Renderiza a curva 1D instantânea."""
        freq_center = self.freq_input.value
        srate = self.srate_select.value
        
        # Eixo X calculado em MHz
        freqs = np.linspace(freq_center - srate/2, freq_center + srate/2, len(data))
        
        return hv.Curve((freqs, data)).opts(
            color="#f59e0b",
            bgcolor="#0a0a0a",
            title="Espectro em Tempo Real",
            xlabel="Frequência (MHz)",
            ylabel="Potência (dB)",
            responsive=True,
            min_height=250,
            gridstyle={'grid_line_color': '#ffffff', 'grid_line_alpha': 0.1},
            show_grid=True,
            line_width=1.5
        )

    def _plot_waterfall(self, data: np.ndarray) -> hv.Image:
        """Renderiza a imagem 2D histórica."""
        freq_center = self.freq_input.value
        srate = self.srate_select.value
        
        f_start = freq_center - srate/2
        f_end = freq_center + srate/2
        
        # Limites da imagem (Eixo X: Freq, Eixo Y: Tempo)
        bounds = (f_start, 0, f_end, self.waterfall_history)
        
        return hv.Image(data, bounds=bounds).opts(
            cmap="viridis",
            bgcolor="#0a0a0a",
            title="Cachoeira (Waterfall)",
            xlabel="Frequência (MHz)",
            ylabel="Tempo (amostras)",
            responsive=True,
            min_height=300
        )
    def _checar_hardware(self) -> str:
        """Avalia a conexão e altera o comportamento da interface se os botões já existirem."""
        # Se os botões já foram mapeados na memória da classe
        botoes_prontos = hasattr(self, 'btn_iniciar')
        
        hardware_real_ok = False
        try:
            # Verifica se temos um objeto real e se ele responde ativo
            if self.usrp is not None and not isinstance(self.usrp, MockUSRP):
                if hasattr(self.usrp, 'esta_conectado') and self.usrp.esta_conectado():
                    hardware_real_ok = True
        except Exception:
            hardware_real_ok = False

        if hardware_real_ok:
            texto_status = (
                "<span style='color:#10b981'> **USRP Detetado com sucesso!** "
                "Pronto para capturar dados reais da antena.</span>"
            )
            if botoes_prontos:
                self.btn_iniciar.disabled = False
                self.btn_iniciar.name     = "Iniciar Captura (Real)"
                self.btn_iniciar.button_type = "success"
                self.obs_status.object    = "**Pronto para aquisição de sinal de rádio.**"
        else:
            # Se falhou ou não existe o hardware, liga silenciosamente o Mock
            if not isinstance(self.usrp, MockUSRP):
                self.usrp = MockUSRP()
                
            texto_status = (
                "<span style='color:#f59e0b'> **USRP físico não encontrado.** "
                "**Modo de Simulação Ativado!** O painel usará dados sintéticos.</span>"
            )
            if botoes_prontos:
                self.btn_iniciar.disabled = False
                self.btn_iniciar.name     = "Iniciar Simulação"
                self.btn_iniciar.button_type = "warning"
                self.obs_status.object    = "**Pronto para rodar simulação de bancada.**"

        # Se já passou do __init__, atualiza o painel principal
        if botoes_prontos and hasattr(self, 'hardware_status'):
            self.hardware_status.object = texto_status
            
        return texto_status

    def _on_checar(self, event) -> None:
        """Callback do botão 'Verificar Conexão'."""
        self.btn_checar.loading = True
        try:
            self._checar_hardware()
        finally:
            self.btn_checar.loading = False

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
            
            # Print de segurança no console caso o sistema de notificações falhe
            print("Configurações salvas com sucesso no settings.toml.")
            
            # Checa se o motor de notificações realmente existe antes de chamar
            if hasattr(pn.state, 'notifications') and pn.state.notifications is not None:
                pn.state.notifications.success("Configurações salvas em settings.toml com sucesso!")
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"Erro Crítico ao salvar: {str(e)}")
            if hasattr(pn.state, 'notifications') and pn.state.notifications is not None:
                pn.state.notifications.error(f"Erro ao salvar configurações: {str(e)}")

    def _on_iniciar(self, event):
        if self._observando:
            return
            
        print("[PAINEL] A iniciar observação...")
        self._observando = True

        # Monta os metadados corrigindo os nomes dos widgets
        self.metadados_observacao = {
            "operador": self.operator_input.value,
            "antena": self.antenna_input.value,
            "frequencia_central_mhz": self.freq_input.value,
            "modo_observacao": self.calib_select.value,
            "tempo_integracao_sec": self.integ_input.value
        }
        
        # Instancia o Handler com os valores REAIS do formulário
        # e passa os metadados. Ajustado para puxar as configs do painel!
        taxa_hz = self.srate_select.value * 1e6
        bins_fft = self.fft_select.value
        prefixo_saida = self.output_input.value

        self.handler = HDF5Handler(
            output_dir=prefixo_saida,
            sample_rate=taxa_hz,
            fft_size=bins_fft,
            metadata=self.metadados_observacao 
        )
        
        # Prepara as listas para o HDF5Handler
        self._dados_para_salvar = []
        self._tempos_para_salvar = []
        
        self.btn_iniciar.disabled = True
        self.btn_parar.disabled = False
        
        try:
            # Liga o hardware simulado ou real
            self.usrp.ligar()
            
            if self.zmq_sub and hasattr(self.zmq_sub, 'start'):
                self.zmq_sub.start()
            
            # Agendador periódico nativo do Panel
            # Executa a função _loop_captura a uma taxa de 5Hz de forma segura
            self._callback_captura = pn.state.add_periodic_callback(
                self._loop_captura, 
                period=200, 
                start=True
            )
            
        except Exception as e:
            print("Erro ao ligar o hardware:")
            import traceback
            traceback.print_exc()
            self._on_parar(event)

    def _loop_captura(self) -> None:
        """Executa um único ciclo de captura. Chamado periodicamente pelo Panel."""

        try:
            if isinstance(self.usrp, MockUSRP):
                # MODO SIMULAÇÃO (Mock) 
                if hasattr(self.usrp, 'capturar_amostras'):
                    dados = self.usrp.capturar_amostras(self._current_fft_bins)
                elif hasattr(self.usrp, 'gerar_dados'):
                    dados = self.usrp.gerar_dados(self._current_fft_bins)
                else:
                    dados = np.random.normal(-50, 5, self._current_fft_bins)
                
                # Envia os dados para os gráficos de forma perfeitamente segura
                self.pipe_espectro.send(dados)
        
                # Guarda o dado e o timestamp para o Handler
                if hasattr(self, '_dados_para_salvar'):
                    self._dados_para_salvar.append(dados)
                    self._tempos_para_salvar.append(time.time())
                
                self._waterfall_data = np.roll(self._waterfall_data, -1, axis=0)
                self._waterfall_data[-1, :] = dados
                self.pipe_waterfall.send(self._waterfall_data)
                
            else:
                # MODO REAL 
                if self.zmq_sub:
                    # Se houver ZMQ ativo, ele atualiza sozinho via background.
                    pass
                else:
                    if hasattr(self.usrp, 'capturar_amostras'):
                        dados = self.usrp.capturar_amostras(self._current_fft_bins)
                        self.pipe_espectro.send(dados)
                        self._waterfall_data = np.roll(self._waterfall_data, -1, axis=0)
                        self._waterfall_data[-1, :] = dados
                        self.pipe_waterfall.send(self._waterfall_data)
                        
        except Exception as e:
            print("\n [ERRO NO PASSO DE CAPTURA]:")
            traceback.print_exc()
            self._on_parar()

    def _on_parar(self, event=None):
        """Callback disparado ao clicar no botão Parar."""
        print("[PAINEL] Botão Parar clicado. A processar ficheiros HDF5...")
        
        # Para o agendador imediatamente
        if self._callback_captura and self._callback_captura.running:
            self._callback_captura.stop()
            
        # GRAVAÇÃO USANDO O HDF5HANDLER DE PRODUÇÃO
        if hasattr(self, '_dados_para_salvar') and len(self._dados_para_salvar) > 0:
            
            try:
                
                # Caminhos e metadados 
                caminho_bruto = Path(self.output_input.value)
                dir_saida = str(caminho_bruto.parent)
                nome_prefixo = caminho_bruto.name
                
                # Recupera os metadados gerados no start (ou joga vazio se não achar)
                meta = getattr(self, "metadados_observacao", {})
                
                # --- CORREÇÃO: repassando 'metadata' para o Handler de gravação final ---
                handler = HDF5Handler(
                    output_dir=dir_saida,
                    prefix=nome_prefixo,
                    fft_size=self._current_fft_bins,
                    sample_rate=float(self.srate_select.value) * 1e6,
                    metadata=meta  
                )
                
                print(f"🚀 [HDF5] A montar o DataArray com {len(self._dados_para_salvar)} blocos...")
                
                # Converte as listas para arrays do NumPy
                matriz_dados = np.array(self._dados_para_salvar)
                tempos = np.array(self._tempos_para_salvar)
                
                # Constrói o Eixo das Frequências
                freq_central = float(self.freq_input.value)
                taxa = float(self.srate_select.value)
                
                # Calcula as frequências de ponta a ponta 
                freqs = np.linspace(
                    freq_central - (taxa / 2),
                    freq_central + (taxa / 2),
                    self._current_fft_bins
                )
                
                # Cria o DataArray "colando" tudo junto
                meu_dataarray = xr.DataArray(
                    data=matriz_dados,
                    dims=["time", "frequency"],
                    coords={
                        "time": tempos,
                        "frequency": freqs
                    }
                )
                
                # Salva com o método elegante do seu Handler!
                handler.salvar_waterfall(meu_dataarray)
                
                # Fecha com segurança
                handler.fechar()
                
                print(f" [HDF5] Gravação de Waterfall concluída com sucesso em: {dir_saida}")
                
            except Exception as e:
                print("\n❌ [ERRO AO GRAVAR HDF5]:")
                traceback.print_exc()
            finally:
                # Esvazia os buffers
                self._dados_para_salvar = []
                self._tempos_para_salvar = []

        # 3. Desliga o hardware
        if self.zmq_sub and hasattr(self.zmq_sub, 'stop'):
            self.zmq_sub.stop()
            
        if hasattr(self, 'usrp') and self.usrp:
            self.usrp.desligar()
            
        # 4. Restaura a interface
        self._observando = False
        self.btn_iniciar.disabled = False
        self.btn_parar.disabled = True

    def get_layout(self) -> pn.Row:

        help_freq = pn.pane.HTML("<div class='text-[10px] text-slate-400 mt-[-10px] mb-2 leading-tight pl-1 border-l-2 border-slate-600 ml-1'>Ponto de sintonia no espectro de RF.</div>", margin=0)
        help_srate = pn.pane.HTML("<div class='text-[10px] text-slate-400 mt-[-10px] mb-2 leading-tight pl-1 border-l-2 border-slate-600 ml-1'>Largura de banda capturada (Bandwidth).</div>", margin=0)
        help_gain = pn.pane.HTML("<div class='text-[10px] text-slate-400 mt-[-10px] mb-2 leading-tight pl-1 border-l-2 border-slate-600 ml-1'>Amplificação analógica na antena.</div>", margin=0)
        help_fft = pn.pane.HTML("<div class='text-[10px] text-slate-400 mt-[-10px] mb-2 leading-tight pl-1 border-l-2 border-amber-500/50 ml-1'>Canais (Bins) gerados no espectro. +Resolução, -Velocidade.</div>", margin=0)
        help_integ = pn.pane.HTML("<div class='text-[10px] text-slate-400 mt-[-10px] mb-2 leading-tight pl-1 border-l-2 border-amber-500/50 ml-1'>Acúmulo de tempo para mitigar ruído térmico.</div>", margin=0)

        sidebar = pn.Column(

            pn.pane.HTML("<h3 class='font-display text-slate-200 font-bold tracking-widest uppercase text-sm mb-4 border-b border-white/10 pb-2'>Parâmetros de Aquisição</h3>", margin=(0,0,10,0)),
            pn.pane.HTML("<div class='font-display text-[10px] uppercase font-bold text-slate-500 tracking-widest mb-1'>Identificação</div>", margin=(0,0,0,0)),
            self.operator_input,
            self.antenna_input,
            pn.Spacer(height=16),
            pn.pane.HTML("<div class='font-display text-[10px] uppercase font-bold text-slate-500 tracking-widest mb-1'>Frontend RF</div>", margin=(0,0,0,0)),
            self.freq_input, help_freq,
            self.srate_select, help_srate,
            self.gain_slider, help_gain,
            pn.Spacer(height=16),
            pn.pane.HTML("<div class='font-display text-[10px] uppercase font-bold text-slate-500 tracking-widest mb-1'>Backend Digital</div>", margin=(0,0,0,0)),
            self.fft_select, help_fft,
            self.integ_input, help_integ,
            self.calib_select,
            pn.Spacer(height=16),
            pn.pane.HTML("<div class='font-display text-[10px] uppercase font-bold text-slate-500 tracking-widest mb-1'>Registro</div>", margin=(0,0,0,0)),
            self.output_input,
            pn.Spacer(height=16),
            self.btn_salvar_config,
            css_classes=["science-panel"],
            width=320
        )
        
        keyboard_shortcuts = pn.pane.HTML("""
        <script>
        document.addEventListener('keydown', (e) => {
            if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
            if (e.code === 'Space') {
                e.preventDefault();
                let btnIn = document.querySelector('.btn-iniciar button');
                let btnPa = document.querySelector('.btn-parar button');
                if (btnIn && !btnIn.disabled) btnIn.click();
                else if (btnPa && !btnPa.disabled) btnPa.click();
            }
            if ((e.metaKey || e.ctrlKey) && e.key === 's') {
                e.preventDefault();
                let btnS = document.querySelector('.btn-salvar button');
                if (btnS && !btnS.disabled) btnS.click();
            }
        });
        </script>
        """, width=0, height=0, margin=0)

        # --- NOVOS MAPAS DO HOLOVIEWS ---
        espectro_dmap = hv.DynamicMap(self._plot_espectro, streams=[self.pipe_espectro])
        waterfall_dmap = hv.DynamicMap(self._plot_waterfall, streams=[self.pipe_waterfall])
        
        # Contêiner reativo do Panel para exibir os gráficos (empilhados dessa vez)
        graficos_container = pn.pane.HoloViews(
            (waterfall_dmap + espectro_dmap).cols(1), 
            sizing_mode="stretch_both",
            min_height=600
        )

        main_content = pn.Column(
            keyboard_shortcuts,

            pn.Row(
                pn.Column(
                    pn.pane.HTML("<h3 class='font-display text-amber-500 font-bold tracking-widest uppercase text-sm mb-4 border-b border-amber-500/20 pb-2'>Status do Hardware</h3>", margin=(0,0,10,0)),
                    self.hardware_status,
                    self.btn_checar,
                    css_classes=["science-panel"],
                    width=320
                ),
                pn.Column(
                    pn.pane.HTML("<h3 class='font-display text-amber-500 font-bold tracking-widest uppercase text-sm mb-4 border-b border-amber-500/20 pb-2'>Status da Observação</h3>", margin=(0,0,10,0)),
                    self.obs_status,
                    pn.Row(self.btn_iniciar, self.btn_parar),
                    css_classes=["science-panel"],
                    width=320
                )
            ),
            pn.Column(
                pn.pane.HTML("<h3 class='font-display text-slate-300 font-bold tracking-widest uppercase text-sm mb-4 border-b border-slate-500/30 pb-2'>Espectro e Cachoeira</h3>", margin=(0,0,10,0)),
                graficos_container,
                css_classes=["science-panel"],
                sizing_mode="stretch_width"
            ),
            sizing_mode="stretch_width"
        )

        main_content.min_width = 600
        return pn.FlexBox(sidebar, main_content, flex_direction="row", flex_wrap="wrap", align_items="start", sizing_mode="stretch_width")