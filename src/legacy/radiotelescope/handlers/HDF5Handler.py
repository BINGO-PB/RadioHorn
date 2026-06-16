##!/usr/bin/env python
###############################################################################
# HDF5Handler.py
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION: This module is responsible for handling the creation and
# management of HDF5 files. It uses the h5py library to interact with HDF5
# files and mpi4py for parallel I/O. The module is designed to work with
# a configuration file that specifies the structure of the HDF5 file and
# the parameters for data storage. The module also provides methods for
# writing data to the HDF5 file, including parallel writing using
# ThreadPoolExecutor. The module is designed to be used in conjunction with
# the h5Model module, which provides the data model for the HDF5 file.
# LICENSE: MIT
###############################################################################

__version__ = "1.0.0"

import logging
import os
import re
import time
from concurrent.futures import ALL_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime
from operator import attrgetter
from threading import Lock, RLock, Thread

import h5py
import hdf5plugin
import mpi4py.MPI as MPI
import pytz
from astropy.table import Table, vstack

import _archive._arquive.radiotelescope.models.HDF5Model as models
from _archive._arquive.radiotelescope.handlers.fileHandler import Folder

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

MODES = {"59": "SKY", "1": "COLD", "2": "WARM", "3": "HOT"}
folder = Folder(__name__)


