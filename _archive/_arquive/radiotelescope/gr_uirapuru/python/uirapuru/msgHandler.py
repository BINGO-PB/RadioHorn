#!/usr/bin/env python
##############################################################################
#-----------------------------------------------------------------------------
# GNURADIO pmt utilities
#-----------------------------------------------------------------------------
##############################################################################

from datetime import datetime
from typing import Any, Enum

import pandas as pd
import pmt
import pytz
from pmt.pmt_python import pmt_base
from pydantic import BaseModel, Field, create_model


# Utility Functions ############################################################
#------------------------------------------------------------------------------#
def get_tsUTC(timezone, date):
        return timezone.localize(date).astimezone(pytz.utc).replace(tzinfo=None).timestamp()


def get_tsNOW(self, date):
        return self.timezone.localize(datetime.now()).astimezone(pytz.utc).replace(tzinfo=None).timestamp()
#------------------------------------------------------------------------------#
class ActionTypes(str, Enum):
    SET = "SET"
    GET = "GET"
    LOCK = "LOCK"
    UNLOCK = "UNLOCK"
    ECHO = "ECHO"
    PUB = "PUB"
    INFO = "INFO"
    STATUS = "STATUS"

class Packet(BaseModel):
    """Basic Model for Message Packets."""
    src: str|None
    dst: str|None
    ts_UTC: float = Field(default_factory=get_tsNOW)
    header: str|None
    block: str|None
    actions: list[ActionTypes]|None
    keys: list[str]|None
    values: list[str]|None



class StateFactory:
    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def __call__(self, *args, **kwargs) -> Any:
        config_dict = self.configure(*args, **kwargs)
        obj = create_model("State", **{k: (type(v), ...) for k, v in config_dict.items()})
        return obj(**config_dict)

    def configure(self, *args, **kwargs) -> dict:
        return self.kwargs


class ActionFactory:
    def __init__(self, packet: Packet):
        self.packet = packet
        self.callbacks = []

    def Run(self, state):
        for ii, action in enumerate(self.packet.actions):
            packet = self.packet.model_update(actions=[self.packet.values[packet]], keys=[self.packet.keys[packet]], values=[self.packet.values[packet]])
            if action == ActionTypes.SET:
                self.set(state, packet)
            elif action == ActionTypes.GET:
                self.get(state, packet)
            elif action == ActionTypes.LOCK:
                self.lock(state, packet)
            elif action == ActionTypes.UNLOCK:
                self.unlock(state, packet)
            elif action == ActionTypes.ECHO:
                self.echo(state, packet)
            elif action == ActionTypes.PUB:
                self.pub(state, packet)
            elif action == ActionTypes.INFO:
                self.info(state, packet)
            elif action == ActionTypes.STATUS:
                self.status(state, packet)
        return self.actions

    def set(self, state, packet):
        for key, value in zip(self.packet.keys, self.packet.values, strict=False):
            if hasattr(state, key):
                setattr(state, key, value)

    def get(self, state, packet):
        for key in packet.keys:
            if hasattr(state, key):
                value = getattr(state, key)
                src = state.blockname
                dst = "Flow"
                action = "SET"
                self.callbacks.append(Packet(src=src, dst=dst, header=action, block=state.blockname, actions=[action], keys=[key], values=[value]))

    def lock(self, state, packet):
        has_lock = any(method=="lock" for method in dir(globals()[state.blockname]))
        if has_lock:
            state.blockname.lock()
        if state.blockname == "Router":
            src = "Router"
            dst = "Flow"
            action = "LOCK"
            self.callbacks.append(Packet(src=src, dst=dst, header=action, block=state.blockname, actions=[action], keys=[state.blockname], values=[state.blockname]))


    def unlock(self, state, packet):
        has_unlock = any(method=="unlock" for method in dir(globals()[state.blockname]))
        if has_unlock:
            state.blockname.unlock()
        if state.blockname == "Router":
            src = "Router"
            dst = "Flow"
            action = "UNLOCK"
            self.callbacks.append(Packet(src=src, dst=dst, header=action, block=state.blockname, actions=[action], keys=[state.blockname], values=[state.blockname]))

    def echo(self, state, packet):
        if state.blockname == "Router":
            src = "Router"
            dst = "Flow"
            action = "ECHO"
            self.callbacks.append(Packet(src=src, dst=dst))

    def pub(self, state, packet):
        if state.blockname == "Router":
            src = "Router"
            dst = "ZMQ"
            self.callbacks.append(Packet(src=src, dst=dst, action="SUB",header="Broadcasting"))

    def info(self, state, packet):
        if state.blockname == "Router":
            dst = packet.value
            src = "Router"
            packet = packet.model_update(dst=dst, src=src)
            self.store()

    def store(self):
        pass


