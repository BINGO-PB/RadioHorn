# src/minihorn/spectrometer_core.py
"""
Módulo principal do espectrômetro de radioastronomia Minihorn.

Este módulo implementa a classe Spectrometer que define o flowgraph principal
do GNU Radio para aquisição e processamento de sinais de radioastronomia usando
dispositivos USRP ou fontes simuladas para testes.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

import queue
from typing import Optional

import numpy as np
from gnuradio import blocks, fft, gr, uhd, zeromq

from .dummy_source import DummySource
from .queue_sink import QueueSink


class Spectrometer(gr.top_block):
    """
    Espectrômetro baseado em GNU Radio para radioastronomia.

    Esta classe implementa um espectrômetro completo que realiza:
    - Aquisição de dados via USRP ou fonte simulada
    - Processamento FFT em tempo real
    - Integração espectral
    - Conversão para escala logarítmica
    - Armazenamento em queue para processamento posterior

    Args:
        sample_rate (float): Taxa de amostragem em Hz. Padrão: 20 MHz
        center_freq (float): Frequência central em Hz. Padrão: 1.42 GHz (linha H)
        gain (float): Ganho do receptor em dB. Padrão: 30 dB
        fft_size (int): Tamanho da FFT (resolução espectral). Padrão: 4096
        integration (int): Número de espectros para integração. Padrão: 200
        device_args (str): Argumentos para dispositivo USRP. Padrão: ""
        use_dummy_source (bool): Usar fonte simulada em vez de USRP. Padrão: False
        dummy_source_seed (Optional[int]): Semente para fonte simulada. Padrão: None
    """

    def __init__(
        self,
        sample_rate: float = 20e6,
        center_freq: float = 1.42e9,
        gain: float = 30,
        fft_size: int = 4096,
        integration: int = 200,
        device_args: str = "",
        use_dummy_source: bool = False,
        dummy_source_seed: Optional[int] = None,
    ) -> None:
        """Inicializa o espectrômetro com os parâmetros especificados."""

        gr.top_block.__init__(self, "minihorn_spectrometer")

        # Armazenar parâmetros da configuração
        self.sample_rate = sample_rate
        self.center_freq = center_freq
        self.gain = gain
        self.fft_size = fft_size
        self.integration = integration
        self.use_dummy_source = use_dummy_source

        # Queue para comunicação entre flowgraph e threads externas
        self.queue = queue.Queue(maxsize=200)

        # Configurar fonte de dados (USRP real ou simulada)
        self._configure_source(device_args, dummy_source_seed)

        # Janela FFT (Blackman para boa supressão de lóbulos laterais)
        window = np.blackman(fft_size)

        # Pipeline de processamento GNU Radio
        self._build_processing_chain(window)

    def _configure_source(self, device_args: str, dummy_seed: Optional[int]) -> None:
        """Configura fonte de dados (USRP real ou dummy source)."""

        if self.use_dummy_source:
            print("🧪 Usando fonte simulada (dummy source) para testes")
            self.src = DummySource(
                sample_rate=self.sample_rate,
                center_freq=self.center_freq,
                noise_power=-60,  # dBm
                enable_rfi=True,
                seed=dummy_seed,
            )
            # Imprimir informações da simulação
            sim_params = self.src.get_simulated_parameters()
            print("📊 Parâmetros simulados:")
            print(f"  • Linha H I: {sim_params['h1_line_freq'] / 1e9:.3f} GHz")
            print(
                f"  • Linhas secundárias: {[f'{f / 1e9:.3f}' for f in sim_params['secondary_lines']]} GHz"
            )
            if sim_params["rfi_freq"]:
                print(f"  • RFI simulada: {sim_params['rfi_freq'] / 1e9:.3f} GHz")
        else:
            print("📡 Usando dispositivo USRP real")
            try:
                self.src = uhd.usrp_source(
                    device_args, uhd.stream_args(cpu_format="fc32")
                )
                self._configure_usrp()
            except Exception as e:
                print(f"❌ Erro ao conectar USRP: {e}")
                print("💡 Sugestão: use use_dummy_source=True para testes")
                raise

    def _configure_usrp(self) -> None:
        """Configura parâmetros do USRP (apenas se usando USRP real)."""
        if not self.use_dummy_source:
            try:
                self.src.set_samp_rate(self.sample_rate)
                self.src.set_center_freq(self.center_freq)
                self.src.set_gain(self.gain)
                print(
                    f"⚙️ USRP configurado: {self.sample_rate / 1e6:.1f} MHz, {self.center_freq / 1e9:.3f} GHz, {self.gain} dB"
                )
            except Exception as e:
                print(f"❌ Erro na configuração do USRP: {e}")
                raise

    def _build_processing_chain(self, window: np.ndarray) -> None:
        """
        Constrói a cadeia de processamento do GNU Radio.

        Pipeline: Source -> Stream2Vec -> FFT -> Magnitude² -> Integration
                 -> Scaling -> Log -> ToShort -> QueueSink
        """

        # Converter stream para vetores (necessário para FFT)
        self.stream_to_vector = blocks.stream_to_vector(
            8, self.fft_size
        )  # 8 bytes = complex<float>

        # FFT complexa com janela
        self.fft = fft.fft_vcc(self.fft_size, True, window, True)

        # Magnitude ao quadrado (potência)
        self.mag = blocks.complex_to_mag_squared(self.fft_size)

        # Integração temporal (média móvel)
        self.integrator = blocks.integrate_ff(self.integration, self.fft_size)

        # Normalização pela integração
        self.scale = blocks.multiply_const_vff([1.0 / self.integration] * self.fft_size)

        # Conversão para escala logarítmica (dB)
        self.log = blocks.nlog10_ff(10, self.fft_size, -20)

        # Conversão para short int (economia de espaço)
        self.to_short = blocks.float_to_short(self.fft_size)

        # Sink customizado para queue
        self.queue_sink = QueueSink(
            self.fft_size, self.queue, self.sample_rate, self.integration
        )

        # Sink ZMQ para streaming ao vivo
        self.zmq_pub_sink = zeromq.pub_sink(
            gr.sizeof_short * self.fft_size,  
            1,                                 
            "tcp://*:5555",                   
            100,                              
            False,                            
            -1,                               
            ""                                
        )

        # Conectar todos os blocos
        self._connect_blocks()

    def _connect_blocks(self) -> None:
        """Conecta todos os blocos do flowgraph."""
        self.connect(self.src, self.stream_to_vector)
        self.connect(self.stream_to_vector, self.fft)
        self.connect(self.fft, self.mag)
        self.connect(self.mag, self.integrator)
        self.connect(self.integrator, self.scale)
        self.connect(self.scale, self.log)
        self.connect(self.log, self.to_short)
        self.connect(self.to_short, self.queue_sink)
        self.connect(self.to_short, self.zmq_pub_sink)

    def get_sample_rate(self) -> float:
        """Retorna a taxa de amostragem atual."""
        return self.sample_rate

    def get_center_freq(self) -> float:
        """Retorna a frequência central atual."""
        return self.center_freq

    def get_freq_axis(self) -> np.ndarray:
        """
        Calcula e retorna o eixo de frequências do espectro.

        Returns:
            np.ndarray: Array das frequências correspondentes a cada bin da FFT
        """
        freq_resolution = self.sample_rate / self.fft_size
        freq_axis = np.arange(
            -self.sample_rate / 2, self.sample_rate / 2, freq_resolution
        )
        return self.center_freq + freq_axis

    def is_using_dummy_source(self) -> bool:
        """Retorna True se estiver usando fonte simulada."""
        return self.use_dummy_source

    def get_source_info(self) -> dict:
        """
        Retorna informações sobre a fonte de dados atual.

        Returns:
            Dict com informações da fonte (tipo, parâmetros, etc.)
        """
        if self.use_dummy_source:
            return {
                "type": "dummy_source",
                "simulated": True,
                "parameters": self.src.get_simulated_parameters(),
            }
        else:
            return {
                "type": "usrp_source",
                "simulated": False,
                "sample_rate": self.sample_rate,
                "center_freq": self.center_freq,
                "gain": self.gain,
            }