class HDF5Handler:
    def __init__(self, config=None, band=None, extra=None):
        if not config:
            config = str(folder.data.settings / "H5Astro_settings.json")
        self.config = config
        self.extra = extra
        self.params = self.ConfigHandler(config=config, extra=extra)
        self.model = self._make_model()
        self._model_struct = self._get_data_struct()
        self._start = self._get_timestampUTC()
        self.part = 0
        self.file_obj = None
        self.hdf5_file = None
        self.Metadata = None
        self._register = []

        self.dataset_lock = RLock()
        self.dataset_creation_lock = Lock()

    def ConfigHandler(self, config=None, extra=None):
        if self.config:
            config = self.config
        params = models.ConfigH5Model.model_validate(
            {"filename": config, "extra": self.extra}
        ).Attrs
        if not params["buffer"]:
            params["buffer"] = HDF5Handler._set_buffer(params)
        logger.debug("Conf carregada")
        return params

    @staticmethod
    def _set_buffer(params):
        buffer = int(
            params["chunck_Mb"]
            * 1024
            * 1024
            / (2 * params["n_fft"] * params["dtype"].itemsize)
        )
        return buffer

    def _get_timestampUTC(self):
        timezone = pytz.timezone(self.params["timezone"])
        ts = timezone.localize(datetime.now()).astimezone(pytz.utc).replace(tzinfo=None)
        return ts

    def to_UTC(self, timestamp):
        timezone = pytz.timezone(self.params["timezone"])
        timestamp = (
            timezone.localize(timestamp).astimezone(pytz.utc).replace(tzinfo=None)
        )

        return

    def _make_model(self):
        """Create an HDF5 model based on provided configuration."""
        Attrs = models.Attr(**self.params)
        return models.HDFStructure(Attrs=Attrs)

    @staticmethod
    def _get_model_struct(
        model, groups=None, path="", datasets=None, path_ds="", tables=None, path_tb=""
    ):  # noqa: C901
        """Recursively extract the structure of the HDF5 model."""
        # Implementation unchanged
        if tables is None:
            tables = []
        if datasets is None:
            datasets = []
        if groups is None:
            groups = []
        try:
            if hasattr(model, "Attrs") and model.Attrs.type == "group":
                model_name = model.Attrs.name
                path = path + "/" + model_name
                groups.append(path)
            elif hasattr(model, "Attrs") and model.Attrs.type == "dataset":
                path_ds = path + "/" + model.Attrs.name
                datasets.append(path_ds)
        except AttributeError:
            if isinstance(model, Table):
                path_tb = path + "/" + model.meta["name"]
                tables.append(path_tb)
            pass
        try:
            fields = list(model.model_fields.keys()) + list(
                model.model_computed_fields.keys()
            )
            fields = [field for field in fields if field not in ["Attrs", "Config"]]
        except AttributeError:
            fields = []
            pass
        for field in fields:
            _model = getattr(model, field)
            if isinstance(_model, list):
                path_ = path_ds + "/" + field
                path = path + "/" + field
                _models = _model
                for _model in _models:
                    groups, datasets, tables = HDF5Handler._get_model_struct(
                        _model,
                        groups=groups,
                        path=path,
                        datasets=datasets,
                        path_ds=path_,
                        tables=tables,
                        path_tb=path_tb,
                    )
            else:
                groups, datasets, tables = HDF5Handler._get_model_struct(
                    _model,
                    groups=groups,
                    path=path,
                    datasets=datasets,
                    path_ds=path_ds,
                    tables=tables,
                    path_tb=path_tb,
                )
        return groups, datasets, tables

    def _get_data_struct(self):
        """Retrieve the structure of the data model."""
        groups, datasets, tables = HDF5Handler._get_model_struct(self.model)
        model_struct = {"groups": groups, "datasets": datasets, "tables": tables}

        return model_struct

    def add_band(self, band):
        """Add a new band to the HDF5 model."""
        self.params["n_bands"] += 1
        self.model.Attrs.n_bands = self.params["n_bands"]
        self.model = self._make_model()
        self._model_struct = self._get_data_struct()

    def _set_filename(self, part=True):
        if part:
            self.part += 1
        else:
            self._start = self._get_timestampUTC()
            self.part = 0

        prefix = str(folder.repo_path / self.params["prefix"])
        self.hdf5_file = f"{prefix}_{self._start.strftime('%Y_%m_%d_%H_%M_%S')}_part{self.part:03d}.h5"
        return self.hdf5_file

    def create_file(self, attrs=False, filename=None):
        """Create a new HDF5 file with the appropriate structure."""
        if not filename:
            filename = self._set_filename()
        logger.debug(f"Creating file: {filename}")
        if self.params["MPI"]:
            self.file_obj = h5py.File(filename, "w", driver="mpio", comm=MPI.COMM_WORLD)
            MPI.COMM_WORLD.Barrier()
        else:
            self.file_obj = h5py.File(filename, "w")

        # Create groups and set attributes dynamically
        for group_path in self._model_struct["groups"]:
            if group_path not in self.file_obj:
                group = self.file_obj.create_group(group_path)
                if attrs:
                    self._set_group_attrs(group, group_path)
            else:
                group = self.file_obj[
                    group_path
                ]  # Open existing group for setting attributes
                if attrs:
                    self._set_group_attrs(group, group_path)

    def _create_ds(self, dataset_path):
        """Create a dataset in the current HDF5 file."""
        n_beam = int(re.search(r"(\/Beam_)([0-9])\/", dataset_path).group(2))
        n_band = int(re.search(r"(\/Band_)([0-9])\/", dataset_path).group(2))
        obj = self.model.Beams[n_beam].Bands[n_band]
        path = ".".join(dataset_path.split("/")[6:])
        settings = attrgetter(path)(obj).Settings
        shape = settings.shape
        maxshape = settings.maxshape
        compression = self.params["compression"]
        cname = self.params["cname"]
        compressor = getattr(hdf5plugin, compression)(cname=cname)

        if not self.file_obj:
            self.create_file()

        self.file_obj.create_dataset(
            dataset_path,
            shape=shape,
            maxshape=maxshape,
            compression=compressor,
        )
        if self.params["MPI"]:
            MPI.COMM_WORLD.Barrier()

    def _resize_ds(self, dataset_path, data, offset):
        dataset = self.file_obj[dataset_path]
        new_size = offset + data.shape[0]
        if new_size > dataset.shape[0]:
            dataset.resize((new_size, *dataset.shape[1:]))
            assert dataset.shape[0] == offset + data.shape[0], (
                "Dataset was not resized correctly"
            )  # noqa: S101
        return dataset  # No reassignment needed in _write_ds

    def _write_ds(self, dataset_path, data):
        """Write dataset data to the corresponding HDF5 dataset, creating it if necessary."""
        retry = 0
        data = data.T
        while retry < 3:
            with self.dataset_lock:
                _start = time.perf_counter()
                if dataset_path not in self.file_obj:
                    with self.dataset_creation_lock:
                        if dataset_path not in self.file_obj:
                            logger.debug(f"Creating dataset: {dataset_path}")
                            self._create_ds(dataset_path)
                            # Ensure file_obj is updated before continuing
                            self.file_obj.flush()
                            time.sleep(0.1)
                try:
                    offset = self.file_obj[dataset_path].shape[0]
                    dataset = self._resize_ds(dataset_path, data, offset)
                    dataset[offset:] = data[:]
                    break  # Exit retry loop on success
                except KeyError:
                    retry += 1
                    time.sleep(0.1)
                except Exception as e:
                    logger.exception(f"Failed to write to dataset {dataset_path}")
                    raise RuntimeError from e
        _elapsed = time.perf_counter() - _start
        self._register.append(
            {
                "Timestamp": self._get_timestampUTC().strftime("%Y-%m-%d %H:%M:%s"),
                "Dataset": dataset_path,
                "Time": _elapsed,
                "Size": data.nbytes,
                "Band": dataset_path.split("/")[4],
                "sample_rate": self.params["sample_rate"],
            }
        )

    def write_ds(self, paths, data):
        """
        Parallel write using ThreadPoolExecutor.
        Each dataset path corresponds to a chunk of data.
        """
        if not self.file_obj:
            self.create_file()

        with ThreadPoolExecutor() as executor:
            futures = []
            for path, array in zip(paths, data, strict=False):
                futures.append(executor.submit(self._write_ds, path, array))
            # Wait for all tasks to complete
            _, _ = wait(futures, return_when=ALL_COMPLETED)
        if self.params["MPI"]:
            MPI.COMM_WORLD.Barrier()

    def record_Metadata(self, rows=None):
        self._model_struct["tables"] = ["/H5Astro/Metadata"]
        if not rows:
            rows = self._register
        if len(rows) != 0:
            if not self.Metadata:
                self.Metadata = Table(rows=rows)
            else:
                _Meta = Table(rows=rows)
                self.Metadata = vstack([self.Metadata, _Meta])

    def _write_table(self, table_path="/H5Astro/Metadata"):
        """Thread to handle saving tables."""
        self.record_Metadata()
        table_path = self._model_struct["tables"][0]
        self.Metadata.write(self.file_obj, path=table_path, append=True, overwrite=True)
        self._register = []
        logger.debug("Table saved")

    def write_table(self):
        table_thread = Thread(target=self._write_table)
        with self.dataset_lock:
            table_thread.start()
        table_thread.join()
        self.file_obj.flush()

    def save_frequencies(self, source):
        root = f"{self.model.Attrs.name}/Beams"
        beam = source[0]
        band = source[1]
        mode = source[2]
        if MODES[str(mode)] == "SKY":
            path = f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Data/Parameters/Frequency"
        else:
            path = f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Calibration/Parameters/Frequency"
        self.write_ds([path], [source[3]])

    def register_sources(self, sources=None):
        _sources = []
        paths = []
        root = f"{self.model.Attrs.name}/Beams"
        for source in sources:
            beam = source[0]
            band = source[1]
            mode = source[2]
            if MODES[str(mode)] == "SKY":
                paths.append(
                    f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Data/{MODES[str(mode)]}"
                )
                _sources.append(source[3])
                paths.append(
                    f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Data/Parameters/Timestamp"
                )
                _sources.append(source[4])
                paths.append(
                    f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Data/Parameters/Integration"
                )
                _sources.append(source[5])
                # paths.append(f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Data/Parameters/Frequency")
                # _sources.append(source[6])
            else:
                paths.append(
                    f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Calibration/{MODES[str(mode)]}"
                )
                _sources.append(source[3])
                paths.append(
                    f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Calibration/Parameters/Timestamp"
                )
                _sources.append(source[4])
                paths.append(
                    f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Calibration/Parameters/Integration"
                )
                _sources.append(source[5])
                # paths.append(f"/{root}/Beam_{beam}/Bands/Band_{band}/Astronomy/Calibration/Parameters/Frequency")
                # sources.append(source[6])

        self.sources = [paths, _sources]

    @staticmethod
    def _get_sources_size(sources):
        size = 0
        for source in sources:
            size += source.nbytes
        return size

    def dump(self):
        """Dump datasets and tables, checking file size."""
        if self.file_obj:
            self.file_obj.flush()

        paths = self.sources[0]
        sources = self.sources[1]
        self.write_ds(paths, sources)
        logger.debug("Data dumped.")
        # Log dataset and table information
        datasets_size = HDF5Handler._get_sources_size(self.sources[1]) / (
            1024**2
        )  # Size in MB
        data_store_size = sum(self.file_obj[ds].nbytes for ds in self.sources[0]) / (
            1024**2
        )  # Size in MB
        file_size = os.path.getsize(self.hdf5_file) / (1024**2)  # Size in MB
        log_dict = {
            "SAVED TO DISK": {
                "datasets": list(self.sources[0]),
                "size_MEM": f"{datasets_size:.2f} Mb",
                "size_DISK": f"{data_store_size:.2f} Mb",
                "File": self.file_obj.filename,
                "File Size": f"{file_size:.2f} Mb",
            }
        }
        logger.debug(f"{log_dict}")

        # Check file size limit
        if file_size > self.params["size_Mb"]:
            logger.debug("File size exceeded limit. Creating new file.")
            self.file_obj.close()
            self.create_file()  # Create a new file

        self.write_table()

    def close(self):
        """Close the current HDF5 file."""
        if self.file_obj:
            # self.write_table()
            self.file_obj.flush()
            self.file_obj.close()
            logger.debug("File closed.")
