#!/usr/bin/env python
#
# Copyright 2024 gr-uirapuru author.
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
#!/usr/bin/env python

import time
from datetime import datetime
from pathlib import Path

import hdf5plugin
import numpy as np
import pmt
import pytz
from gnuradio import gr

from radiotelescope.controller.h5Handler import h5Attrs, h5Handler

logger = gr.logger("HDF5_SINK")


class h5ThreadedSink(gr.sync_block):
    """
    File sink block for GNU Radio that writes data to an HDF5 file.
    """

    def __init__(
        self,
        intype=float,
        n_inputs=1,
        sample_rate=1e6,
        vec_length=1024,
        freq=1e9,
        chunk_Mb=200,
        size_Mb=1024,
        compression=None,
        prefix=None,
        timezone="America/Recife",
    ):
        # Inicializando parâmetros
        self.__t0 = time.perf_counter_ns()
        self.__beat = self.__t0
        self.__dataflow = np.zeros((n_inputs, 1), dtype=np.float64)

        self.datatype = self._set_datatype(intype)
        self.vec_length = vec_length
        self.freq = freq
        self.sample_rate = sample_rate
        self.n_inputs = n_inputs
        self.frequencies = None
        self.modes = ["SKY" for _ in range(n_inputs)]
        self._bands = [1]

        self.size = h5ThreadedSink.to_bytes(size_Mb)
        self.prefix = prefix
        self.compression = (
            compression
            if compression
            else hdf5plugin.Bitshuffle(nelems=0, cname="lz4")
        )
        self.chunk = h5ThreadedSink.to_bytes(chunk_Mb)

        self.buffer = self._get_buffer_size()
        self.modes = ["SKY" for _ in range(n_inputs)]
        # Preparando datasets
        self.data = np.zeros(
            (self.n_inputs, self.vec_length, 1), dtype=self.datatype
        )
        self.timezone = (
            pytz.timezone("America/Recife")
            if not timezone
            else pytz.timezone(timezone)
        )
        self.Start = datetime.now(tz=self.timezone)

        self.h5file = None
        self.h5factory = None

        self.reset_all()

        gr.sync_block.__init__(
            self,
            name="h5ThreadedSink",
            in_sig=n_inputs * [(self.datatype, self.vec_length)],
            out_sig=None,
        )

        self.message_port_register_in(pmt.intern("timestamps"))
        self.message_port_register_in(pmt.intern("runtime_params"))
        self.message_port_register_out(pmt.intern("heartbeat"))
        self.set_msg_handler(gr.pmt.intern("timestamps"), self.register_msg)
        self.set_msg_handler(gr.pmt.intern("runtime_params"), self.set_vars)


    def set_frequencies(self, freq):
        _freqs = np.linspace(
            freq - self.sample_rate / 2,
            freq + self.sample_rate / 2,
            self.vec_length,
        )
        return _freqs


    def _set_bands(self, freq, sample_rate, fraction=0.8):
        width = sample_rate * fraction
        limits = np.arange(1150, 1301, width)
        bands = [[a, b] for a, b in zip(limits[:-1], limits[1:], strict=False)] + [
            [1410, 1430]
        ]
        for i, band in enumerate(bands):
            if freq >= band[0] and freq <= band[1]:
                _band = i
                break
        return band

    def _set_datatype(self, datatype):
        if datatype == complex:
            return np.complex64
        elif datatype == float:
            return np.float32
        elif datatype == int:
            return np.int32
        else:
            raise

    def _get_buffer_size(self):
        byte_size = np.array(1, dtype=self.datatype).itemsize
        line_data_size = self.n_inputs * (
            self.vec_length * byte_size + 5 * byte_size
        )
        return int(self.chunk / line_data_size)

    @staticmethod
    def to_bytes(value_mb):
        return value_mb * 1024 * 1024

    def register_msg(self, msg):
        if pmt.is_dict(msg):
            start = pmt.to_python(pmt.dict_ref(msg, pmt.intern("start"), pmt.PMT_NIL))
            elapsed = pmt.to_double(pmt.dict_ref(msg, pmt.intern("elapsed"), pmt.PMT_NIL))
            n_int = pmt.to_long(pmt.dict_ref(msg, pmt.intern("n_int"), pmt.PMT_NIL))
            print(f"Received message: start={start}, elapsed={elapsed}, n_int={n_int}")


        # timestamps = np.array(
        #     ([msg_dict["start_field"]]),
        #     dtype="datetime64[s]",
        # )
        # n_int = np.array([msg_dict["n_int"]])
        # delta_t = np.array([msg_dict["elapsed"]])
        # integ_data = np.array([[n_int], [delta_t]])
        # self.Timestamp_ = np.append(self.Timestamp_, timestamps)
        # self.Integration = np.append(self.Integration, integ_data)

    def set_vars(self, msg):
        if msg:
            params = pmt.to_python(msg)
        else:
            params = {"modes": self._modes, "freq": self.freq}
        _band = self.band
        changed_mode = self.modes == params["modes"]
        changed_band = self._band == self.band(self.freq)
        if changed_band or changed_mode:
            self.save_data(_band)
            self.frequencies = self.set_frequencies(self.freq)
            self.band = self.band(self.freq)
            self._modes = params["modes"]
            self.h5factory.add_band_dataset(self.band)
            self.clear_all()

    def reset_all(self):
        self._h5_factory()
        flag = bool(self.h5file)
        self.band = self._set_bands(self.freq, self.sample_rate)
        self.data = np.zeros(
            (self.n_inputs, self.vec_length, 1), dtype=self.datatype
        )
        self.Time = np.zeros((self.n_inputs, 1), dtype=np.float64)
        self.n_chunks = 0
        if flag:
            self.Integration = np.zeros((2, self.buffer), dtype=np.float64)
            self.Timestamp_ = np.zeros((2, self.buffer), dtype="datetime64[s]")
            self.Timestamp = np.zeros((2, self.buffer), dtype=np.float64)
            self.frequencies = self.set_frequencies(self.freq)
            self._band = None

            self.Start = datetime.now()

            self.time = np.zeros((self.n_inputs, 1), dtype=np.float64)
            self._start = (
                np.ones((self.n_inputs, 1), dtype=np.float64)
                * time.perf_counter_ns()
            )
            self.n_chunks = 0
            self.frequencies = self.set_frequencies(self.freq)

    def _h5_factory(self, force=False):
        fname = self.prefix + "_" + self.Start.strftime("%Y_%m_%d_%H_%M_%S")
        path = Path(fname).parent
        fname = Path(fname).name
        if not self.h5file:
            h5factory = h5Handler(
                str(path),
                str(fname),
                n_beams=self.n_inputs,
                bands=[0],
                n_fft=self.vec_length,
                chuncks=self.buffer,
                multipart=True,
            ).make(force=force)
            self.h5file = h5factory.h5file
            # self.set_attrs()
            self.h5factory = h5factory
            return

    def save_data(self, band):
        if not isinstance(self.frequencies, np.ndarray):
            self.frequencies = self.set_frequencies(self.freq)
        ds_prefix = [
            f"/Beams/Beam_{i}/Bands/Band_{band}/" for i in range(self.n_inputs)
        ]
        ds_SKY = []
        ds_Cal = []
        for ii, mode in enumerate(self.modes):
            if mode == "SKY":
                _ds_prefix = ds_prefix[ii] + "Astronomy"
                ds_SKY = [
                    f"{_ds_prefix}/Data",
                    f"{_ds_prefix}/Integration",
                    f"{_ds_prefix}/Timestamps",
                ]
            else:
                _ds_prefix = ds_prefix[ii] + "Calibration"
                ds_Cal = [
                    f"{_ds_prefix}/Data",
                    f"{_ds_prefix}/Integration",
                    f"{_ds_prefix}/Timestamps",
                ]

        ds = ds_SKY + ds_Cal
        self.time_UTC = self.to_UTC(self.time, self.Start)
        # self.Timestamp = np.vstack([self.time_UTC, self.Timestamp_])
        self.Timestamp = self.Timestamp_
        ds_DATA = [self.data[i] for i in range(self.n_inputs)]
        ds_Integration = [self.Integration for i in range(self.n_inputs)]
        ds_Time = [self.Timestamp for i in range(self.n_inputs)]
        ds_Frequencies = [self.frequencies for i in range(self.n_inputs)]
        ds_F_name = [
            f"/Beams/Beam_{i}/Bands/Band_{band}/" for i in range(self.n_inputs)
        ] + ["/Metadata/Obs_Params/Frequencies"]
        ds = [*ds, *ds_F_name]
        datasets = [*ds_DATA, *ds_Integration, *ds_Time, *ds_Frequencies]
        attributes = self.set_attrs()
        dict_Attrs = attributes[0]
        ds_name = attributes[1]
        params = attributes[2]

        ds = [*ds, *ds_name]
        datasets = [*datasets, *params]

        self.h5factory.write(ds, datasets, dict_Attrs)

        if len(self.h5file.id.get_file_image()) >= self.size:
            fname = self.h5file.attrs["filename"]
            self.h5file.close()
            logger.debug(f"File {fname} closed")
            self.clear_all()
        else:
            self.n_chunks += 1
        self.data = np.zeros(
            (self.n_inputs, self.vec_length, 1), dtype=self.datatype
        )

    def set_attrs(self):
        dict_tpl = h5Attrs
        dict_Attrs = {}
        ds_names = []
        params = []
        for beam in range(self.n_inputs):
            band = self.band[-1]
            ds_name = f"/Beams/Beam_{beam}/Bands/Band_{band}/Astronomy/"
            dict_Attrs.update({ds_name: dict_tpl["Astronomy"]})
            ds_name = f"/Beams/Beam_{beam}/Bands/Band_{band}/Calibration/"
            dict_Attrs.update({ds_name: dict_tpl["Calibration"]})
            ds_name = f"/Beams/Beam_{beam}/Bands/Band_{band}/Astronomy/Metadata"
            dict_Attrs.update({ds_name: dict_tpl["Astronomy/Metadata"]})
            ds_name = (
                f"/Beams/Beam_{beam}/Bands/Band_{band}/Calibration/Metadata"
            )
            dict_Attrs.update({ds_name: dict_tpl["Astronomy/Metadata"]})
            ds_name = f"/Beams/Beam_{beam}/Bands/Band_{band}/Metadata/Obs_params/Frequencies"
            dict_Attrs.update({
                ds_name: dict_tpl["Metadata/Obs_params/Frequencies"]
            })
            ds_name = "/Config"
            dict_Attrs.update({ds_name: dict_tpl["Config"]})
            ####
            name = (
                f"/Beams/Beam_{beam}/Bands/Band_{band}/Astronomy/Metadata"
                if self.modes[beam] == "SKY"
                else f"/Beams/Beam_{beam}/Bands/Band_{band}/Calibration/{self.modes[beam]}/Metadata"
            )
            ds_names.append(name)
            params.append(
                np.array([
                    beam,
                    band,
                    self.modes[beam],
                    self.sample_rate,
                    np.mean(self.Integration[0, :]),
                    beam,
                    "USRP",
                    self.Timestamp[0, 0],
                    self.Timestamp[0, -1],
                    self.Timestamp.shape[1],
                    (self.Timestamp[0, -1] - self.Timestamp[0, 0]).astype(
                        np.int32
                    ),
                    # self.frequencies[0],
                    # self.frequencies[-1],
                    # self.frequencies.shape[1],
                ])
            )
            return [dict_Attrs, ds_name, params]

    def to_UTC(self, timerange, start=None):
        start = np.array(
            self.timezone.localize(start)
            .astimezone(pytz.utc)
            .replace(tzinfo=None),
            dtype="datetime64[s]",
        )
        timerange = np.array(timerange, dtype="timedelta64[s]")
        timerange = start + timerange
        return timerange

    def work(self, input_items, output_items):
        n_samples = input_items[0].shape[1]
        input_array = np.array(input_items)
        self.__dataflow += input_array[:].size

        timestamps = np.linspace(
            self._start, time.perf_counter_ns(), num=n_samples
        ).reshape(self.n_inputs, 1, -1)

        self.time = np.append(
            self.time,
            (timestamps.reshape(1, -1) - self._start.reshape(-1, 1)) / 1e9,
            axis=1,
        )

        self.data = np.append(
            self.data,
            np.array(input_items).reshape(self.n_inputs, self.vec_length, -1),
            axis=2,
        )
        buffer_full = self.data.shape[2] >= self.buffer
        if buffer_full:
            self.save_data(self.band)
            self.heartbeat("FILE")
        if time.perf_counter_ns() - self.__beat >= 6e11:
            self.heartbeat("INCOMING")
            self.__beat = time.perf_counter_ns()
        return len(input_items[0])

    def set_msg(self, key):
        if key == "FILE":
            msg = {
                "Comment": "Data Chunck saved to disk.",
                "Time [UT]": pytz.localize(datetime.now())
                .astimezone(pytz.utc)
                .replace(tzinfo=None)
                .isoformat(),
                "File": self.h5file.attrs["filename"],
                "STATUS": "closed" if self.h5file else "open",
            }
        elif key == "INCOMING":
            msg = {
                "Comment": "Samples incoming",
                "N_Beams": self.n_inputs,
                "N_Samples": self.vec_length,
                "N_FFT": self.vec_length,
                "Sample Rate": self.sample_rate,
                "Averaged_Flow": (self.__dataflow.size * 8 / 600) / (1024**2),
                "Uptime": time.perf_counter_ns() - self.__t0,
            }
        return msg

    def heartbeat(self, key):
        msg_dict = self.set_msg(key)
        message = pmt.to_pmt(msg_dict)
        self.message_port_pub(pmt.intern("heartbeat"), message)

    def stop(self):
        if self.h5file:
            self.save_data(self.band)
            fname = self.h5file.attrs["filename"]
            self.h5file.close()
            logger.debug(f"File {fname} closed")
        else:
            self._h5_factory(self.attrs)
            self.save_data(self.band)
            fname = self.h5file.attrs["filename"]
            self.h5file.close()
            logger.debug(f"File {fname} closed")
        return
