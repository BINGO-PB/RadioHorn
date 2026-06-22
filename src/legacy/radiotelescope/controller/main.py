import logging

from _archive._arquive.radiotelescope.controller.hosts import HostEngine
from _archive._arquive.radiotelescope.controller.logger import Logger
from _archive._arquive.radiotelescope.controller.runners import Runner
from _archive._arquive.radiotelescope.database.engine import Database
from _archive._arquive.radiotelescope.devices.device import DeviceFactory  # , Devices
from _archive._arquive.radiotelescope.handlers.fileHandler import Folder
from _archive._arquive.radiotelescope.models import (
    FileObserver,
    HostConf,
    HostInfo,
    MainConfig,
    Task,
    TasksEnum,
)
from _archive._arquive.radiotelescope.utils.utils import (
    _get_libraries_versions,
    _is_local_machine,
    _online_hosts,
    _reachable_hosts,
)

folder = Folder(__name__)


class Worker:
    def __init__(self, config_file=None):
        config_file = folder.find_file(config_file)
        self.config = MainConfig.from_json(config_file)
        self.localhost: HostInfo = None
        self.remotes: list[HostConf] = []
        self.usrps = []
        self.callisto = None
        self.CalibrationUnit = None
        self.Devices = None
        self.engine = None
        self.watchers_conf = [
            FileObserver.model_validate(param) for param in self.config.Watchers
        ]
        self.libraries = self.config.Softwares
        self.Tasks = []
        self.logger = self._start_local_logger()
        self.Database = None
        self.runner = None

        # Verifica se o host do logger é local
        if self.config.Logger.Host == "localhost":
            log_config = self.config.Logger
            self.logger = Logger(log_config)
            self.logger.start()

        # Obtém o logger configurado
        self.logger = logging.getLogger(__name__)
        self.logger.info("Main Worker started. Hold on for initialization...")

    def _start_local_logger(self):
        """
        Inicializa o logger localmente.
        """
        logger = logging.getLogger(__name__)
        logger.setLevel(logging.DEBUG)

        # Configuração simples de handler para console
        handler = logging.StreamHandler()
        handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.info("Logger inicializado.")
        return logger

    def initialize_hosts(self):
        hostsconfs = self.config.HostsConf
        localhostConf = next(
            host
            for host in hostsconfs
            if _is_local_machine([ip.addr[0] for ip in host.Protocols])
        )
        self.remotes = [remote for remote in hostsconfs if remote != localhostConf]

        self.localhost = HostEngine(HostConf=localhostConf)
        self.logger.info(f"Localhost {self.localhost.HostInfo.OS['Node']} initialized.")
        return self

    def check_remotes(self):
        local_ips = [
            net["address"]
            for iface in self.localhost.HostInfo.NET
            for _, net in iface.items()
        ]
        networks = [
            [net["address"], net["netmask"]]
            for iface in self.localhost.HostInfo.NET
            for _, net in iface.items()
            if net["Local"] is True
        ]

        is_reachable = _reachable_hosts(self.remotes, networks)

        self.remotes = _online_hosts(is_reachable)
        if not self.remotes:
            self.logger.error("No remote hosts found.")
        else:
            remote_msg = "/n".join(
                [
                    f"{remote.Host}//{protocol.addr[0]}:{protocol.addr[1]}"
                    for remote in self.remotes
                    for protocol in remote.Protocols
                    if protocol.protocol == "SSH"
                ]
            )
            self.logger.info(f"Remote hosts checked: {remote_msg}")

    def find_devices(self):
        devices = {}
        _props = []
        self.DevHandlers = []
        for host in [*self.remotes, self.localhost.HostConf]:
            for dev in host.Devices:
                _props.append(
                    {"type": dev.Type, "Name": dev.Name, "Protocol": dev.Protocols}
                )
                devices[host.Host] = _props
                self.DevHandlers.append(
                    DeviceFactory.create_device(device=dev, host=host)
                )
        return self

    def _start_database(self):
        """
        Verifica e inicia o banco de dados.
        """
        self.logger.info("Verificando o estado do banco de dados...")
        try:
            # Testa conexão com o banco
            engine = Database.create_engine()
            with engine.connect() as conn:
                conn.execute("SELECT 1")
                self.logger.info("Banco de dados disponível.")
            self.Database = Database
        except Exception:
            # Se falhar, inicia o banco via docker-compose
            self.logger.warning("Banco de dados não disponível. Iniciando...")
            command = str(folder.repo_path / "docker/postgresql/docker-compose.yaml")
            task = Task(
                name="Start Database",
                type=TasksEnum.DATABASE,
                command=command,
                args=["up", "-d"],
            )
            self.runner.submit_task(task)

    def _customize_logger(self, run_id):
        """
        Reconfigura o logger para usar o ID do RUN no nome do arquivo.
        """
        log_file = f"run_{run_id}.log"
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            handlers=[logging.FileHandler(log_file), logging.StreamHandler()],
        )
        self.logger.info(f"Logger reconfigurado para o RUN ID: {run_id}")

    def _initialize_runner(self):
        """
        Inicializa o Runner para gerenciar tasks.
        """
        self.runner = Runner(self.config)
        self.logger.info("Runner inicializado.")

    def get_libraries_versions(self):
        software_list = self.config.Softwares["Names"]
        self.libraries = _get_libraries_versions(software_list)
        return self

    def set_watchers(self):
        pass

    def start_services(self):
        # local TCP

        # Remote Serial Bridge

        # Remote Serial
        task = Task(
            type=TasksEnum.SSH_PROCESS,
            name="Remote Serial Server",
            host=self.localhost.HostConf,
            target=self.remotes[0].Hostconf,
            command="python3 aSerialServer.py",
            opts="daemon",
        )
        pass

    def start(self):
        """
        Inicia todos os componentes do sistema.
        """
        self.logger.info("Iniciando o sistema...")
        self._initialize_runner()
        self._start_database()
        self._initialize_tables()
        self._initialize_hosts()

        # Simula o início de uma RUN
        # run_id = self.observation_runner.start_run()
        # if run_id:
        #     self._customize_logger(run_id)
        #     self.logger.info(f"RUN ID {run_id} inicializado.")

    def run(self):
        self.initialize_hosts()
        self.find_devices()
        self.get_libraries_versions()
        self.set_watchers()
        self.update_db()
        self.run_queue()


# Workers_Hosts =
# {
#     "localhost":
#         {
#             "Public":
#                 {"IP": "150.165.37.247", "Port": 22, "User": "lbarosi"}
#         },
#         {
#             "LAN":
#                 {"IP": "192.168.10.1", "Port": 22   , "User": "lbarosi"}
#         },
#         {
#             "TCP_client": "0.0.0.0", "Port": 12064
#         },
