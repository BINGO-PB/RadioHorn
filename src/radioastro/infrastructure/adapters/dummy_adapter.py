"""
Adapter de simulação baseado no dummy_source do legado
Permite testar todo o pipeline sem hardware físico
"""

from __future__ import annotations

import numpy as np
from enum import Enum


class DummyStatus(Enum):
    DESCONECTADO = "desconectado"
    CONECTADO    = "conectado"
    TRANSMITINDO = "transmitindo"


class DummyProvider:
    """
    Simula um dispositivo SDR gerando amostras IQ sintéticas.
    Porta o dummy_source do legado para o novo formato do projeto.

    Responsabilidade: única interface com o simulador de hardware.
    Só gera amostras IQ brutas — não processa, não salva.
    """

    def __init__(
        self,
        freq_center: float,   # Hz
        sample_rate: float,   # Hz
        n_fft:       int   = 4096,
        mean:        float = 10.0,
        std:         float = 1.0,
    ):
        self._freq_center = freq_center
        self._sample_rate = sample_rate
        self._n_fft       = n_fft
        self._mean        = mean
        self._std         = std
        self._status      = DummyStatus.DESCONECTADO
        self._gerador     = None

    # -------------------------
    # Controle de conexão
    # -------------------------

    def ligar(self) -> bool:
        """Inicializa o simulador."""
        self._gerador = self._gen_signal()
        self._status  = DummyStatus.CONECTADO
        return True

    def desligar(self) -> None:
        """Encerra o simulador."""
        self._gerador = None
        self._status  = DummyStatus.DESCONECTADO

    def esta_conectado(self) -> bool:
        return self._gerador is not None

    def status(self) -> DummyStatus:
        return self._status

    # -------------------------
    # Geração do sinal (portado do legado)
    # -------------------------

    def _psd(self, freqs: np.ndarray) -> np.ndarray:
        """
        Gera uma PSD sintética com distribuição normal.
        Portado de dummy_source.psd() do legado.
        """
        n    = freqs.size
        psd  = np.abs(np.random.normal(self._mean, self._std, n))
        return np.fft.ifftshift(psd)

    def _make_signal_chunk(self) -> np.ndarray:
        """
        Gera um chunk de sinal IQ no domínio do tempo a partir da PSD.
        Portado de dummy_source.make_signal_chunck() do legado.
        """
        freqs      = np.fft.fftfreq(self._n_fft, 1 / self._sample_rate)
        freqs     += self._freq_center
        psd        = self._psd(freqs)
        amplitudes = np.sqrt(psd) * (
            np.random.randn(self._n_fft) + 1j * np.random.randn(self._n_fft)
        )
        return np.fft.ifft(amplitudes).astype(np.complex64)

    def _gen_signal(self):
        """
        Gerador infinito de amostras IQ.
        Portado de dummy_source.gen_signal() do legado.
        """
        idx   = 0
        chunk = self._make_signal_chunk()
        while True:
            yield chunk[idx]
            idx += 1
            if idx >= self._n_fft:
                idx   = 0
                chunk = self._make_signal_chunk()

    # -------------------------
    # Captura
    # -------------------------

    def capturar_amostras(self, n_amostras: int) -> np.ndarray:
        """
        Captura n_amostras IQ do simulador.
        Interface idêntica ao USRPProvider — substituição transparente.
        """
        if not self.esta_conectado():
            raise RuntimeError("Simulador não iniciado. Chame ligar() primeiro.")

        self._status = DummyStatus.TRANSMITINDO
        amostras     = np.array(
            [next(self._gerador) for _ in range(n_amostras)],
            dtype=np.complex64
        )
        self._status = DummyStatus.CONECTADO
        return amostras

    # -------------------------
    # Getters
    # -------------------------

    def get_freq_center(self) -> float:
        return self._freq_center

    def get_sample_rate(self) -> float:
        return self._sample_rate