#!/usr/bin/env python
###############################################################################
# grHandler.py
# AUTHOR: LUCIANO BAROSI
# LAST MODIFIED: 20.11.2024
# DESCRIPTION: Handler for gnuradio flows
# LICENSE: MIT
###############################################################################

__version__ = "1.0.0"

import functools
import logging
import multiprocessing
import time
from pathlib import Path

logger = logging.getLogger(__name__)


def lock(flow=None):
    """
    Decorator to lock the flow during configuration changes.
    """

    def decorator_lock(func):
        @functools.wraps(func)
        def wrapper_lock(*args, **kwargs):
            logger.debug("Locking flow for reconfiguration.")
            flow.lock()  # Lock the flow
            try:
                func(*args, **kwargs)  # Perform the reconfiguration
            finally:
                flow.unlock()  # Always unlock the flow
                flow.wait()  # Wait for the flow to stabilize
                logger.debug("Flow unlocked after reconfiguration.")

        return wrapper_lock

    return decorator_lock


class GRRunner:
    def __init__(self, filename, flow=None):
        """
        Initialize the GNU Radio Handler.
        """
        self.filename = filename
        self.flow = flow  # Assume flow is passed as an object
        self.process = None
        self.parent_conn, self.child_conn = multiprocessing.Pipe()
        self.params = {}

    @lock(flow=None)  # Decorate with lock
    def reconfigure(self, flow=None, config=None):
        """
        Apply new configurations to the flow.
        """
        logger.debug(f"Applying new configuration: {config}")
        for param, value in config.items():
            setter = getattr(flow, f"set_{param}", None)
            if callable(setter):
                setter(value)
                logger.info(f"Set {param} to {value}.")
            else:
                logger.warning(f"Setter for {param} not found.")

    def start(self):
        """
        Start the flow graph in a separate process.
        """
        if self.process and self.process.is_alive():
            logger.warning("Process is already running.")
            return

        def _flow_worker(conn, flow):
            logger.info("Flow worker started.")
            running = True
            while running:
                if conn.poll():
                    command, payload = conn.recv()
                    if command == "SET_PARAMS":
                        logger.info(f"Updating parameters: {payload}")
                        self.reconfigure(flow=flow, config=payload)
                    elif command == "STOP":
                        logger.info("Stopping flow worker.")
                        running = False
                time.sleep(1)

            conn.close()
            logger.info("Flow worker stopped.")

        self.process = multiprocessing.Process(
            target=_flow_worker, args=(self.child_conn, self.flow)
        )
        self.process.start()
        logger.info(f"Flow process started. PID: {self.process.pid}")

    def stop(self):
        """
        Stop the flow graph process.
        """
        if self.process and self.process.is_alive():
            self.parent_conn.send(("STOP", None))
            self.process.join()
            logger.info("Flow process stopped.")


import datetime
import hashlib
import importlib
import inspect
import shutil
import sys
import tempfile
from logging import getLogger

import _archive._arquive.radiotelescope.utils.utils as utils
from _archive._arquive.radiotelescope.database.engine import Database
from _archive._arquive.radiotelescope.handlers.fileHandler import Folder
from _archive._arquive.radiotelescope.models import Flow

logger = getLogger(__name__)


