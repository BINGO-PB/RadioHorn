#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
# Copyright 2024 Luciano Barosi.
#
# SPDX-License-Identifier: GPL-3.0-or-later
#



from gnuradio import gr

class Router(gr.hier_block2):
    """
    docstring for block Router
    """
    def __init__(self):
        gr.hier_block2.__init__(self,
            "Router",
            gr.io_signature(<+MIN_IN+>, <+MAX_IN+>, gr.sizeof_<+ITYPE+>),  # Input signature
            gr.io_signature(<+MIN_OUT+>, <+MAX_OUT+>, gr.sizeof_<+OTYPE+>)) # Output signature

        # Define blocks and connect them
        self.connect()
