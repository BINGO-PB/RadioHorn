# src/spectrometer/queue_sink.py
"""
Módulo implementando sink customizado para GNU Radio com queue.

Este módulo fornece um bloco sink personalizado que coleta dados do flowgraph
e os envia para uma queue Python, permitindo comunicação entre o processamento
em tempo real e threads de armazenamento/análise.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

import queue
from typing import Any, List

import numpy as np
from gnuradio import gr


class QueueSink(gr.sync_block):
    """
    Sink GNU Radio customizado que envia dados para uma queue Python.

    Este bloco coleta vetores de dados espectrais processados e os envia
    para uma queue junto com timestamps precisos, permitindo processamento
    assíncrono por threads separadas.

    Args:
        nchan (int): Número de canais espectrais (tamanho do vetor)
        queue (queue.Queue): Queue Python para envio dos dados
        sample_rate (float): Taxa de amostragem para cálculo de timestamps
        integration (int): Número de integrações por espectro
    """

    def __init__(
        self, nchan: int, queue_obj: queue.Queue, sample_rate: float, integration: int
    ) -> None:
        """Inicializa o QueueSink com os parâmetros especificados."""

        gr.sync_block.__init__(
            self,
            name="queue_sink",
            in_sig=[(np.uint16, nchan)],  # Entrada: vetor de shorts
            out_sig=None,  # Sink não tem saída
        )

        self.queue = queue_obj
        self.nchan = nchan
        self.sample_rate = sample_rate
        self.integration = integration

        # Calcular amostras por espectro para timestamp
        self.samples_per_spectrum = nchan * integration

    def work(self, input_items: List[np.ndarray], output_items: Any) -> int:
        """
        Processa items de entrada e os envia para a queue.

        Para cada vetor espectral recebido, calcula um timestamp baseado
        no número de amostras processadas e envia (timestamp, dados) para a queue.

        Args:
            input_items: Lista com arrays de entrada do GNU Radio
            output_items: Não utilizado (sink não tem saída)

        Returns:
            int: Número de items processados
        """

        data = input_items[0]  # Primeiro (e único) port de entrada

        # Índice base do primeiro item neste batch
        base_index = self.nitems_read(0)

        # Processar cada vetor espectral
        for i, vec in enumerate(data):
            # Calcular índice absoluto deste vetor
            vec_index = base_index + i

            # Calcular timestamp baseado em amostras processadas
            total_samples = vec_index * self.samples_per_spectrum
            timestamp = total_samples / self.sample_rate

            try:
                # Enviar (timestamp, dados) para a queue
                # copy() garante que os dados são independentes do buffer GNU Radio
                self.queue.put_nowait((timestamp, vec.copy()))
            except queue.Full:
                # Queue cheia - descartar dados (política não-bloqueante)
                pass

        return len(data)
