"""
Fonte sintética simplificada para testes do espectrômetro Minihorn.
Versão simplificada que evita problemas com blocks.add_cc de múltiplas entradas.
"""

from typing import Optional

import numpy as np
from gnuradio import analog, blocks, gr


class DummySource(gr.hier_block2):
    """
    Fonte simulada simplificada para testes.
    Gera ruído gaussiano com algumas linhas espectrais simples.
    """

    def __init__(
        self,
        sample_rate: float = 20e6,
        center_freq: float = 1.42e9,
        noise_power: float = -60,
        enable_rfi: bool = True,
        seed: Optional[int] = None,
    ):
        gr.hier_block2.__init__(
            self,
            "simple_dummy_source",
            gr.io_signature(0, 0, 0),
            gr.io_signature(1, 1, gr.sizeof_gr_complex),
        )

        if seed is not None:
            np.random.seed(seed)

        self.sample_rate = sample_rate
        self.center_freq = center_freq
        self.noise_power = noise_power
        self.enable_rfi  = enable_rfi

        self._build_signal_chain()

    def _build_signal_chain(self):
        noise_amplitude = 10 ** (self.noise_power / 20) * np.sqrt(self.sample_rate)

        self.noise_source = analog.noise_source_c(
            analog.GR_GAUSSIAN, noise_amplitude, 42
        )
        h1_amplitude = 10 ** ((-40) / 20) * noise_amplitude
        self.h1_line = analog.sig_source_c(
            self.sample_rate, analog.GR_COS_WAVE, 0, h1_amplitude, 0
        )
        self.adder1 = blocks.add_cc()

        line2_amplitude = 10 ** ((-50) / 20) * noise_amplitude
        self.line2 = analog.sig_source_c(
            self.sample_rate, analog.GR_COS_WAVE, 2.5e6, line2_amplitude, np.pi / 4
        )
        self.adder2 = blocks.add_cc()

        if self.enable_rfi:
            rfi_amplitude = 10 ** ((-30) / 20) * noise_amplitude
            self.rfi_source = analog.sig_source_c(
                self.sample_rate, analog.GR_COS_WAVE, 5.2e6, rfi_amplitude, 0
            )
            self.rfi_control = analog.sig_source_c(
                self.sample_rate, analog.GR_SQR_WAVE, 0.05, 0.5, 0.5
            )
            self.rfi_modulator = blocks.multiply_cc()
            self.adder3 = blocks.add_cc()

        gain_db = 20
        self.gain = blocks.multiply_const_cc(10 ** (gain_db / 20))
        self._connect_blocks()

    def _connect_blocks(self):
        self.connect(self.noise_source, (self.adder1, 0))
        self.connect(self.h1_line,      (self.adder1, 1))
        self.connect(self.adder1,       (self.adder2, 0))
        self.connect(self.line2,        (self.adder2, 1))

        if self.enable_rfi:
            self.connect(self.rfi_source,   (self.rfi_modulator, 0))
            self.connect(self.rfi_control,  (self.rfi_modulator, 1))
            self.connect(self.adder2,       (self.adder3, 0))
            self.connect(self.rfi_modulator,(self.adder3, 1))
            last_stage = self.adder3
        else:
            last_stage = self.adder2

        self.connect(last_stage, self.gain)
        self.connect(self.gain,  self)

    def set_noise_power(self, noise_power_db: float):
        noise_amplitude = 10 ** (noise_power_db / 20) * np.sqrt(self.sample_rate)
        self.noise_source.set_amplitude(noise_amplitude)

    def get_simulated_parameters(self) -> dict:
        return {
            "sample_rate":      self.sample_rate,
            "center_freq":      self.center_freq,
            "noise_power":      self.noise_power,
            "h1_line_freq":     self.center_freq,
            "secondary_lines":  [self.center_freq + 2.5e6],
            "rfi_freq":         self.center_freq + 5.2e6 if self.enable_rfi else None,
        }
