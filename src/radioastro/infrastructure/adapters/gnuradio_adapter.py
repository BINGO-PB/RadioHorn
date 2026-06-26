"""
Adapter GNU Radio — porta o GRRunner e grHandler do legado.
Responsabilidade: carregar e executar flow graphs GNU Radio.
Não sabe de hardware específico, não sabe de arquivos HDF5.
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import logging
import sys
import tempfile
import threading
import time
from pathlib import Path
from queue import Empty, Queue

logger = logging.getLogger(__name__)


class GNURadioLoader:
    """
    Carrega um flow graph GNU Radio a partir de um arquivo .py.
    Portado e simplificado do grHandler do legado.
    Responsabilidade: só carregar e importar o flow — sem banco, sem lint.
    """

    def __init__(self, filepath: str | Path):
        self.filepath   = Path(filepath).resolve()
        self._tmpfile   = None
        self._module    = None
        self.Flow       = None
        self.main_class = None

    def _load_code(self) -> str:
        """Lê o arquivo .py do flow graph."""
        try:
            return self.filepath.read_text(encoding="utf-8")
        except FileNotFoundError:
            logger.error(f"Flow graph não encontrado: {self.filepath}")
            raise

    def _criar_tmp(self, code: str) -> Path:
        """Cria arquivo temporário com o código do flow."""
        with tempfile.NamedTemporaryFile(
            suffix=".py", mode="w", delete=False
        ) as tmp:
            tmp.write(code)
            return Path(tmp.name)

    def _importar(self, tmpfile: Path):
        """Importa o módulo do flow graph dinamicamente."""
        spec    = importlib.util.spec_from_file_location(tmpfile.stem, tmpfile)
        module  = importlib.util.module_from_spec(spec)
        sys.modules[tmpfile.stem] = module
        spec.loader.exec_module(module)
        self._module = module

    def _descobrir_classe(self):
        """Descobre a classe principal do flow graph."""
        import inspect
        classes = inspect.getmembers(self._module, inspect.isclass)
        for nome, cls in classes:
            if cls.__module__ == self._tmpfile.stem:
                self.main_class = nome
                self.Flow       = cls
                return
        raise RuntimeError("Nenhuma classe de flow encontrada no arquivo.")

    def carregar(self) -> GNURadioLoader:
        """Carrega o flow graph e retorna self para encadeamento."""
        code           = self._load_code()
        self._tmpfile  = self._criar_tmp(code)
        self._importar(self._tmpfile)
        self._descobrir_classe()
        logger.info(f"Flow graph carregado: {self.main_class} de {self.filepath}")
        return self


class GNURadioRunner:
    """
    Executa flow graphs GNU Radio em thread separada com fila de jobs.
    Portado e simplificado do GRRunner do legado.
    Responsabilidade: só executar flows — sem TCP, sem calibração.
    """

    def __init__(self, Flow):
        self.Flow          = Flow
        self._queue        = Queue()
        self._running      = False
        self._shutdown     = threading.Event()
        self._flow_instance = None
        self._thread       = None

    def _flow_worker(self, config: dict):
        """
        Instancia, executa e para um flow graph.
        Portado de flow_worker() do legado.
        """
        duration = config.pop("duration", 0)
        logger.info(f"Iniciando flow com parâmetros: {config}")

        self._flow_instance = self.Flow(**config)
        self._flow_instance.start()
        time.sleep(duration)
        self._flow_instance.stop()
        self._flow_instance.wait()
        self._flow_instance = None

        logger.info("Flow concluído.")

    def _loop(self):
        """Loop principal que processa jobs da fila."""
        self._running = True
        try:
            while self._running and not self._shutdown.is_set():
                try:
                    config = self._queue.get(timeout=1)
                    self._flow_worker(config)
                except Empty:
                    continue
        except Exception as e:
            logger.error(f"Erro no runner: {e}")
        finally:
            self._parar_flow()

    def iniciar(self):
        """Inicia o runner em thread separada."""
        self._shutdown.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("GNURadioRunner iniciado.")

    def parar(self):
        """Para o runner e o flow em execução com segurança."""
        self._shutdown.set()
        self._running = False
        self._parar_flow()
        if self._thread:
            self._thread.join()
        logger.info("GNURadioRunner parado.")

    def _parar_flow(self):
        """Para o flow em execução se houver um."""
        if self._flow_instance:
            self._flow_instance.stop()
            self._flow_instance.wait()
            self._flow_instance = None

    def submeter(self, config: dict):
        """Submete um job para execução."""
        self._queue.put(config)

    def submeter_lote(self, configs: list[dict]):
        """Submete vários jobs de uma vez."""
        for config in configs:
            self._queue.put(config)

    def esta_rodando(self) -> bool:
        return self._running and not self._shutdown.is_set()