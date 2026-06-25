"""Painel de Controle da Observação."""

from __future__ import annotations

import threading
from datetime import datetime
import panel as pn
from radioastro.application.observation_service import ObservationService
from radioastro.domain.shared.paths import get_observation_filepath
from radioastro.domain.instrument.models import MINIHORN
import logging

pn.extension()


class ControlPanel:

    def __init__(self) -> None:
        self._service       = None
        self._thread_parar  = None

        # --- Configuração da Observação ---
        self.filepath_input = pn.widgets.TextInput(
            name        = "📁 Arquivo de saída",
            value       = get_observation_filepath(),
            placeholder = "caminho/para/arquivo.h5",
            width       = 400
        )

        #Adicionado dummmy_togle, pra que a gente consiga mudar entre o dummySource e o USRP real
        self.dummy_toggle = pn.widgets.Toggle(
            name   = "🧪 Usar fonte simulada (DummySource) - Desativado 🔴",
            value  = False,
            width  = 400
        )

        # --- Status do Hardware ---
        self.hardware_status = pn.pane.Markdown(
            "🔴 **Hardware não verificado**"
        )
        self.btn_checar = pn.widgets.Button(
            name="🔄 Verificar Conexão", button_type="light", width=200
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
        self.obs_status   = pn.pane.Markdown("⏸️ **Aguardando início**")
        self.obs_info     = pn.pane.Markdown("")

        # --- Callbacks ---
        self.btn_checar.on_click(self._on_checar)
        self.btn_iniciar.on_click(self._on_iniciar)
        self.btn_parar.on_click(self._on_parar)
        self.dummy_toggle.param.watch(self._on_toggle_dummy, "value")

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
            # Se dummy está ativo, não precisa checar hardware
            self.hardware_status.object = "🟢 **Fonte simulada (DummySource) pronta**"
            self.btn_iniciar.disabled   = False
        else:
            # Só checa USRP se dummy estiver desativado
            try:
                from radioastro.infrastructure.adapters.sdr_adapter import USRPProvider
                usrp = USRPProvider(
                    freq_center = MINIHORN.freq_range.min * 1e6,
                    sample_rate = MINIHORN.sample_rate,
                    gain        = MINIHORN.gain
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
        """Inicia a observação via ObservationService."""
        from radioastro.domain.shared.paths import get_observation_filepath
        
        # Gera novo filepath com timestamp atual
        self.filepath_input.value = get_observation_filepath()
        
        self.btn_iniciar.disabled = True
        self.btn_parar.disabled   = False
        self.obs_status.object    = "🟡 **Capturando...**"
        self.obs_info.object      = ""

        try:
            self._service = ObservationService(
                filepath         = self.filepath_input.value,
                sample_rate      = MINIHORN.sample_rate,
                center_freq      = MINIHORN.freq_range.min * 1e6,
                fft_size         = MINIHORN.n_canais,
                integration      = 200,
                use_dummy_source = self.dummy_toggle.value,
            )
            self._service.iniciar()
            self.obs_info.object = f"📁 Salvando em: `{self.filepath_input.value}`"

        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Erro ao iniciar: {e}")
            self.obs_info.object      = f"🔴 **Erro ao iniciar: {str(e)}**"
            self.btn_iniciar.disabled = False
            self.btn_parar.disabled   = True
            self.obs_status.object    = "🔴 **Erro ao iniciar**"

    def _on_parar(self, event) -> None:
        """Para a observação com segurança em thread separada, esperando o GNURADIo terminar de obter e salvar o HDF5"""
        self.btn_parar.loading = True
        self.obs_status.object = "🟠 **Encerrando...**"

        # Roda em thread para não travar a interface enquanto salva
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
            logging.getLogger(__name__).error(f"Erro ao parar observação: {e}")
            self.obs_info.object = f"🔴 **Erro ao parar: {str(e)}**"
        finally:
            self.btn_iniciar.disabled = False
            self.btn_parar.disabled   = True
            self.btn_parar.loading    = False
            self.obs_status.object    = "⏸️ **Observação encerrada**"

    # -------------------------
    # Layout
    # -------------------------

    def get_layout(self) -> pn.Column:
        return pn.Column(
            pn.Card(
                self.dummy_toggle,
                self.hardware_status,
                self.btn_checar,
                title="📡 Status do Hardware",
                header_background="#2c3e50",
                header_color="white",
                collapsible=False
            ),
            pn.Card(
                #O filepath_input mostra onde o arquivo 
                #vai ser salvo e se atualiza automaticamente com timestamp após cada observação.
                self.filepath_input,
                self.obs_status,
                self.obs_info, #exibe o resultado da observação — quantos espectros foram capturados e onde foi salvo.
                pn.Row(self.btn_iniciar, self.btn_parar),
                title="🎙️ Controle da Observação",
                header_background="#2c3e50",
                header_color="white",
                collapsible=False
            )
        )