#!/usr/bin/env python
"""
Integradores Temporais — blocos GNU Radio para integração espectral por tempo.
Portado do legado (fixedTimeIntegrator.py e IntegratebyTime.py).

Responsabilidade: acumular espectros durante um intervalo de tempo fixo
e emitir o resultado integrado para o próximo bloco do pipeline.

Dois blocos disponíveis:
- IntegrateByTime: mais simples, emite n_int e elapsed nas saídas
- FixedTimeIntegrator: emite mensagem PMT com metadados ao completar
"""

from datetime import datetime
from time import perf_counter_ns

import numpy as np
import pmt
import pytz
from gnuradio import gr

logger = gr.logger(__name__)


class IntegrateByTime(gr.sync_block):
    """
    Integrador espectral por tempo fixo.
    Portado de IntegratebyTime.py do legado.

    Acumula espectros durante `t_integration` segundos e emite
    a soma junto com n_int (número de integrações) e elapsed (tempo real).

    Args:
        vec_length:    número de canais FFT
        t_integration: tempo de integração em segundos
        n_inputs:      número de entradas paralelas
    """

    def __init__(
        self,
        vec_length:    int   = 1024,
        t_integration: float = 1.0,
        n_inputs:      int   = 1,
    ):
        gr.sync_block.__init__(
            self,
            name="IntegrateByTime",
            in_sig  = [(np.float32, vec_length)] * n_inputs,
            out_sig = [(np.float32, vec_length)] * n_inputs + [np.uint16, np.float32],
        )
        logger.debug("Inicializando IntegrateByTime")

        self.vec_length    = vec_length
        self.t_integration = t_integration
        self.n_inputs      = n_inputs
        self._start        = perf_counter_ns()
        self.n_int         = 0
        self.sum_buffers   = [
            np.zeros(vec_length, dtype=np.float32) for _ in range(n_inputs)
        ]

    def work(self, input_items, output_items) -> int:
        elapsed = 0

        # Acumula até atingir o tempo de integração
        while elapsed < self.t_integration:
            for i in range(self.n_inputs):
                self.sum_buffers[i] += np.sum(input_items[i], axis=0)
            self.n_int += 1
            elapsed = (perf_counter_ns() - self._start) / 1e9

        # Copia somas para as saídas
        for i in range(self.n_inputs):
            output_items[i][:] = self.sum_buffers[i]

        # Emite metadados nas saídas extras
        output_items[self.n_inputs][:]     = np.array(self.n_int,  dtype=np.uint16)
        output_items[self.n_inputs + 1][:] = np.array(elapsed,     dtype=np.float32)

        # Reseta timer e buffers
        self._start      = perf_counter_ns()
        self.n_int       = 0
        self.sum_buffers = [
            np.zeros(self.vec_length, dtype=np.float32) for _ in range(self.n_inputs)
        ]

        return len(output_items[0])


class FixedTimeIntegrator(gr.basic_block):
    """
    Integrador espectral por tempo fixo com mensagem PMT.
    Portado de fixedTimeIntegrator.py do legado.

    Diferente do IntegrateByTime, este bloco emite uma mensagem PMT
    ao completar cada integração com metadados de início, duração e n_int.
    Útil para sincronização com outros blocos via mensagens.

    Args:
        vec_length:    número de canais FFT
        t_integration: tempo de integração em segundos
        sample_rate:   taxa de amostragem em Hz
        intype:        tipo de dado (float, complex, int)
        n_inputs:      número de entradas paralelas
        timezone:      fuso horário para timestamps
    """

    def __init__(
        self,
        vec_length:    int   = 1024,
        t_integration: float = 1.0,
        sample_rate:   float = 20e6,
        intype               = float,
        n_inputs:      int   = 1,
        timezone:      str   = "America/Recife",
    ):
        # Resolve tipo de dado
        if intype == complex:
            self.datatype = np.complex64
        elif intype == float:
            self.datatype = np.float32
        elif intype == int:
            self.datatype = np.int32
        else:
            raise ValueError(f"Tipo não suportado: {intype}")

        gr.basic_block.__init__(
            self,
            name    = "FixedTimeIntegrator",
            in_sig  = n_inputs * [(self.datatype, vec_length)],
            out_sig = n_inputs * [(self.datatype, vec_length)],
        )

        self.vec_length    = vec_length
        self.t_integration = t_integration
        self.sample_rate   = sample_rate
        self.n_inputs      = n_inputs
        self.n_int         = 0
        self._start        = perf_counter_ns()

        # Timestamp de início em UTC
        tz = pytz.timezone(timezone)
        self.start_time = (
            tz.localize(datetime.now())
            .astimezone(pytz.utc)
            .replace(tzinfo=None)
        )

        # Porta de saída de mensagem PMT
        self.message_port_register_out(pmt.intern("trigger"))

    def general_work(self, input_items, output_items) -> int:
        return self.work(input_items, output_items)

    def work(self, input_items, output_items) -> int:
        elapsed = 0

        # Acumula até atingir o tempo de integração
        while elapsed < self.t_integration:
            output_items[:][:] += np.sum(input_items[:], axis=1)
            self.n_int  += 1
            elapsed = (perf_counter_ns() - self._start) / 1e9

        # Emite mensagem PMT com metadados
        msg = self._montar_mensagem_pmt(
            keys   = ["start",                    "elapsed", "n_int"],
            values = [self.start_time.timestamp(), elapsed,   self.n_int],
            types  = ["float",                    "float",   "int"],
        )
        self.message_port_pub(pmt.intern("trigger"), msg)

        # Reseta timer
        self._start = perf_counter_ns()
        self.n_int  = 0

        return len(output_items[0][:]) * self.n_inputs

    def _montar_mensagem_pmt(
        self,
        keys:   list[str],
        values: list,
        types:  list[str],
    ) -> pmt.pmt_t:
        """Monta dicionário PMT com os metadados da integração."""
        msg = pmt.make_dict()
        for k, v, t in zip(keys, values, types, strict=False):
            key = pmt.intern(k)
            if t in ["float", "int"]:
                value = pmt.from_double(float(v))
            elif t == "str":
                value = pmt.string_to_symbol(v)
            elif t == "bool":
                value = pmt.from_bool(v)
            else:
                value = pmt.from_double(float(v))
            msg = pmt.dict_add(msg, key, value)
        return msg