class grHandler:
    def __init__(
        self,
        filename,
        path=None,
        register_path=None,
        env=None,
        suffix="Registered",
        db="localhost",
    ):
        folders = Folder()
        if path is None:
            self.path = folders.data.gnuflows / "flows/"
        if register_path is None:
            self.register_path = folders.data.gnuflows / "registered_flows"
        if env is None:
            self.env = folders.repo_path / ".env"
        else:
            self.env = env
        self.filename = Path(filename).resolve()  # nome do arquivo a verificar
        self.suffix = suffix  # sufixo para o arquivo de registro
        self.code = self._load()
        self._tmpdir = self.create_tmp_folder()  # diretório temporário para manipulação
        self._tmpfile = None  # arquivo temporário para manipulação
        self._imports = []  # imports do arquivo
        self._main_class = None  # classe principal do arquivo
        self.registered_name = None
        self.db = db
        self._ID = None
        self.Module = None
        self.Flow = None

    def _load(self, temp=False):
        """
        Load the contents of the file specified by `self.filename`.

        Returns:
            str: The contents of the file.

        Raises:
            FileNotFoundError: If the file specified by `self.filename` does not exist.
        """
        filename = self._tmpfile if temp else self.filename
        try:
            with open(filename, encoding="utf-8") as file:
                code = file.read()
                return code
        except FileNotFoundError:
            logger.exception(f"Could not locate {filename}.")
            sys.exit(1)

    def create_tmp_folder(self):
        """
        Creates a temporary folder and changes the current working directory to the newly created folder.

        Returns:
            tempdir (TemporaryDirectory): The temporary directory object.
        """
        tempdir = tempfile.TemporaryDirectory()
        return tempdir

    def _create_tmp(self, content=None):
        """
        Creates a temporary file and writes the given content to it.

        Args:
            content (str): The content to be written to the temporary file. If not provided, the `code` attribute of the object will be used.

        Returns:
            None
        """

        if not content:
            content = self.code
        if self._tmpfile is None:
            with tempfile.NamedTemporaryFile(
                suffix=".py", mode="w", delete=False
            ) as tmp:
                tmp.write(content)
                self._tmpfile = Path(tmp.name)
        else:
            with open(self._tmpfile, "w") as tmp:
                tmp.write(content)
        self._lint()

    def _import(self):
        """
        Imports a module from a temporary file.

        Returns:
            module: The imported module.

        Raises:
            ImportError: If the module cannot be imported.
        """
        # Já testamos se o arquivo é válido fazendo o import
        # if not hasattr(self, "flow") or self.module_name is None:
        try:
            spec = importlib.util.spec_from_file_location(
                self._tmpfile.stem, self._tmpfile
            )
            _module = importlib.util.module_from_spec(spec)
            sys.modules[self._tmpfile.stem] = _module
            spec.loader.exec_module(_module)
            self.Flow = importlib.import_module(_module.__name__)
            self.Module = self.Flow
            self.module_name = _module.__name__
        except ImportError:
            logger.exception(f"Could not import {self._tmpfile}.")
            self.status = "failed_"
            sys.exit(1)

    def _lint(self, verbose=False):
        """
        Lints the file using ruff to remove unnecessary imports,
        ensure formatting, and remove unused variables.

        Returns:
            tuple: A tuple containing the stdout and stderr outputs of the linting process.
        """
        # command = f"ruff --fix {self._tmpfile}"
        # process = subprocess.Popen_(
        #     shlex.split(command),
        #     stdout=subprocess.PIPE,
        #     stderr=subprocess.PIPE,
        # )
        # stdout, stderr = process.communicate()

        # stdout = stdout.decode("utf-8")
        # stderr = stderr.decode("utf-8")
        # precisa recarregar o arquivo porque o linter pode ter alterado o código.
        self._code = self._load(temp=True)
        self._import()
        # if verbose:
        #     return stdout, stderr

    def get_class(self):
        """
        Retrieves the main class from the flow module.

        Returns:
            str: The name of the main class.

        """
        classes = inspect.getmembers(self.Flow, inspect.isclass)
        main_class = next(
            val[0] for val in classes if val[1].__module__ == self._tmpfile.stem
        )
        self.main_class = main_class

    def get_imports(self):
        _imports = inspect.getmembers(self.Flow, inspect.ismodule)
        imports = [val[1].__name__ for val in _imports]
        self.imports = imports

    def init(self):
        self._create_tmp()
        self.get_class()

        return self

    def flush_gr(self):
        """
        Flushes the GNU Radio module and related resources.

        This method removes the flow graph, unloads the GNU Radio module,
        and clears the module name.

        """
        del self.Module
        sys.modules.pop("gnuradio")
        sys.modules.pop(self.tmpfile.stem)
        self.module_name = None

    def generate_filename(self, version=0):
        timestamp = datetime.datetime.now().strftime("%Y_%m_%d")
        num = 1
        filename = f"{self.main_class}_{self.suffix}_{timestamp}_v{num}.py"
        register_path = Path(self.register_path) / "flows"
        if (register_path / filename).exists():
            while (register_path / filename).exists():
                num += 1
                filename = (
                    f"{self.main_class}_{self.suffix}_{timestamp}_v{num + version}.py"
                )
        return timestamp, filename  # criar função para padronizar nome de arquivo

    def calculate_checksum(self):
        return hashlib.md5(self._code.encode()).hexdigest()  # noqa: S324

    def ensure_register_folders(self):
        if not self.register_path.exists():
            self.register_path.mkdir(parents=True, exist_ok=True)

    def move_file(self, source: Path, destination: Path):
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))

    def GNUflowFactory(self, register=True):
        # Ensure required folders exist
        self.ensure_register_folders()

        # Generate filename and prepare file paths
        timestamp, filename = self.generate_filename()
        folder = self.register_path / "registered_flows"
        full_path = folder / filename

        self.registered_name = full_path

        # Calculate checksum
        checksum = self.calculate_checksum()
        DB = Database(model=Flow, db=self.db, env=str(self.env)).create_engine()
        # Check for duplicates
        versions = DB.is_duplicate(model=Flow, filename=filename, checksum=checksum)
        if versions:
            filename = next(record.filename for record in versions)
            logger.info(
                f"Flow {filename} already registered. Using registered version insted {filename}"
            )
            self.registered_name = folder / filename

            return None

        # Define Flow parameters
        params = {
            "code": self._code,
            "name": self.main_class,
            "register_path": str(self.register_path),
            "filename": filename,
            "creation_date": datetime.now(),
            "checksum": checksum,
        }
        flow = Flow(**params)

        # Save the file and move to the final folder
        with open(full_path, "w") as f:
            f.write(self._code)
        print(f"File saved to {full_path}")

        # Register in the database
        if register:
            registered_flow = DB.register_flow(record=flow)
            print(f"Flow registered with ID: {registered_flow.id}")
            return registered_flow

        return flow

    def get_flow(self):
        try:
            self.Flow = getattr(self.Module, self.main_class)
        except AttributeError:
            logger.exception(f"Could not locate {self.main_class}.")
            sys.exit(1)
        else:
            return self

    def lock(flow=None):
        def decorator_lock(func):
            @functools.wraps(func)
            def wrapper_lock(**kwargs):
                logger.debug("Reconfiguring flow.")
                logger.debug(f"{utils.get_params(**kwargs)}")
                flow.lock()
                func(flow=flow, **kwargs)
                time.sleep(30)
                flow.unlock()
                flow.wait()
                return

            return wrapper_lock

        return decorator_lock

    def register(self, msg=None):
        def decorator_register(func):
            @functools.wraps(func)
            def wrapper_register(*args, **kwargs):
                func(*args, **kwargs)
                logger.debug(
                    "msg | Function Call: {func.__name__}, Arguments: {args}, {kwargs}"
                )
                return func(*args, **kwargs)

            return wrapper_register

        return decorator_register

    @lock
    def reconfigure(self, flow=None, config=None):
        # Aplicar novas configurações
        for param, value in config.items():
            setter = getattr(self.flow, f"set_{param}", None)
            if callable(setter):
                setter(value)
            else:
                logger.warning(f"Setter for {param} not found.")

    def lock(flow=None):
        def decorator_lock(func):
            @functools.wraps(func)
            def wrapper_lock(**kwargs):
                logger.debug("Reconfiguring flow.")
                logger.debug(f"{utils.get_params(**kwargs)}")
                flow.lock()
                func(flow=flow, **kwargs)
                time.sleep(30)
                flow.unlock()
                flow.wait()
                return

            return wrapper_lock

        return decorator_lock
