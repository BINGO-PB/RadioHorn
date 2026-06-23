###############################################################################
# HDF5Model.py
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION: This module contains the Pydantic models for the HDF5 file structure.
# LICENSE: MIT
###############################################################################

__version__ = "1.0.0"


from enum import Enum

from pydantic import BaseModel

from .commModels import Protocol


class DeviceEnum(str, Enum):
    RTLSDR = "RTLSDR"
    USRP = "USRP"
    CALLISTO = "CALLISTO"
    CAL_UNIT = "CAL_UNIT"

class DeviceConf(BaseModel):
    Type: DeviceEnum
    Name: str
    Protocols: list[Protocol]|None = []
    Description: str | None = None
    Model: str | None = None
    Status: str | None = None
