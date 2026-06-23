###############################################################################
# HDF5Model.py
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION: This module contains the Pydantic models for the HDF5 file structure.
# LICENSE: MIT
###############################################################################

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from sqlalchemy import JSON, Column
from sqlalchemy import Enum as SQLAlchemyEnum
from sqlmodel import Field, Relationship, SQLModel


# Enums for pipeline types and modes
class PipelineType(str, Enum):
    GNURADIO = "GNURADIO"
    COMMAND = "SPECTRUM"

class Mode(str, Enum):
    SKY = "SKY"
    COLD = "COLD"
    WARM = "WARM"
    HOT = "HOT"

# Pipeline model
class Pipeline(SQLModel, table=True):
    """
    Represents a pipeline with various configurations and associated objects.
    """
    __tablename__ = "pipelines"

    id: int | None = Field(default=None, primary_key=True)
    type: PipelineType = Field(sa_column=Column(SQLAlchemyEnum(PipelineType)))
    mode: Mode = Field(sa_column=Column(SQLAlchemyEnum(Mode)))
    name: str
    description: str
    version: str
    creation_date: datetime
    checksum: str
    flows: list["Flow"] = Relationship(back_populates="pipeline")
    observations: list["Observation"] = Relationship(back_populates="pipeline")
    devices: list["Device"] = Relationship(back_populates="pipeline")

class DataProduct(SQLModel, table=True):
    """
    Represents a data product generated from observations.
    """
    __tablename__ = "data_products"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    description: str
    format: str
    location: str
    size: float
    backup: list[str] = Field(sa_column=Column(JSON))
    version: str
    creation_date: datetime
    checksum: str
    observation_id: int = Field(foreign_key="observations.id")
    observation: Optional["Observation"] = Relationship(back_populates="data_products")


class Device(SQLModel, table=True):
    """
    Represents a hardware device used in observations.
    """
    __tablename__ = "devices"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    acquisition_modes: list[str] = Field(sa_column=Column(JSON))
    pipeline_types: list[str] = Field(sa_column=Column(JSON))
    model: str
    serial: str
    firmware: str
    software: str
    host: str
    observations: list["Observation"] = Relationship(back_populates="device")
    pipeline_id: int | None = Field(default=None, foreign_key="pipelines.id")
    pipeline: Optional["Pipeline"] = Relationship(back_populates="devices")

class Observation(SQLModel, table=True):
    """
    Represents an observation associated with a pipeline and other metadata.
    """
    __tablename__ = "observations"

    id: int | None = Field(default=None, primary_key=True)
    host: str
    pipeline_id: int | None = Field(default=None, foreign_key="pipelines.id")
    pipeline: Optional["Pipeline"] = Relationship(back_populates="observations")
    mode: Mode = Field(sa_column=Column(SQLAlchemyEnum(Mode)))
    freq_band: list[float] = Field(sa_column=Column(JSON))
    sample_rate: float | None = None
    n_integrations: int | None = None
    name: str
    run_id: int | None = Field(default=None, foreign_key="runs.id")
    run: Optional["Run"] = Relationship(back_populates="observations")
    receiver: str
    comments: str
    data_products: list[DataProduct] = Relationship(back_populates="observation")
    #group_id: int | None = Field(default=None, foreign_key="groups.id")
    device_id: int | None = Field(default=None, foreign_key="devices.id")  # Add foreign key
    device: Optional["Device"] = Relationship(back_populates="observations")  # Define relationship

class HostInfo(SQLModel, table=True):
    """
    Represents system information for a host.
    """
    __tablename__ = "hosts"

    id: int | None = Field(default=None, primary_key=True)
    OS: dict[str, Any] = Field(sa_column=Column(JSON))
    CPU: dict[str, Any] = Field(sa_column=Column(JSON))
    MEM: dict[str, Any] = Field(sa_column=Column(JSON))
    DISK: dict[str, Any] = Field(sa_column=Column(JSON))
    NET: list[dict[str, Any]] = Field(sa_column=Column(JSON))
    USER: dict[str, Any] = Field(sa_column=Column(JSON))
    #software: dict[str, Any] = Field(sa_column=Column(JSON))

class Run(SQLModel, table=True):
    """
    Represents an execution of a pipeline or task.
    """
    __tablename__ = "runs"

    id: int | None = Field(default=None, primary_key=True)
    user: str
    run_date: datetime
    observations: list["Observation"] = Relationship(back_populates="run")

class Flow(SQLModel, table=True):
    """
    Represents a GNU Radio flow graph.
    """
    __tablename__ = "gnuradio_flows"

    id: int | None = Field(default=None, primary_key=True)
    code: str
    name: str
    register_path: str
    filename: str
    checksum: str
    creation_date: datetime
    diagram: str | None = None
    benchmark: dict[str, Any] | None = Field(default_factory=dict, sa_column=Column(JSON))
    pipeline_id: int | None = Field(default=None, foreign_key="pipelines.id")
    pipeline: Optional["Pipeline"] = Relationship(back_populates="flows")

class Software(SQLModel, table=True):
    """
    Represents a software library.
    """
    __tablename__ = "libraries"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    version: str
