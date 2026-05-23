###############################################################################
# HDF5Model.py
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION: This module contains the Pydantic models for the HDF5 file structure.
# LICENSE: MIT
###############################################################################

__version__ = "1.0.0"

import json
from typing import Any

from astropy.table import QTable, Table
from numpydantic import NDArray

# Usar Field(default_factory)
from pydantic import BaseModel, computed_field, field_validator


def _validate_table(values: Any):
    if not isinstance(values, Table) or values is None:
        raise ValueError
    return values

class ConfigH5Model(BaseModel):
    filename: str| None = None
    extra: dict[str, Any]| None = None

    @computed_field
    def Attrs(self)->dict[Any, Any]:
        if self.filename:
            with open(self.filename) as f:
                attrs = json.load(f)
        else:
            attrs = {}
        if self.extra is not None:
            for key, value in self.extra.items():
                attrs.update({key:value})
        return attrs

    class Config:
        extra = "allow"

class Attr(BaseModel):
    name: str|None = "observation data"
    type: str|None = "group"
    name: str|None = "H5Astro",
    type: str|None = "group",
    n_beams:  int|None = 2,
    n_bands: int|None = 8,
    n_fft: int|None = 2048,
    prefix: str|None ="../RadioData/data/raw/USRP/",
    compression: str|None ="Bitshuffle",
    cname: str|None ="lz4",
    chunk_Mb: float|None = 200,
    size_Mb : float|None = 1024,
    buffer: int|None = 1000,
    dtype: str|None = "float32",
    timezone: str|None = "America/Recife",
    MPI: bool|None = False,
    comm: str|None ="8",
    sample_rate: float|None = 25,
    sample_rate_effective: float|None = 20,
    freq_min: float|None =0.1,
    freq_max: float|None =1.0

    class Config:
        extra = "allow"
        arbitrary_types_allowed = True


class Config(BaseModel):
    Attrs: Attr

    @computed_field
    def dtype(self)->str:
        if self.Attrs.dtype:
            return self.Attrs.dtype
        return "float64"

    @computed_field
    def shape(self)->tuple[Any]:
        buffer = 1000 if not self.Attrs.buffer else self.Attrs.buffer
        n_dim = self.Attrs.n_dim
        if n_dim == 2:
            n_cols = self.Attrs.n_cols if hasattr(self.Attrs, "n_cols") else self.Attrs.n_fft
            return (1, n_cols)
        return (1,)

    @computed_field
    def maxshape(self)->tuple[int, ...]:
        n_dim = self.Attrs.n_dim
        if n_dim == 2:
            n_cols = self.Attrs.n_cols if hasattr(self.Attrs, "n_cols") else self.Attrs.n_fft
            return (None, n_cols)
        return (None,)



class Dataset(BaseModel):
    Attrs: Attr
    Data: NDArray|None = None

    @computed_field
    def Settings(self)->Config|None:
        return Config(Attrs=self.Attrs)

    class Config:
        extra = "allow"
        arbitrary_types_allowed = True


class Meta(BaseModel):
    Attrs: Attr
    Table: QTable|None = None

    @field_validator("Table")
    def validate_table(cls, values):
        return _validate_table(values)


    class Config:
        extra = "allow"
        arbitrary_types_allowed = True


class Params(BaseModel):
    Attrs: Attr

    @computed_field
    def Timestamp(self)->Dataset:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "Timestamp"
        Attrs.type = "dataset"
        Attrs.n_dim = 1
        return Dataset(Attrs=Attrs)

    @computed_field
    def Frequency(self)->Dataset:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "Frequency"
        Attrs.type = "dataset"
        Attrs.n_dim = 1
        return Dataset(Attrs=Attrs)

    @computed_field
    def Integration(self)->list[Dataset]:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "Integration"
        Attrs.type = "dataset"
        Attrs.n_dim = 2
        Attrs.n_cols = 2
        return Dataset(Attrs=Attrs)


    class Config:
        extra = "allow"
        arbitrary_types_allowed = True


class SKY(BaseModel):
    Attrs: Attr
    Data: NDArray|None = None

    @computed_field
    def Settings(self)->Config|None:
        return Config(Attrs=self.Attrs)

    class Config:
        extra = "allow"
        arbitrary_types_allowed = True


class AstroData(BaseModel):
    Attrs: Attr

    @computed_field
    def SKY(self)->SKY:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "SKY"
        Attrs.type = "dataset"
        Attrs.n_dim = 2
        return SKY(Attrs=Attrs)

    @computed_field
    def Parameters(self)->Params:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "Parameters"
        Attrs.type = "group"
        return Params(Attrs=Attrs)



class Calibration(BaseModel):
    Attrs: Attr|None = None

    @computed_field
    def HOT(self)->SKY:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "HOT"
        Attrs.type = "dataset"
        Attrs.n_dim = 2
        return SKY(Attrs=Attrs)


    @computed_field
    def WARM(self)->SKY:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "WARM"
        Attrs.type = "dataset"
        Attrs.n_dim = 2
        return SKY(Attrs=Attrs)

    @computed_field
    def COLD(self)->SKY:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "COLD"
        Attrs.type = "dataset"
        Attrs.n_dim = 2
        return SKY(Attrs=Attrs)

    @computed_field
    def Parameters(self)->Params:
        Attrs = self.Attrs.model_copy()
        Attrs.name = "Parameters"
        Attrs.type = "group"
        return Params(Attrs=Attrs)


class Astro(BaseModel):
    Attrs: Attr|None = None
    Metadata: Meta|None = None

    @computed_field
    def Data(self)->AstroData:
        name = "Data"
        Attrs = self.Attrs
        Attrs.name = name
        return AstroData(Attrs=Attrs)

    @computed_field
    def Calibration(self)->AstroData:
        name = "Calibration"
        Attrs = self.Attrs
        Attrs.name = name
        return Calibration(Attrs=Attrs)


class Band(BaseModel):
    Attrs: Attr

    @computed_field
    def Astronomy(self)->Astro:
        name = "Astronomy"
        Attrs = self.Attrs
        Attrs.name = name
        return Astro(Attrs=Attrs)


class Beam(BaseModel):
    Attrs: Attr

    @computed_field
    def Bands(self)->list[Band]:
        _Bands = []
        for i in range(self.Attrs.n_bands):
            name = f"Band_{i:0d}"
            Attrs = self.Attrs.model_copy()
            Attrs.name = name
            _Bands.append(Band(Attrs=Attrs))
        return _Bands



class HDFStructure(BaseModel):
    Attrs: Attr|None = Attr()
    Config_: list[Meta]|None = None
    Metadata: Meta|None = None

    @computed_field
    def Beams(self)->list[Beam]:
        Beams = []
        for i in range(self.Attrs.n_beams):
            name = f"Beam_{i:0d}"
            Attrs = self.Attrs.model_copy()
            Attrs.name = name
            Beams.append(Beam(Attrs=Attrs))
        return Beams

    class Config:
        extra = "allow"
        arbitrary_types_allowed = True


