# src/minihorn/dummy_source.py
"""
Fonte sintética para testes do espectrômetro Minihorn.

Este módulo implementa uma fonte de sinal simulada que gera dados
sintéticos realistas para testar o pipeline do espectrômetro sem
necessidade de hardware USRP real.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

from typing import List, Optional

import numpy as np
from gnuradio import analog, blocks, gr


class AstronomicalSignalGenerator:
    """
    Gerador de sinais astronômicos sintéticos.

    Gera sinais que simulam observações reais de radioastronomia,
    incluindo ruído de fundo, linhas espectrais e variações temporais.
    """

    def __init__(
        self,
        sample_rate: float = 20e6,
        center_freq: float = 1.42e9,
        noise_power: float = -60,  # dBm
    ):
        """
        Inicializa gerador de sinais astronômicos.

        Args:
            sample_rate: Taxa de amostragem em Hz
            center_freq: Frequência central em Hz
            noise_power: Potência do ruído de fundo em dBm
        """
        self.sample_rate = sample_rate
        self.center_freq = center_freq
        self.noise_power = noise_power

        # Linhas espectrais simuladas (relativas à freq central)
        self.spectral_lines = [
            {"offset": 0.0, "strength": -40, "width": 10e3},  # Linha H I (1420 MHz)
            {"offset": 2.5e6, "strength": -50, "width": 5e3},  # Linha secundária
            {"offset": -1.8e6, "strength": -55, "width": 8e3},  # Outra linha
        ]

    def generate_time_varying_signal(self, t: float) -> List[dict]:
        """
        Gera características do sinal que variam com o tempo.

        Args:
            t: Tempo em segundos

        Returns:
            Lista de linhas espectrais com parâmetros dependentes do tempo
        """
        lines = []

        for i, line in enumerate(self.spectral_lines):
            # Variação temporal simulando rotação da Terra / movimento de fonte
            phase = (
                2 * np.pi * t / (3600 + i * 600)
            )  # Período de ~1h variando por linha

            # Modulação Doppler simulada
            doppler_shift = 50e3 * np.sin(phase)  # ±50 kHz de shift Doppler

            # Variação de intensidade (simulando scintilação)
            intensity_var = 1.0 + 0.2 * np.sin(2 * phase) * np.random.normal(0, 0.1)

            lines.append(
                {
                    "offset": line["offset"] + doppler_shift,
                    "strength": line["strength"] + 10 * np.log10(intensity_var),
                    "width": line["width"] * (1.0 + 0.1 * np.sin(3 * phase)),
                }
            )

        return lines


class DummySource(gr.hier_block2):
    """
    Fonte simulada compatível com GNU Radio para testes.

    Esta classe simula um receptor de radioastronomia, gerando
    sinais sintéticos com características realistas incluindo:
    - Ruído térmico de fundo
    - Linhas espectrais variáveis no tempo
    - Efeitos Doppler simulados
    - RFI (interferência) ocasional

    Args:
        sample_rate: Taxa de amostragem em Hz
        center_freq: Frequência central simulada em Hz
        noise_power: Potência do ruído em dBm
        enable_rfi: Habilitar simulação de RFI
        seed: Semente para reprodutibilidade (None = aleatório)
    """

    def __init__(
        self,
        sample_rate: float = 20e6,
        center_freq: float = 1.42e9,
        noise_power: float = -60,
        enable_rfi: bool = True,
        seed: Optional[int] = None,
    ):
        """Inicializa a fonte simulada."""

        gr.hier_block2.__init__(
            self,
            "dummy_radioastronomy_source",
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

        # Gerador de sinais astronômicos
        self.astro_gen = AstronomicalSignalGenerator(
            sample_rate, center_freq, noise_power
        )

        # Construir flowgraph
        self._build_signal_chain()

    def _build_signal_chain(self):
        """Constrói a cadeia de geração de sinal sintético."""

        # 1. Ruído de fundo (térmico + cósmico)
        noise_amplitude = 10 ** (self.noise_power / 20) * np.sqrt(self.sample_rate)
        self.noise_source = analog.noise_source_c(
            analog.GR_GAUSSIAN,
            noise_amplitude,
            42,  # seed fixo para consistência
        )

        # 2. Linha espectral principal (H I em 1420 MHz)
        # Simulada como tom senoidal com amplitude baixa
        h1_freq = 0  # Centrada na frequência central
        h1_amplitude = 10 ** ((-40) / 20) * noise_amplitude  # -40 dBc relativo ao ruído

        self.h1_line = analog.sig_source_c(
            self.sample_rate,
            analog.GR_COS_WAVE,
            h1_freq,
            h1_amplitude,
            0,  # fase
        )

        # 3. Linhas secundárias
        self.secondary_lines = []
        for i, line_params in enumerate(
            [
                {"freq": 2.5e6, "amp_db": -50},  # Linha em +2.5 MHz
                {"freq": -1.8e6, "amp_db": -55},  # Linha em -1.8 MHz
            ]
        ):
            amp = 10 ** (line_params["amp_db"] / 20) * noise_amplitude
            line_source = analog.sig_source_c(
                self.sample_rate,
                analog.GR_COS_WAVE,
                line_params["freq"],
                amp * (0.5 + 0.5 * np.random.random()),  # Variação aleatória
                np.random.uniform(0, 2 * np.pi),  # Fase aleatória
            )
            self.secondary_lines.append(line_source)

        # 4. RFI simulada (interferência de rádio)
        if self.enable_rfi:
            # RFI em frequência fixa (simulando FM, celular, etc)
            rfi_freq = 5.2e6  # +5.2 MHz da freq central
            rfi_amplitude = (
                10 ** ((-30) / 20) * noise_amplitude
            )  # Mais forte que sinais astro

            self.rfi_source = analog.sig_source_c(
                self.sample_rate, analog.GR_COS_WAVE, rfi_freq, rfi_amplitude, 0
            )

            # RFI intermitente (liga/desliga periodicamente)
            # Implementar com multiply + square wave de baixa frequência
            rfi_control_freq = 0.05  # Liga/desliga a cada ~20 segundos
            self.rfi_control = analog.sig_source_f(
                self.sample_rate,
                analog.GR_SQR_WAVE,
                rfi_control_freq,
                0.5,  # Amplitude
                0.5,  # Offset - 50% duty cycle
            )

            self.rfi_modulator = blocks.multiply_cc()
            self.float_to_complex = blocks.float_to_complex()

        # 5. Somar todos os componentes
        if self.enable_rfi:
            self.signal_adder = blocks.add_cc(4 + len(self.secondary_lines))
        else:
            self.signal_adder = blocks.add_cc(2 + len(self.secondary_lines))

        # 6. Filtro opcional para simular limitações de banda
        self.band_limiter = analog.frequency_modulator_fc(
            0.1
        )  # Simula não-linearidades

        # 7. Amplificador com ruído adicional (simula cadeia RF)
        gain_db = 20  # 20 dB de ganho simulado
        self.rf_amp = blocks.multiply_const_cc(10 ** (gain_db / 20))

        # Conectar blocos
        self._connect_blocks()

    def _connect_blocks(self):
        """Conecta todos os blocos do flowgraph."""

        # Conectar fontes ao somador
        self.connect(self.noise_source, (self.signal_adder, 0))
        self.connect(self.h1_line, (self.signal_adder, 1))

        # Conectar linhas secundárias
        for i, line_source in enumerate(self.secondary_lines):
            self.connect(line_source, (self.signal_adder, 2 + i))

        # Conectar RFI se habilitada
        if self.enable_rfi:
            # RFI modulada por controle on/off
            self.connect(self.rfi_control, self.float_to_complex)
            self.connect(self.rfi_source, (self.rfi_modulator, 0))
            self.connect(self.float_to_complex, (self.rfi_modulator, 1))
            self.connect(
                self.rfi_modulator, (self.signal_adder, 2 + len(self.secondary_lines))
            )

        # Cadeia final: Somador -> Amplificador -> Saída
        self.connect(self.signal_adder, self.rf_amp)
        self.connect(self.rf_amp, self)  # Conectar à saída do hier_block

    def set_noise_power(self, noise_power_db: float):
        """Ajusta potência do ruído durante execução."""
        noise_amplitude = 10 ** (noise_power_db / 20) * np.sqrt(self.sample_rate)
        self.noise_source.set_amplitude(noise_amplitude)

    def get_simulated_parameters(self) -> dict:
        """
        Retorna parâmetros do sinal simulado para comparação.

        Returns:
            Dict com frequências e amplitudes das linhas simuladas
        """
        return {
            "sample_rate": self.sample_rate,
            "center_freq": self.center_freq,
            "noise_power": self.noise_power,
            "h1_line_freq": self.center_freq,  # Linha H I na freq central
            "secondary_lines": [
                self.center_freq + 2.5e6,  # +2.5 MHz
                self.center_freq - 1.8e6,  # -1.8 MHz
            ],
            "rfi_freq": self.center_freq + 5.2e6 if self.enable_rfi else None,
        }