class ActionHandler(ActionFactory, StateFactory):

    def __call__(self, packets, *args, **kwargs):
        self.state = self.make_state(*args, **kwargs)
        self.Run(self.state)
        pending_ZMQ = [packet for packet in self.callbacks if packet.dst=="ZMQ"]
        pending_PMT = [packet for packet in self.callbacks if packet.dst=="Flow"]
        return pending_ZMQ, pending_PMT


    def make_state(self, *args, **kwargs):
        state = StateFactory(*args, **kwargs)
        return state



class PacketHandler:
    """Utilities to prepare sending and fetching PMT messages."""
    def __init__(self, packet: Packet|dict[Any]|pmt_base=None, timezone=None, filename=None):

        self.timezone = (
            pytz.timezone("America/Recife")
            if not timezone
            else pytz.timezone(timezone)
        )
        self.packet = self.packet_load(packet)
        self._filename = filename

        @property
        def filename(self):
            return self._filename

        @filename.setter
        def filename(self, filename):
            self._filename = filename


    def packet_load(self, packet):
        if isinstance(packet, Packet):
            return packet
        else:
            return self.to_packet(packet)


    def _to_pmt(keys, values):
        msg = pmt.make_dict()
        for k, v in zip(keys, values, strict=False):
            key = pmt.intern(k)
            value = pmt.to_pmt(v)
            msg = pmt.dict_add(msg, key, value)
        return msg


    def _strip_to_flow(self, packt: Packet):
        flow_packt = packt.model_dump()
        [flow_packt.pop(key) for key in flow_packt if (key not in ["blocks", "actions", "keys", "values"]) and (flow_packt["dst"]=="Flow")]
        return flow_packt


    def _strip_to_block(self, packt: Packet, block: str):
        block_packt = packt.model_dump()
        [block_packt.pop(key) for key in block_packt if (key not in ["actions", "keys", "values"]) and (block.packt["block"]==block) and (block_packt["src"] in ["Flow", None]) and (block_packt["dst"] in ["Flow", None])]
        return block_packt


    def _dress_to_lan(self, packt: Packet):
        lan_packt = packt.model_dump()
        lan_packt["dst"] = "LAN"
        lan_packt["src"] = "Flow"
        lan_packt["tsUTC"] = get_tsNOW()
        return lan_packt


    def to_pmt(self):
        _msg = self.packet.model_dump()
        return self._to_pmt(_msg.keys(), _msg.values())


    def to_dict(self, msg):
        return msg.model_dump()

    def _to_packet(self, msg):
        if pmt.is_dict(msg):
            return Packet(**self.to_dict(msg))
        elif isinstance(msg, dict):
            return Packet.model_validate(msg)


    def to_json(self, msg, oneliner):
        if msg and pmt.is_dict(msg):
            msg = (self.to_dict(msg))
        return msg.model_dump_json()


    def to_file(self, packets, filename=None):
        msgs = pd.Dataframe(packets)
        with pd.HDFStore(filename) as store:
            store.append("/Metadata/Packets", msgs, format="table", data_columns=True, min_itemsize={'values': 50})



class MsgHandler(PacketHandler):
    """Class to be used inside GNURadio blocks to handle messages."""
    def __init__(self, timezone=None, blockname=None, OUT=None):

        super().__init__(packet=None, timezone=timezone)
        self.Start = self.get_tsUTC(datetime.now)
        self.dst = "Router"
        self.blockname = blockname
        self.OUT = "OUT"

    @property
    def blockname(self):
        return self._blockname

    @blockname.setter
    def blockname(self, blockname):
        self._blockname = blockname

    @property
    def dst(self):
        return self._dst

    @dst.setter
    def dst(self, dst):
        self._dst = dst


    def _msg_factory(self, packet):
        msg = packet.to_pmt()
        self.message_port_pub(pmt.intern(self.OUT), msg)

    def _request(self, packet):
        header = "Request to Router)"
        src = self.blockname
        packet = packet.model_update(dst=self.dst, header=header, src=src)
        self._msg_factory(packet)

    def request(self, actions, keys, values):
        packet = Packet(src=self.blockname, dst="Router", ts_UTC=get_tsNOW(), header="Request", block=self.blockname, actions=actions, keys=keys, values=values)
        self._request(packet)

    def _response(self, packet):
        header = "Response from Router"
        src = self.blockname
        packet = packet.model_update(dst="Flow", header=header, src=src)
        self._msg_factory(packet)

    def response(self, actions, keys, values):
        packet = Packet(src=self.blockname, dst="Flow", ts_UTC=get_tsNOW(), header="Response", block=self.blockname, actions=actions, keys=keys, values=values)
        self._response(packet)


    def parse_response(self, msg):
        packet = self.packet_load(msg)
        return packet


    def process_incoming(self, msg):
        packet = self.parse_response(msg)
        IN, OUT = ActionHandler(packet)


    def process_queue(self, msg):
        packet = self.parse_response(msg)
        IN, OUT = ActionHandler(packet)

        # Processar e remover pacotes da lista IN
        while IN:
            packet = IN[0]
            self._msg_factory(packet)
            IN.pop(0)
