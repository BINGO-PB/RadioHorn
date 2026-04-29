#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: gr_flow_Uirapuru_2024
# Author: LUCIANO BAROSI
# Copyright: MIT
# GNU Radio version: 3.10.11.0

from gnuradio import analog
from gnuradio import blocks
from gnuradio import fft
from gnuradio.fft import window
from gnuradio import gr
from gnuradio.filter import firdes
import sys
import signal
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
from gnuradio import uirapuru
from gnuradio.filter import pfb
import threading




class local_test(gr.top_block):

    def __init__(self):
        gr.top_block.__init__(self, "gr_flow_Uirapuru_2024", catch_exceptions=True)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.samp_rate = samp_rate = 25e6
        self.vec_length = vec_length = 2048
        self.n_channels = n_channels = 4
        self.modes = modes = [59,59]
        self.integration_time = integration_time = 0.5
        self.gain = gain = 31
        self.freq = freq = 1200e6
        self.config = config = "/home/lbarosi/BAROSI/HOME/6000_PYTHONIA/2_Doing/RadioSystem/radiotelescope/data/settings/H5Astro_settings.json"
        self.band = band = 1
        self.addrs = addrs = "addr0=192.168.10.2,addr1=192.168.10.14"
        self.PFB_TAPS = PFB_TAPS = firdes.low_pass(1.0, samp_rate, samp_rate * 4/10,2*samp_rate/25, window.WIN_HAMMING, 6.76)

        ##################################################
        # Blocks
        ##################################################

        self.stream_to_vector_1 = blocks.stream_to_vector(gr.sizeof_gr_complex*1, vec_length)
        self.stream_to_vector_0 = blocks.stream_to_vector(gr.sizeof_gr_complex*1, vec_length)
        self.fft_1 = fft.fft_vcc(vec_length, True, window.blackmanharris(vec_length), True, 1)
        self.fft_0 = fft.fft_vcc(vec_length, True, window.blackmanharris(vec_length), True, 1)
        self.complex_to_mag_squared_1 = blocks.complex_to_mag_squared(vec_length)
        self.complex_to_mag_squared_0 = blocks.complex_to_mag_squared(vec_length)
        self.channelizer_1 = pfb.channelizer_ccf(
            4,
            PFB_TAPS,
            1.0,
            100)
        self.channelizer_1.set_channel_map([])
        self.channelizer_1.declare_sample_delay(0)
        self.channelizer_0 = pfb.channelizer_ccf(
            n_channels,
            PFB_TAPS,
            1.0,
            100)
        self.channelizer_0.set_channel_map([])
        self.channelizer_0.declare_sample_delay(0)
        self.blocks_throttle2_0 = blocks.throttle( gr.sizeof_gr_complex*1, (10*samp_rate), True, 0 if "auto" == "auto" else max( int(float(0.1) * (10*samp_rate)) if "auto" == "time" else int(0.1), 1) )
        self.analog_noise_source_x_0 = analog.noise_source_c(analog.GR_GAUSSIAN, 1, 0)
        self.add_xx_0_1 = blocks.add_vcc(1)
        self.add_xx_0 = blocks.add_vcc(1)
        self.IntegratebyTime = uirapuru.IntegratebyTime(vec_length, integration_time, 2)
        self.H5df5sink = uirapuru.HDF5sink("float32", 2, samp_rate, vec_length, freq, modes, config, band)


        ##################################################
        # Connections
        ##################################################
        self.connect((self.IntegratebyTime, 2), (self.H5df5sink, 2))
        self.connect((self.IntegratebyTime, 0), (self.H5df5sink, 0))
        self.connect((self.IntegratebyTime, 1), (self.H5df5sink, 1))
        self.connect((self.IntegratebyTime, 3), (self.H5df5sink, 3))
        self.connect((self.add_xx_0, 0), (self.stream_to_vector_0, 0))
        self.connect((self.add_xx_0_1, 0), (self.stream_to_vector_1, 0))
        self.connect((self.analog_noise_source_x_0, 0), (self.blocks_throttle2_0, 0))
        self.connect((self.blocks_throttle2_0, 0), (self.channelizer_0, 0))
        self.connect((self.blocks_throttle2_0, 0), (self.channelizer_1, 0))
        self.connect((self.channelizer_0, 3), (self.add_xx_0, 3))
        self.connect((self.channelizer_0, 2), (self.add_xx_0, 2))
        self.connect((self.channelizer_0, 1), (self.add_xx_0, 1))
        self.connect((self.channelizer_0, 0), (self.add_xx_0, 0))
        self.connect((self.channelizer_1, 1), (self.add_xx_0_1, 1))
        self.connect((self.channelizer_1, 2), (self.add_xx_0_1, 2))
        self.connect((self.channelizer_1, 3), (self.add_xx_0_1, 3))
        self.connect((self.channelizer_1, 0), (self.add_xx_0_1, 0))
        self.connect((self.complex_to_mag_squared_0, 0), (self.IntegratebyTime, 0))
        self.connect((self.complex_to_mag_squared_1, 0), (self.IntegratebyTime, 1))
        self.connect((self.fft_0, 0), (self.complex_to_mag_squared_0, 0))
        self.connect((self.fft_1, 0), (self.complex_to_mag_squared_1, 0))
        self.connect((self.stream_to_vector_0, 0), (self.fft_0, 0))
        self.connect((self.stream_to_vector_1, 0), (self.fft_1, 0))


    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.set_PFB_TAPS(firdes.low_pass(1.0, self.samp_rate, self.samp_rate * 4/10, 2*self.samp_rate/25, window.WIN_HAMMING, 6.76))
        self.blocks_throttle2_0.set_sample_rate((10*self.samp_rate))

    def get_vec_length(self):
        return self.vec_length

    def set_vec_length(self, vec_length):
        self.vec_length = vec_length
        self.fft_0.set_window(window.blackmanharris(self.vec_length))
        self.fft_1.set_window(window.blackmanharris(self.vec_length))

    def get_n_channels(self):
        return self.n_channels

    def set_n_channels(self, n_channels):
        self.n_channels = n_channels

    def get_modes(self):
        return self.modes

    def set_modes(self, modes):
        self.modes = modes

    def get_integration_time(self):
        return self.integration_time

    def set_integration_time(self, integration_time):
        self.integration_time = integration_time

    def get_gain(self):
        return self.gain

    def set_gain(self, gain):
        self.gain = gain

    def get_freq(self):
        return self.freq

    def set_freq(self, freq):
        self.freq = freq

    def get_config(self):
        return self.config

    def set_config(self, config):
        self.config = config

    def get_band(self):
        return self.band

    def set_band(self, band):
        self.band = band

    def get_addrs(self):
        return self.addrs

    def set_addrs(self, addrs):
        self.addrs = addrs

    def get_PFB_TAPS(self):
        return self.PFB_TAPS

    def set_PFB_TAPS(self, PFB_TAPS):
        self.PFB_TAPS = PFB_TAPS
        self.channelizer_0.set_taps(self.PFB_TAPS)
        self.channelizer_1.set_taps(self.PFB_TAPS)




def main(top_block_cls=local_test, options=None):
    tb = top_block_cls()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        sys.exit(0)

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    tb.start()
    tb.flowgraph_started.set()

    tb.wait()


if __name__ == '__main__':
    main()
