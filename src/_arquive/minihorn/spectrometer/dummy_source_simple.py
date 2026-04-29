# src/minihorn/spectrometer/dummy_source_simple.py
"""
Fonte simulada simplificada para testes do espectrômetro Minihorn.

Versão simplificada que evita problemas com blocos add_cc de múltiplas entradas.
"""

from typing import Optional
import numpy as np
from gnuradio import analog, blocks, gr


class SimpleDummySource(gr.hier_block2):
    """
    Fonte simulada simplificada compatível com GNU Radio para testes.
    
    Esta versão usa somadores em cascata para evitar problemas com
    blocks.add_cc de múltiplas entradas.
    """

    def __init__(
        self,
        sample_rate: float = 20e6,
        center_freq: float = 1.42e9,
        noise_power: float = -60,
        enable_rfi: bool = True,
        seed: Optional[int] = None,
    ):
        """Inicializa a fonte simulada simplificada."""

        gr.hier_block2.__init__(
            self,
            "simple_dummy_radioastronomy_source",
            gr.io_signature(0, 0, 0),  # Sem entrada
            gr.io_signature(1, 1, gr.sizeof_gr_complex),  # Saída: stream complexo
        )

        # Configurar semente para reprodutibilidade
        if seed is not None:
            np.random.seed(seed)

        self.sample_rate = sample_rate
        self.center_freq = center_freq
        self.noise_power = noise_power
        self.enable_rfi = enable_rfi

        # Construir flowgraph
        self._build_signal_chain()

    def _build_signal_chain(self):
        """Constrói a cadeia de geração de sinal sintético simplificada."""

        # 1. Ruído de fundo (térmico + cósmico)
        noise_amplitude = 10 ** (self.noise_power / 20) * np.sqrt(self.sample_rate)
        self.noise_source = analog.noise_source_c(
            analog.GR_GAUSSIAN,
            noise_amplitude,
            42,  # seed fixo para consistência
        )

        # 2. Linha espectral principal (H I em 1420 MHz)
        h1_amplitude = 10 ** ((-40) / 20) * noise_amplitude  # -40 dBc relativo ao ruído
        self.h1_line = analog.sig_source_c(
            self.sample_rate,
            analog.GR_COS_WAVE,
            0,  # Centrada na frequência central
            h1_amplitude,
            0,  # fase
        )

        # 3. Primeiro somador: ruído + linha H1
        self.adder1 = blocks.add_cc()
        
        # 4. Linhas secundárias (opcional)
        self.secondary_lines = []
        secondary_freqs = [2.5e6, -1.8e6]
        secondary_amps_db = [-50, -55]
        
        for i, (freq, amp_db) in enumerate(zip(secondary_freqs, secondary_amps_db)):
            amp = 10 ** (amp_db / 20) * noise_amplitude
            line_source = analog.sig_source_c(
                self.sample_rate,
                analog.GR_COS_WAVE,
                freq,
                amp * 0.7,  # Amplitude reduzida
                np.random.uniform(0, 2 * np.pi),
            )
            self.secondary_lines.append(line_source)
        
        # 5. RFI simulada (opcional)
        if self.enable_rfi:
            rfi_amplitude = 10 ** ((-30) / 20) * noise_amplitude
            self.rfi_source = analog.sig_source_c(
                self.sample_rate,
                analog.GR_COS_WAVE,
                5.2e6,  # +5.2 MHz
                rfi_amplitude,
                0,
            )
            
            # RFI intermitente
            self.rfi_control = analog.sig_source_c(
                self.sample_rate,
                analog.GR_SQR_WAVE,
                0.05,  # Liga/desliga a cada ~20 segundos
                0.5,   # Amplitude
                0.5,   # Offset
            )
            
            self.rfi_modulator = blocks.multiply_cc()
        
        # 6. Amplificador
        gain_db = 20  # 20 dB de ganho simulado
        self.rf_amp = blocks.multiply_const_cc(10 ** (gain_db / 20))
        
        # Conectar blocos
        self._connect_blocks()

    def _connect_blocks(self):
        """Conecta todos os blocos do flowgraph."""
        
        # Conectar ruído e linha H1 ao primeiro somador
        self.connect(self.noise_source, (self.adder1, 0))
        self.connect(self.h1_line, (self.adder1, 1))
        
        # Conectar linhas secundárias em cascata
        current_output = self.adder1
        
        for i, line_source in enumerate(self.secondary_lines):
            adder = blocks.add_cc()
            self.connect(current_output, (adder, 0))
            self.connect(line_source, (adder, 1))
            current_output = adder
        
        # Conectar RFI se habilitada
        if self.enable_rfi:
            self.connect(self.rfi_source, (self.rfi_modulator, 0))
            self.connect(self.rfi_control, (self.rfi_modulator, 1))
            
            adder = blocks.add_cc()
            self.connect(current_output, (adder, 0))
            self.connect(self.rfi_modulator, (adder, 1))
            current_output = adder
        
        # Conectar ao amplificador e saída
        self.connect(current_output, self.rf_amp)
        self.connect(self.rf_amp, self)

    def get_simulated_parameters(self) -> dict:
        """Retorna parâmetros do sinal simulado."""
        return {
            "sample_rate": self.sample_rate,
            "center_freq": self.center_freq,
            "noise_power": self.noise_power,
            "h1_line_freq": self.center_freq,
            "secondary_lines": [
                self.center_freq + 2.5e6,
                self.center_freq - 1.8e6,
            ],
            "rfi_freq": self.center_freq + 5.2e6 if self.enable_rfi else None,
        }