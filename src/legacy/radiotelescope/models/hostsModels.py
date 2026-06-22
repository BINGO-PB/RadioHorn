#!/usr/bin/env python3
###############################################################################
#
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION:
# LICENSE: MIT
#
###############################################################################
__version__ = "1.0.0"

import json
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from .commModels import Protocol
from .deviceModels import DeviceConf


###############################################################################
#----------------------------- GENERAL-----------------------------------------
class Dict2Class:

    def __init__(self, dic, path=None):
        for key in dic:
            setattr(self, key, dic[key])
        self.path = path

###############################################################################
#----------------------------- LOG---------------------------------------------
class LogHandlers(str, Enum):
    STREAM = "STREAM"
    FILE = "FILE"
    TCP = "TCP"
    DB = "DB"
    ROTATE = "ROTATE"

class LogConfig(BaseModel):
    Enabled: bool = True
    Name: str | None = None
    Level: str = "INFO"
    Handlers: list[LogHandlers]
    Path: str = "/data/logs"
    Host: str | None = None
    Port: int|None = 9020

###############################################################################
#----------------------------- HOST--------------------------------------------
class HostConf(BaseModel):
    Host: str|None = None
    User: str
    Protocols: list[Protocol]|None
    Devices: list[DeviceConf]|None
    DB_credentials: str|None = None
    Sotwares: list[str]|None = None
    is_reachable: bool | None = None
    is_online: list[bool] | None = []

class FileObserver(BaseModel):
    Host: str
    Path: str
    Mask: list[str]

###############################################################################
#---------------------------CONFIG---------------------------------------------
class MainConfig(BaseModel):
    @classmethod
    def from_json(
        cls, json_file: str, runtime_values: dict[str, Any] | None = None
    ) -> "MainConfig":
        with open(json_file) as f:
            json_data = json.load(f)

        # Update json_data with runtime values if provided
        if runtime_values:
            json_data.update(runtime_values)

        return cls(**json_data)

    SSH_key: str = Field(description="SSH Key", default="~/.ssh/id_rsa")
    Logger: LogConfig | None
    Watchers: list[FileObserver]
    DB_credentials: str | None
    ScienceGoals: str | None
    DefaultPaths: dict[str, Any] = {}
    HostsConf: list[HostConf] = []
    Softwares: dict[str, list[str]] = {}

###############################################################################
#---------------------------RUNNERS------------------------------------------
class TasksEnum(str, Enum):
    COROUTINES = "coroutines"
    SUBPROCESS = "subprocess"
    CONCURRENT_THREADS = "concurrent_threads"
    CONCURRENT_PROCESSES = "concurrent_processes"
    DAEMON_PROCESSES = "daemon_processes"
    SSH_PROCESS = "ssh_process"
    CALLABLES = "callables"


class ctxEnum(str, Enum):
    SYSTEM = "system"
    RADIO = "radio"

class Task(BaseModel):
    sched: str|None = None
    delay: int|None = None
    type: TasksEnum|None
    ctx: ctxEnum|None = None
    name: str
    host: HostConf|None
    dependencies: list["Task"] | None = None
    target: HostConf | None = None
    command: str
    args: list[str] | None = None
    kwargs: dict[str, Any] | None = None
    opts: str | None = None
    id: int | None = None
    status: str = "PENDING"

    class Config:
        arbitrary_types_allowed = True
