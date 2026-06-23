#!/usr/bin/env python
###############################################################################
# GNURADio OOT Module UIRAPURU.HDF5SINK
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION: This module is a sink block that writes data to an HDF5 file.
# LICENSE: MIT
###############################################################################
__version__ = "1.0.0"

import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from gnuradio import gr

from radiotelescope.handlers import HDF5Handler

logger = gr.logger(__name__)

class HDF5sink(gr.sync_block):

    def __init__(
    self,
    intype=np.float32,
    n_inputs=1,
    sample_rate=1e6,
    vec_length=1024,
    freq=1e9,
    modes = None,
    config = None,
    band = None
):
        # Inicializando parâmetros
        logger.debug("Initializing HDF5sink")
        self.__t0 = time.perf_counter_ns()

        self.datatype = intype
        self.vec_length = vec_length
        self.freq = freq / 1e6
        self.sample_rate = sample_rate / 1e6
        self.n_inputs = n_inputs
        self.modes = modes
        self.band = band

        self.config = config

        # Preparando datasets
        self.sources = None
        self.reset_data()

        self.Frequencies = np.linspace(self.freq - self.sample_rate/2, self.freq + self.sample_rate/2, num=self.vec_length, dtype=np.float16, endpoint=True)

        # Preparando HDF5 Handler
        self.hdf5 = HDF5Handler(config=self.config)
        self.n_beams = self.n_inputs
        self.Start = self.hdf5._get_timestampUTC()



        gr.sync_block.__init__(
            self,
            name="hdf5sink",
            in_sig=n_inputs * [(np.float32, self.vec_length)] + \
                [np.uint16, np.float32],
            out_sig=None,
        )
        self.executor = ThreadPoolExecutor(max_workers=8)
        self.jobs = []
        self.cycle = True



    def reset_data(self):
        self._start = time.perf_counter_ns()
        self.Data = [np.empty((self.vec_length, 0), dtype=self.datatype) for _ in range(self.n_inputs)]

        self.Timestamps = np.empty(0, dtype=np.uint64)
        self.Integration = np.empty((2, 0), dtype=np.float32)

    def set_source(self):
        sources = []
        for beam in range(self.n_beams):
            sources.append([beam, self.band, self.modes[beam], self.Data[beam], self.Timestamps, self.Integration, self.Frequencies])
        return sources

    def dump(self, sources):
        self.hdf5.register_sources(sources=sources)
        if not self.hdf5.file_obj:
            self.hdf5.create_file()
        self.hdf5.dump()


    def dump_Thread(self, sources):
        self.jobs.append(self.executor.submit(self.dump, sources))


    def work(self, input_items, output_items):
        n_samples = input_items[0].shape[1]

        # Timestamps
        timestamps = (time.perf_counter_ns() - self._start) / 1e6
        self.Timestamps = np.append(self.Timestamps, timestamps)

        # Integration
        _integration = np.vstack((input_items[self.n_inputs], input_items[self.n_inputs + 1]))
        self.Integration = np.hstack((self.Integration, _integration))

        # Data
        for i in range(self.n_inputs):
            self.Data[i] = np.hstack((self.Data[i], input_items[i].T))

        buffer_full = self.Data[0].shape[1] >= self.buffer
        if buffer_full:
            self.sources = [
                [beam, self.band, self.modes[beam], self.Data[beam], self.Timestamps, self.Integration, self.Frequencies,]
                for beam in range(self.n_beams)
            ]
            self.dump_Thread(self.sources)
            self.reset_data()
        return len(input_items[0])

    def stop(self):
        if any(data.shape[1] > 0 for data in self.Data):
            sources = self.set_source()
            self.dump_Thread(sources)
        self.executor.shutdown(wait=True)
        self.hdf5.close()
        logger.info("HDF5sink stopped")
        return gr.sync_block.stop(self)
