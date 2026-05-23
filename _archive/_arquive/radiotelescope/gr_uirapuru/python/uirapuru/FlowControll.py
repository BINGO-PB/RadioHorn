#!/usr/bin/env python
#
# Copyright 2024 Luciano Barosi.
#
# SPDX-License-Identifier: GPL-3.0-or-later
#


import pmt
from gnuradio import gr


class FlowControll(gr.sync_block):
    """
    docstring for block FlowControll
    """
    def __init__(self):
        gr.sync_block.__init__(self,
            name="FlowControll", in_sig=None, out_sig=None
            )

        self.message_port_register_in(pmt.intern("IN"))
        self.message_port_register_out(pmt.intern("OUT"))
        self.set_msg_handler(gr.pmt.intern("IN"), self.commands)


    def forecast(self, noutput_items, ninputs):
        # ninputs is the number of input connections
        # setup size of input_items[i] for work call
        # the required number of input items is returned
        #   in a list where each element represents the
        #   number of required items for each input
        ninput_items_required = [noutput_items] * ninputs
        return ninput_items_required

    def general_work(self, input_items, output_items):
        # For this sample code, the general block is made to behave like a sync block
        ninput_items = min([len(items) for items in input_items])
        noutput_items = min(len(output_items[0]), ninput_items)
        output_items[0][:noutput_items] = input_items[0][:noutput_items]
        self.consume_each(noutput_items)
        return noutput_items

    def commands(self, msg):
        pass
