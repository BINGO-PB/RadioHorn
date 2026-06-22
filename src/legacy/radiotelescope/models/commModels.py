###############################################################################
# HDF5Model.py
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION: This module contains the Pydantic models for the HDF5 file structure.
# LICENSE: MIT
###############################################################################

__version__ = "1.0.0"

from enum import Enum
from typing import Any

from pydantic import BaseModel, field_validator
from pydantic.networks import IPvAnyAddress


# Enums for protocol-related constants
class ProtoFamily(str, Enum):
    AF_INET = "AF_INET"
    AF_UNIX = "AF_UNIX"


class ProtoType(str, Enum):
    SOCK_STREAM = "SOCK_STREAM"
    SOCK_DGRAM = "SOCK_DGRAM"


class ProtocolEnum(str, Enum):
    TCP = "TCP"
    UDP = "UDP"
    SSH = "SSH"
    SERIAL = "SERIAL"


class InterfaceType(str, Enum):
    LAN = "LAN"
    WAN = "WAN"
    PHYSICAL = "PHYSICAL"
    NET = "NET"


# Base protocol model
class Protocol(BaseModel):
    family: ProtoFamily
    type: ProtoType
    interface_type: InterfaceType
    protocol: ProtocolEnum
    addr: list[str | IPvAnyAddress]
    description: str | None = None
    name: str | None = None
    opts: dict[str, str] | None = None
    status: bool|None = None

    @field_validator("protocol")
    def convert_protocol(cls, value):
        """
        Convert string to ProtocolEnum if necessary.
        """
        if isinstance(value, str):
            try:
                return ProtocolEnum(value)
            except ValueError:
                raise ValueError(f"Invalid protocol: {value}.")  # noqa: B904, TRY003
        return value

    @field_validator("family")
    def convert_family(cls, value):
        """
        Convert string to ProtoFamily if necessary.
        """
        if isinstance(value, str):
            try:
                return ProtoFamily(value)
            except ValueError:
                raise ValueError(f"Invalid family: {value}.")  # noqa: B904, TRY003
        return value

    @field_validator("type")
    def convert_type(cls, value):
        """
        Convert string to ProtoType if necessary.
        """
        if isinstance(value, str):
            try:
                return ProtoType(value)
            except ValueError:
                raise ValueError(f"Invalid type: {value}. ")  # noqa: B904, TRY003
        return value

    @field_validator("interface_type")
    def convert_interface_type(cls, value):
        """
        Convert string to InterfaceType if necessary.
        """
        if isinstance(value, str):
            try:
                return InterfaceType(value)
            except ValueError:
                raise ValueError(f"Invalid interface type: {value}")  # noqa: B904, TRY003
        return value


# Specialized protocol subclasses# Specialized protocol subclasses
class TCPproto(Protocol):
    interface_type: InterfaceType|None = InterfaceType.LAN
    family: ProtoFamily|None = ProtoFamily.AF_INET
    type: ProtoType|None = ProtoType.SOCK_STREAM
    protocol: ProtocolEnum|None = ProtocolEnum.TCP


class UDPproto(Protocol):
    interface_type: InterfaceType = InterfaceType.LAN
    family: ProtoFamily = ProtoFamily.AF_INET
    type: ProtoType = ProtoType.SOCK_DGRAM
    protocol: ProtocolEnum = ProtocolEnum.UDP

class SSHproto(Protocol):
    interface_type: InterfaceType|None = InterfaceType.LAN
    family: ProtoFamily|None = ProtoFamily.AF_INET
    type: ProtoType|None = ProtoType.SOCK_STREAM
    protocol: ProtocolEnum|None = ProtocolEnum.SSH
    addr: list[str|int]


class SerialProto(Protocol):
    interface_type: InterfaceType|None = InterfaceType.PHYSICAL
    family: ProtoFamily|None = ProtoFamily.AF_UNIX
    type: ProtoType|None = ProtoType.SOCK_STREAM
    protocol: ProtocolEnum|None = ProtocolEnum.SERIAL
    addr: list[str]
    opts: dict[str, str]|None = None

class Addr(BaseModel):
    IP: str
    Ports: list[int]
    is_reachable: bool | None = None
    is_online: list[bool] | None = []


# Factory class for creating Protocol instances
class ProtocolFactory:
    def __init__(self):
        self.protocols: list[Protocol] = []

    def __call__(self, protos: list[Any]) -> list[Protocol]:
        for proto in protos:
            if isinstance(proto, Protocol):
                self.protocols.append(proto)
            else:
                params = {}
                if isinstance(proto, dict):
                    params = {
                        "interface_type": proto.get("interface_type"),
                        "family": proto.get("family"),
                        "type": proto.get("type"),
                        "protocol": proto.get("protocol"),
                        "addr": proto.get("addr"),
                        "description": proto.get("description"),
                        "name": proto.get("name"),
                        "opts": proto.get("opts"),
                    }
                else:
                    params = {
                        "protocol": proto[0],
                        "addr": proto[1],
                        "opts": proto[2] if len(proto) > 2 else None,
                    }

                # Determine the appropriate protocol class
                protocol_class = {
                    ProtocolEnum.TCP: TCPproto,
                    ProtocolEnum.UDP: UDPproto,
                    ProtocolEnum.SSH: SSHproto,
                    ProtocolEnum.SERIAL: SerialProto,
                }.get(params.get("protocol"), Protocol)
                # Create and validate protocol instance
                self.protocols.append(protocol_class(**{k: v for k, v in params.items() if v is not None}))
        return self.protocols



