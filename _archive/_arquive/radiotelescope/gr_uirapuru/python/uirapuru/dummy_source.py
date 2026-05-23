#!/usr/bin/env python


import numpy as np
from gnuradio import gr


class dummy_source(gr.sync_block):
    """
    Block produces time domain IQ data from given PSD for simulation purposes.
    """

    def __init__(self, fc, fs, N_fft, mean, std):
        self.fc = fc
        self.fs = fs
        self.N_fft = N_fft
        self.mean = mean
        self.std = std
        gr.sync_block.__init__(
            self, name="dummy_source", in_sig=None, out_sig=[(np.complex64)]
        )

    def psd(self, frequency, mean=10, std=1):
        N = frequency.size
        psd = np.abs(np.random.normal(mean, std, N))
        psd = np.fft.ifftshift(psd)
        return psd

    def make_signal_chunck(self):
        # Frequências
        freqs = np.fft.fftfreq(self.N_fft, 1 / self.fs)
        freqs += self.fc

        # Calculate the PSD values
        PSD = self.psd(freqs, mean=self.mean, std=self.std)
        # Amplitudes obtidas com a raiz quadrada e incluindo fased aleatórias.
        amplitudes = np.sqrt(PSD) * (
            np.random.randn(self.N_fft) + 1j * np.random.randn(self.N_fft)
        )
        # Sinal no domínio do tempo
        signal = np.fft.ifft(amplitudes)
        return signal

    def gen_signal(self, N_fft: int = 4096, N=1):
        idx = 0
        chunck = self.make_signal_chunck()
        while True:
            if idx == N_fft:
                idx = 0
                chunck = self.make_signal_chunck()
            if idx + N > N_fft:
                yield chunck[idx:]
                idx = N_fft
            else:
                yield chunck[idx : idx + N]
                idx = idx + N

    def work(self, input_items, output_items):
        out = output_items[0]
        # <+signal processing here+>
        N_fft = self.N_fft
        out[:] = next(self.gen_signal(N_fft=N_fft, N=out.size))
        return len(output_items[0])
