"""Painel de Controle da Observação."""

from __future__ import annotations

import threading
import panel as pn
from radioastro.infrastructure.adapters.sdr_adapter import USRPProvider, USRPStatus
from radioastro.domain.instrument.models import MINIHORN

pn.extension()


class ControlPanel:

    def __init__(self) -> None:
        self.usrp             = USRPProvider(
            freq_center = MINIHORN.freq_range.min * 1e6,
            sample_rate = MINIHORN.sample_rate,
            gain        = MINIHORN.gain
        )
        self._observando      = False
        self._thread_captura  = None

        # --- Status do Hardware ---
        self.hardware_status = pn.pane.Markdown(
            self._checar_hardware()
        )
        self.btn_checar = pn.widgets.Button(
            name="🔄 Verificar Conexão", button_type="light", width=200
        )

        # --- Controle da Observação ---
        self.btn_iniciar = pn.widgets.Button(
            name="▶️ Iniciar Observação", button_type="success", width=200,
            disabled=not self.usrp.esta_conectado()
        )
        self.btn_parar = pn.widgets.Button(
            name="⏹️ Parar Observação", button_type="danger", width=200,
            disabled=True
        )
        self.obs_status = pn.pane.Markdown("⏸️ **Aguardando início**")

        # --- Callbacks ---
        self.btn_checar.on_click(self._on_checar)
        self.btn_iniciar.on_click(self._on_iniciar)
        self.btn_parar.on_click(self._on_parar)

    def _checar_hardware(self) -> str:
        """Verifica se o USRP está conectado e retorna o texto de status."""
        if self.usrp.esta_conectado():
            return "🟢 **USRP Conectado**"
        else:
            return "🔴 **USRP Não Encontrado** — verifique o cabo e o driver"

    def _on_checar(self, event) -> None:
        """Verifica a conexão com o hardware."""
        self.btn_checar.loading  = True
        self.hardware_status.object = self._checar_hardware()
        # Habilita iniciar só se hardware estiver conectado
        self.btn_iniciar.disabled = not self.usrp.esta_conectado()
        self.btn_checar.loading  = False

    def _on_iniciar(self, event) -> None:
        """Inicia a observação em uma thread separada."""
        self._observando = True

        self.btn_iniciar.disabled   = True
        self.btn_parar.disabled     = False
        self.obs_status.object      = "🟡 **Capturando...**"

        # Roda a captura em em uma putra thread para não travar a interface
        self._thread_captura = threading.Thread(
            target=self._loop_captura, daemon=True
        )
        self._thread_captura.start()

    def _loop_captura(self) -> None:
        """Loop de captura que roda em background."""
        try:
            self.usrp.ligar()
            while self._observando:
                self.usrp.capturar_amostras(4096)
                # Todo: aqui futuramente: enviar para WaterfallProcessor e HDF5Provider
        except Exception as e:
            pn.state.notifications.error(f"Erro na captura: {str(e)}")
        finally:
            self.usrp.desligar()

    def _on_parar(self, event) -> None:
        """Para a observação com segurança."""
        self._observando            = False
        self.btn_iniciar.disabled   = False
        self.btn_parar.disabled     = True
        self.obs_status.object      = "⏸️ **Observação encerrada**"

    def get_layout(self) -> pn.Column:
        return pn.Column(
            pn.Card(
                self.hardware_status,
                self.btn_checar,
                title="📡 Status do Hardware",
                header_background="#2c3e50",
                header_color="white",
                collapsible=False
            ),
            pn.Card(
                self.obs_status,
                pn.Row(self.btn_iniciar, self.btn_parar),
                title="🎙️ Controle da Observação",
                header_background="#2c3e50",
                header_color="white",
                collapsible=False
            )
        )