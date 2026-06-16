#!/usr/bin/env python
###############################################################################
# GNURADio OOT Module UIRAPURU.INTEGRATEBYTIME
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION: This module is a sink block that writes data to an HDF5 file.
# LICENSE: MIT
###############################################################################
__version__ = "1.0.0"

from time import perf_counter_ns

import numpy as np
from gnuradio import gr

logger = gr.logger(__name__)

class IntegratebyTime(gr.sync_block):
    def __init__(self, vec_length=1024, t_integration=1.0, n_inputs=1):
        gr.sync_block.__init__(
            self,
            name='IntegratebyTime',
            in_sig=[(np.float32, vec_length)] * n_inputs,
            out_sig=[(np.float32, vec_length)] * n_inputs + [np.uint16, np.float32]
        )
        logger.debug("Initializing IntegratebyTime")
        self.vec_length = vec_length
        self.t_integration = t_integration
        self.n_inputs = n_inputs
        self._start = perf_counter_ns()
        self.n_int = 0
        self.sum_buffers = [np.zeros(vec_length, dtype=np.float32) for _ in range(n_inputs)]

    def work(self, input_items, output_items):
        elapsed = 0
        while elapsed < self.t_integration:
            for i in range(self.n_inputs):
                self.sum_buffers[i] += np.sum(input_items[i], axis=0)
            self.n_int += 1
            elapsed = (perf_counter_ns() - self._start) / 1e9

        # Copiar as somas para as saídas
        for i in range(self.n_inputs):
            output_items[i][:] = self.sum_buffers[i]

        # Emitir informações adicionais
        output_items[self.n_inputs][:] = np.array(self.n_int, dtype=np.uint16)
        output_items[self.n_inputs + 1][:] = np.array(elapsed, dtype=np.float16)
        # Resetar o timer e os buffers
        self._start = perf_counter_ns()
        self.n_int = 0
        self.sum_buffers = [np.zeros(self.vec_length, dtype=np.float32) for _ in range(self.n_inputs)]

        return len(output_items[0])

