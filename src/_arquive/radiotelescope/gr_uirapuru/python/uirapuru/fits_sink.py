#!/usr/bin/env python

import time
from datetime import datetime

import numpy as np
from astropy.io import fits
from gnuradio import gr

logger = gr.logger("FITS_SINK")


class fits_sink(gr.sync_block):
    """
    Block saves data to a FITS file.
    """

    def __init__(
        self,
        intype,
        size,
        n_inputs,
        vec_length,
        prefix="default.fit",
        compression=False,
    ):
        self.Start = datetime.now()
        self.size = fits_sink.to_bytes(size)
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
            name="fits_sink",
            in_sig=n_inputs * [(self.datatype, self.vec_length)],
            out_sig=None,
        )
        self.n_samples = int(size * 1024**2 // (np.dtype(float).itemsize * vec_length))
        self.prefix = prefix
        self.compression = compression
        self.data = np.zeros(
            (1, self.vec_length), dtype=self.datatype
        )
        self._data = np.zeros((1, self.vec_length), dtype=self.datatype)
        self.Time = np.zeros(1, dtype=np.float64)
        self._start = time.perf_counter_ns()
        self.n_inputs = n_inputs
        self.part = 0

    @staticmethod
    def to_bytes(value_mb):
        return value_mb * 1024 * 1024

    def create_hdu(self, data, header=None):
        if self.compression:
            hdu = fits.CompImageHDU(
                data,
                header=header,
                name="COMPRESSED_IMAGE",
                compression_type="RICE_1",
            )
        else:
            hdu = fits.PrimaryHDU(data, header=header)
        return hdu

    def set_header(self):
        header = fits.Header()
        header["SIMPLE"] = "T"
        header["EXTEND"] = "T"
        return header

    def save_data(self):
        self.part += 1
        fname = (
            self.prefix
            + "_"
            + self.Start.strftime("%Y_%m_%d_%H_%M_%S")
            + f"_{self.part:02d}"
            + ".fit"
        )
        header = self.set_header()
        hdu0 = fits.PrimaryHDU(self.Time, header)
        hdu = self.create_hdu(self.data, None)
        hdul = fits.HDUList([hdu0, hdu])
        hdul.writeto(fname, output_verify="ignore")
        hdul.close()
        logger.debug(f"Data saved to {fname}")
        
        self.data = np.zeros(
            (1, self.vec_length), dtype=self.datatype
        )
        self.Time = np.zeros(1, dtype=np.float64)


    def work(self, input_items, output_items):
            for in0 in input_items[0]:
                self._data[:] = np.round(in0, decimals=4)
                self._time = (time.perf_counter_ns() - self._start) / 1e9
                self.data = np.vstack((self.data, self._data))
                self.Time = np.vstack((self.Time, self._time))
                if self.data.nbytes >= self.size:
                    self.save_data()

            return len(input_items[0])
        
        
    def stop(self):
        self.save_data()
        return
