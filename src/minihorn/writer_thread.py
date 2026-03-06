# src/minihorn/writer_thread.py
"""
Thread de escrita de dados para o espectrômetro Minihorn.

Este módulo implementa uma thread dedicada para escrita de dados
espectrais em arquivos HDF5, desacoplando a aquisição da gravação
para garantir performance em tempo real.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

import logging
import queue
import threading
import time
from typing import Any, Optional

log = logging.getLogger("minihorn.writer")


class WriterThread(threading.Thread):
    """
    Thread dedicada para escrita de dados espectrais.

    Esta thread lê continuamente dados da queue do espectrômetro
    e os escreve em arquivo HDF5 usando o HDF5Writer, garantindo
    que a aquisição em tempo real não seja bloqueada pela E/O.

    Args:
        data_queue: Queue com dados (timestamp, spectrum) do espectrômetro
        hdf5_writer: Instância do HDF5Writer para gravação
        max_queue_size: Tamanho máximo da queue antes de alertar
    """

    def __init__(
        self,
        data_queue: queue.Queue,
        hdf5_writer: Any,  # HDF5Writer
        max_queue_size: int = 100,
    ) -> None:
        """Inicializa thread de escrita."""

        super().__init__(daemon=True, name="WriterThread")

        self.data_queue = data_queue
        self.hdf5_writer = hdf5_writer
        self.max_queue_size = max_queue_size

        self.running = False
        self._stop_event = threading.Event()

        # Estatísticas
        self.spectra_written = 0
        self.bytes_written = 0
        self.start_time = None
        self.last_write_time = None

        log.info("WriterThread inicializada")

    def run(self) -> None:
        """Loop principal da thread de escrita."""

        log.info("💾 Thread de escrita iniciada")
        self.running = True
        self.start_time = time.time()

        try:
            while self.running and not self._stop_event.is_set():
                try:
                    # Tentar obter dados da queue (timeout 1s)
                    timestamp, spectrum = self.data_queue.get(timeout=1.0)

                    # Escrever dados
                    self._write_spectrum(timestamp, spectrum)

                    # Marcar tarefa como concluída
                    self.data_queue.task_done()

                    # Verificar se queue está muito cheia
                    self._check_queue_health()

                except queue.Empty:
                    # Timeout normal - continuar loop
                    continue

                except Exception as e:
                    log.error(f"❌ Erro na escrita de dados: {e}")
                    # Continuar tentando escrever outros dados
                    continue

        except Exception as e:
            log.error(f"❌ Erro fatal na WriterThread: {e}")

        finally:
            self._cleanup()
            log.info("🏁 Thread de escrita finalizada")

    def _write_spectrum(self, timestamp: float, spectrum) -> None:
        """Escreve um espectro no arquivo HDF5."""

        try:
            # Escrever dados
            self.hdf5_writer.append(timestamp, spectrum)

            # Atualizar estatísticas
            self.spectra_written += 1
            self.bytes_written += spectrum.nbytes
            self.last_write_time = time.time()

            # Log periódico
            if self.spectra_written % 100 == 0:
                elapsed = time.time() - self.start_time
                rate = self.spectra_written / elapsed

                log.info(
                    f"📈 {self.spectra_written} espectros escritos "
                    f"({rate:.1f} esp/s, {self.bytes_written / 1024 / 1024:.1f} MB)"
                )

        except Exception as e:
            log.error(f"❌ Erro ao escrever espectro: {e}")
            raise

    def _check_queue_health(self) -> None:
        """Verifica saúde da queue e alerta se necessário."""

        queue_size = self.data_queue.qsize()

        if queue_size > self.max_queue_size:
            log.warning(
                f"⚠️ Queue muito cheia: {queue_size} items "
                f"(máx recomendado: {self.max_queue_size})"
            )

        # Alerta de queue muito cheia (risco de perda de dados)
        if queue_size > self.max_queue_size * 2:
            log.error(
                f"🚨 ATENÇÃO: Queue crítica ({queue_size} items)! "
                "Risco de perda de dados por overflow."
            )

    def _cleanup(self) -> None:
        """Limpeza final da thread."""

        try:
            # Processar items restantes na queue (com timeout)
            remaining_items = 0
            cleanup_start = time.time()

            while not self.data_queue.empty() and (time.time() - cleanup_start) < 5.0:
                try:
                    timestamp, spectrum = self.data_queue.get_nowait()
                    self._write_spectrum(timestamp, spectrum)
                    self.data_queue.task_done()
                    remaining_items += 1
                except queue.Empty:
                    break
                except Exception as e:
                    log.error(f"Erro durante cleanup: {e}")
                    break

            if remaining_items > 0:
                log.info(
                    f"🧤 {remaining_items} espectros restantes processados durante cleanup"
                )

            # Finalizar arquivo HDF5
            if hasattr(self.hdf5_writer, "close"):
                self.hdf5_writer.close()
                log.info("💾 Arquivo HDF5 fechado com segurança")

        except Exception as e:
            log.error(f"Erro durante cleanup: {e}")

    def stop(self, timeout: Optional[float] = 10.0) -> bool:
        """
        Para a thread de escrita graciosamente.

        Args:
            timeout: Tempo limite para parada em segundos

        Returns:
            True se parou com sucesso, False se teve timeout
        """

        if not self.running:
            return True

        log.info("🛑 Parando thread de escrita...")

        # Sinalizar parada
        self.running = False
        self._stop_event.set()

        # Aguardar finalização
        self.join(timeout)

        success = not self.is_alive()

        if success:
            log.info("✅ Thread de escrita parada com sucesso")
        else:
            log.warning("⚠️ Timeout na parada da thread de escrita")

        return success

    def get_statistics(self) -> dict:
        """
        Retorna estatísticas da thread de escrita.

        Returns:
            Dict com estatísticas de performance
        """

        stats = {
            "spectra_written": self.spectra_written,
            "bytes_written": self.bytes_written,
            "is_running": self.running,
            "queue_size": self.data_queue.qsize(),
        }

        if self.start_time:
            elapsed = time.time() - self.start_time
            stats["elapsed_time_s"] = elapsed

            if elapsed > 0:
                stats["average_rate_spectra_per_s"] = self.spectra_written / elapsed
                stats["average_rate_mb_per_s"] = (
                    self.bytes_written / 1024 / 1024
                ) / elapsed

        if self.last_write_time:
            stats["last_write_time"] = self.last_write_time
            stats["time_since_last_write_s"] = time.time() - self.last_write_time

        return stats
