#!/usr/bin/env python
#
# Copyright 2024 [lbarosi].
#
# SPDX-License-Identifier: GPL-3.0-or-later
#


from datetime import datetime
from time import perf_counter_ns

import numpy as np
import pmt
import pytz
from gnuradio import gr


class integration_block(gr.sync_block):
    def __init__(
        self,
        t_integration=1.0,
        sample_rate=1.0,
        intype=float,
        n_inputs: int = 1,
        vec_length: int = 1024,
    ):
        self.tz = pytz.timezone('America/Recife')
        self.vec_length = vec_length
        self.n_inputs = n_inputs
        if intype == complex:
            self.datatype = np.complex64
        elif intype == float:
            self.datatype = np.float32
        elif intype == int:
            self.datatype = np.int32
        else:
            raise
        gr.basic_block.__init__(
            self,
            name="fixedTimeIntegrator",
            in_sig=n_inputs * [(self.datatype, self.vec_length)],
            out_sig=n_inputs * [(self.datatype, self.vec_length)],
        )

        self.t_integration = t_integration
        self.sample_rate = sample_rate
        self.n_int = 0
        self._start = perf_counter_ns()
        self.timezone = pytz.timezone('America/Recife')
        self.start_time = self.timezone.localize(datetime.now()).astimezone(pytz.utc).replace(tzinfo=None)
        # Message Ports
        self.message_port_register_out(pmt.intern("trigger"))

    def general_work(self, input_items, output_items):
        noutputs = self.work(input_items, output_items)
        return noutputs

    def work(self, input_items, output_items):
        elapsed = 0
        while elapsed < self.t_integration:
            output_items[:][:] += np.sum(input_items[:], axis=1)
            self.n_int += 1
            elapsed = (perf_counter_ns() - self._start) / 1e9

        # Emit a message indicating completion
        keys = ["start", "elapsed", "n_int"]
        values = [self.start_time.timestamp(), elapsed, self.n_int]
        types = ["datetime", "float", "int"]
        msg = self.message_to_pmt(keys, values, types)
        self.message_port_pub(pmt.intern("trigger"), msg)

        # Reset the timer
        self._start = perf_counter_ns()
        elapsed = 0
        self.n_int = 0
        return len(output_items[0][:]) * self.n_inputs


    def message_to_pmt(self, keys, values, types):
        msg = pmt.make_dict()
        for k, v, t in zip(keys, values, types, strict=False):
            key = pmt.intern(k)
            if t in ["float", "int"]:
                value = pmt.from_double(v)
            elif t == "str":
                value = pmt.to_string(v)
            elif t == "bool":
                value = pmt.from_bool(v)
            elif t == "Datetime":
                value = pmt.to_pmt(v)
            msg = pmt.dict_add(msg, key, value)
        return msg
