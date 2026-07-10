"""
ZMQSubscriber — recebe espectros do GNU Radio via ZMQ e ajusta a taxa.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Optional

import numpy as np
import zmq

logger = logging.getLogger(__name__)


class ZMQSubscriber:

    def __init__(
        self,
        fft_size:  int            = 4096,
        address:   str            = "tcp://localhost:5555",
        taxa_hz:   float          = 2.0,
        callback:  Optional[Callable[[np.ndarray], None]] = None,
    ):
        self.fft_size    = fft_size
        self.address     = address
        self.taxa_hz     = taxa_hz
        self.callback    = callback
        self._rodando    = False
        self._ultimo_esp = None
        self._lock       = threading.Lock()
        self._context    = zmq.Context()
        self._socket     = None

    def iniciar(self) -> None:
        self._rodando = True
        self._socket  = self._context.socket(zmq.SUB)
        self._socket.connect(self.address)
        self._socket.setsockopt(zmq.SUBSCRIBE, b"")
        self._socket.setsockopt(zmq.RCVTIMEO, 500)

        self._thread_recv = threading.Thread(target=self._loop_recepcao, daemon=True)
        self._thread_disp = threading.Thread(target=self._loop_disciplina, daemon=True)
        self._thread_recv.start()
        self._thread_disp.start()
        logger.info(f"ZMQSubscriber iniciado — {self.address} @ {self.taxa_hz} Hz")

    def parar(self) -> None:
        self._rodando = False
        if self._socket:
            self._socket.close()
        logger.info("ZMQSubscriber parado.")

    def _loop_recepcao(self) -> None:
        while self._rodando:
            try:
                msg      = self._socket.recv()
                espectro = np.frombuffer(msg, dtype=np.int16).astype(np.float32)
                if espectro.size == self.fft_size:
                    with self._lock:
                        self._ultimo_esp = espectro
            except zmq.Again:
                continue
            except Exception as e:
                logger.error(f"Erro na recepção ZMQ: {e}")

    def _loop_disciplina(self) -> None:
        intervalo = 1.0 / self.taxa_hz
        while self._rodando:
            time.sleep(intervalo)
            with self._lock:
                espectro = self._ultimo_esp
            if espectro is not None and self.callback is not None:
                try:
                    self.callback(espectro)
                except Exception as e:
                    logger.error(f"Erro no callback ZMQ: {e}")

    def set_callback(self, callback: Callable[[np.ndarray], None]) -> None:
        self.callback = callback

    def get_ultimo_espectro(self) -> Optional[np.ndarray]:
        with self._lock:
            return self._ultimo_esp
