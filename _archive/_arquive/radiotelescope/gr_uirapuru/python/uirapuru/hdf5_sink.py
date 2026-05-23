#!/usr/bin/env python

import time
from datetime import datetime

import h5py
import hdf5plugin
import numpy as np
from gnuradio import gr

logger = gr.logger("HDF5_SINK")


class hdf5_sink(gr.sync_block):
    """
    File sink block for GNU Radio that writes data to an HDF5 file.
    """

    def __init__(
        self,
        intype,
        size,
        n_inputs,
        vec_length,
        prefix="default.h5",
        compression=False,
        chunk=50,
    ):
        self.Start = datetime.now()

        self.size = hdf5_sink.to_bytes(size)
        self.vec_length = vec_length
        if intype == complex:
            self.datatype = np.complex64
        elif intype == float:
            self.datatype = np.float32
        elif intype == int:
            self.datatype = np.int32
        else:
            raise
        gr.sync_block.__init__(
            self,
            name="hdf5_sink",
            in_sig=n_inputs * [(self.datatype, self.vec_length)],
            out_sig=None,
        )
        self.chunk = hdf5_sink.to_bytes(chunk)
        self.prefix = prefix
        self.compression = compression
        self.data = np.zeros((1, self.vec_length), dtype=self.datatype)
        self.Time = np.zeros((1, 1), dtype=np.float64)
        self._data = np.zeros((1, self.vec_length), dtype=self.datatype)
        self._time = np.zeros((1, 1), dtype=np.float64)
        self.part = 0
        self._start = time.perf_counter_ns()
        self.n_inputs = n_inputs
        self.n_chunks = 0
        self.h5 = None
        #self.create_file()

    @staticmethod
    def to_bytes(value_mb):
        return value_mb * 1024 * 1024

    def create_file(self):
        self.part += 1
        fname = (
            self.prefix
            + "_"
            + self.Start.strftime("%Y_%m_%d_%H_%M_%S")
            + f"_{self.part:02d}"
            + ".h5"
        )
        if self.compression:
            self.h5 = h5py.File(fname, "w")
            self.h5.attrs["file_name"] = fname
            self.TimeDataset = self.h5.create_dataset(
                "timestamp",
                (1, 1),
                dtype=np.float64,
                maxshape=(None, 1),
                chunks=True,
                **hdf5plugin.Bitshuffle(),
            )
            self.spectrumDataset = self.h5.create_dataset(
                "spectrum",
                (1, self.vec_length),
                dtype=self.datatype,
                maxshape=(None, self.vec_length),
                **hdf5plugin.Bitshuffle(),
            )
        else:
            self.h5 = h5py.File(fname, "w")
            logger.debug(f"File {fname} created")
            self.h5.attrs["file_name"] = fname
            self.TimeDataset = self.h5.create_dataset(
                "timestamp",
                (1, 1),
                dtype=np.float64,
                maxshape=(None, 1),
                chunks=True,
            )
            self.spectrumDataset = self.h5.create_dataset(
                "spectrum",
                (1, self.vec_length),
                dtype=self.datatype,
                maxshape=(None, self.vec_length),
            )
        return

    def save_data(self):
        if not self.h5:
            self.create_file()
        idx_T = self.TimeDataset.shape[0]
        idx_S = self.spectrumDataset.shape[0]
        self.TimeDataset.resize((idx_T + self.Time.shape[0], 1))
        self.spectrumDataset.resize((idx_S + self.data.shape[0], self.vec_length))
        self.TimeDataset[idx_T:] = self.Time
        self.spectrumDataset[idx_S:, :] = self.data
        logger.debug(f"Data saved to {self.h5.attrs['file_name']}")
        if self.spectrumDataset.nbytes  >= self.size:
            fname = self.h5.attrs["file_name"]
            self.h5.close()
            logger.debug(f"File {fname} closed")
            self.h5 = None
            self.create_file()
            self.n_chunks = 0
        else:
            self.n_chunks += 1
        self.data = np.zeros((1, self.vec_length), dtype=self.datatype)
        self.Time = np.zeros((1, 1), dtype=np.float64)

    def work(self, input_items, output_items):
        for in0 in input_items[0]:
            self._data[:] = np.round(in0, decimals=4)
            self._time = (time.perf_counter_ns() - self._start) / 1e9
            self.data = np.vstack((self.data, self._data))
            self.Time = np.vstack((self.Time, self._time))
            if self.data.nbytes >= self.chunk:
                self.save_data()

        return len(input_items[0])

    def stop(self):
        if self.h5:
            self.save_data()
            fname = self.h5.attrs["file_name"]
            self.h5.close()
            logger.debug(f"File {fname} closed")
        else:
            self.create_file()
            self.save_data()
            fname = self.h5.attrs["file_name"]
            self.h5.close()
            logger.debug(f"File {fname} closed")
        return