# class ProtoFamily(str, Enum):
#     families: ClassVar= [AF_INET, AF_UNIX]

#     AF_UNIX = "AF_UNIX"
#     AF_INET = "AF_INET"

# class ProtoType(str, Enum):
#     types: ClassVar = [SOCK_STREAM, SOCK_DGRAM, SOCK_RAW]

#     SOCK_STREAM = "SOCK_STREAM"
#     SOCK_DGRAM = "SOCK_DGRAM"
#     SOCK_RAW = "SOCK_RAW"

# class ProtocolEnum(str, Enum):
#     protocols: ClassVar = ["TCP", "UDP", "SSH","HTTP", "HTTPS", "DATABASE", "RPC", "SERIAL"]
#     TCP = "TCP"
#     UDP = "UDP"
#     SSH = "SSH"
#     HTTP = "HTTP"
#     HTTPS = "HTTPS"
#     DATABASE = "DATABASE"
#     RPC = "RPC"
#     SERIAL = "SERIAL"


# class Protocol(BaseModel):
#     InterfaceType: str
#     Family: ProtoFamily
#     Type: ProtoType
#     Protocol: ProtocolEnum
#     Addr: list[str]
#     Description: str| None = None
#     Name: str| None = None
#     Opts: dict[str, str]|None = None

# def str_to_ip(ips: list[str]) -> list[IPvAnyAddress, int]:
#         Addrs = [[ipaddress.ip_address(val[0]), *val[1:]] for val in ips]
#         return Addrs

# class TCPproto(Protocol):
#     InterfaceType: str|None = InterfaceType("LAN")
#     Family: ProtoFamily|None = ProtoFamily("AF_INET")
#     Type: ProtoType|None = ProtoType.SOCK_STREAM
#     Protocol: str|None = ProtocolEnum.TCP
#     Addr: list[IPvAnyAddress, int] = Field(default_factory=str_to_ip)
#     Description: str|None
#     Name: str|None



# class UDPproto(Protocol):
#     InterfaceType: str|None = InterfaceType.LAN
#     Family: ProtoFamily|None = ProtoFamily.AF_INET
#     Type: ProtoType|None = ProtoType.SOCK_DGRAM
#     Protocol: str|None = ProtocolEnum.UDP
#     Addr: list[IPvAnyAddress, int]
#     Description: str|None
#     Name: str

# class SSHproto(Protocol):
#     InterfaceType: str|None = InterfaceType.LAN
#     Family: ProtoFamily|None = ProtoFamily.AF_INET
#     Type: ProtoType|None = ProtoType.SOCK_STREAM
#     Protocol: str|None = ProtocolEnum.SSH
#     Addr: list[IPvAnyAddress, int]


# class SerialProto(Protocol):
#     InterfaceType: str|None = InterfaceType.Physical
#     Family: ProtoFamily|None = ProtoFamily.AF_UNIX
#     Type: ProtoType|None = ProtoType.SOCK_STREAM
#     Protocol: str|None = ProtocolEnum.SERIAL
#     Addr: list[str]


# class ProtocolFactory:

#     def __init__(self):
#         self.protocols = []


#     def __call__(self, protos: list[Any]) -> list[Protocol]:
#         for proto in protos:
#             if isinstance(proto, Protocol):
#                 self.protocols.append(proto)
#             params = {}
#             if not isinstance(proto, dict):
#                 params["Protocol"] = proto[0]
#                 params["Addr"] = proto[1]
#                 if len(proto) > 2:
#                     params["opts"] = proto[2]
#             else:
#                 params["InterfaceType"] = proto.get("InterfaceType", None)
#                 params["Family"] = proto.get("Family", None)
#                 params["Type"] = proto.get("Type", None)
#                 params["Protocol"] = proto.get("Protocol", None)
#                 params["Addr"] = proto.get("Addr", None)
#                 params["Description"] = proto.get("Description", None)
#                 params["Name"] = proto.get("Name", None)
#                 params["Opts"] = proto.get("Opts", None)
#                 params = {k: v for k, v in params.items() if v is not None}
#                 if len(params.keys())==4:
#                     self.protocols.append(Protocol.model_validate(**params))
#                 else:
#                     print(params)
#                     if params["Protocol"] == ProtocolEnum.SERIAL:
#                         self.protocols.append(SerialProto.model_validate(params))
#                     if params["Protocol"] == ProtocolEnum.SSH:
#                         self.protocols.append(SSHproto.model_validate(params))
#                     if params["Protocol"] == ProtocolEnum.TCP:
#                         self.protocols.append(TCPproto.model_validate(params))
#                     if params["Protocol"] == ProtocolEnum.UDP:
#                         self.protocols.append(UDPproto.model_validate(params))
#         return self.proto
