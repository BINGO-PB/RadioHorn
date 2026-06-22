import logging
import logging.handlers
from datetime import datetime
from pathlib import Path

from pythonjsonlogger import jsonlogger

from _archive._arquive.radiotelescope.handlers.fileHandler import Folder
from _archive._arquive.radiotelescope.models import LogConfig

folder = Folder(__name__)


class Logger:
    """
    A class for logging messages to a file and/or console.

    Attributes:
        filename (str): The name of the log file.
    """

    filename: str = (
        f"radiotelescope_LOG_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )

    def __init__(self, config: LogConfig | None = None, config_file: str | None = None):
        """
        Initializes a Logger instance.

        Args:
            name (str, optional): The name of the logger. Defaults to the module name.
            path (str, optional): The path to the log file directory. Defaults to "../../data/logs".
        """
        if config_file:
            file = folder.data.logs / config_file
            config = LogConfig.from_json(file)
        if config:
            self.config = config
        self.name = config.Name if config.Name is not None else __name__
        self.path = self.config.Path
        self.host = config.Host if config.Host is not None else "localhost"
        self.port = 9020
        self.handlers = config.Handlers
        self.level = logging.DEBUG  # getattr(logging, config.Level.upper())
        self.logger = logging.getLogger(self.name)
        self.logger.setLevel(level=self.level)
        self.NullHandler = logging.NullHandler()
        self.logger.addHandler(self.NullHandler)
        # Configurar o formato do log JSON com a ordenação usual dos campos
        self.jsonFmt = jsonlogger.JsonFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s {'source': %(filename)s %(lineno)s %(funcName)s %(module)s %(relativeCreated)d %(processName)s %(threadName)s %(exc_info)s",
            rename_fields={"levelname": "severity", "asctime": "timestamp"},
        )
        self.streamFmt = logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s {'source': %(filename)s %(lineno)s %(funcName)s %(module)s %(relativeCreated)d %(processName)s %(threadName)s",
        )

    def set_StreamHandler(self):
        streamHandler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(name)s %(asctime)s %(levelname)s %(filename)s %(lineno)s %(process)d %(message)s"
        )
        streamHandler.setFormatter(formatter)
        self.logger.addHandler(streamHandler)

    def set_FileHandler(self):
        filename = folder.settings.config.parent.parent / f"logs/{Logger.filename}"
        fileHandler = logging.FileHandler(filename)
        fileHandler.setFormatter(self.jsonFmt)
        self.logger.addHandler(fileHandler)

    def set_TCPHandler(self, host: str, port: int):
        tcpHandler = logging.handlers.SocketHandler(host, port)
        tcpHandler.setFormatter(self.jsonFmt)
        self.logger.addHandler(tcpHandler)

    def set_RotatingFileHandler(self):
        filename = folder.repo_path / Path(self.path) / "Rodiotelescope.log"
        rotatingFileHandler = logging.handlers.RotatingFileHandler(
            filename, maxBytes=10000, backupCount=5
        )
        rotatingFileHandler.setFormatter(self.jsonFmt)
        self.logger.addHandler(rotatingFileHandler)

    def start(self):
        if self.config.Enabled:
            for handle in self.handlers:
                if handle.value == "STREAM":
                    self.set_StreamHandler()
                elif handle == "TCP":
                    self.set_TCPHandler(self.host, self.port)
                elif handle == "FILE":
                    self.set_FileHandler()
                elif handle == "ROTATE":
                    self.set_RotatingFileHandler()
            msg = "Json Logger started"
            self.logger.info(msg)
