# src/minihorn/monitor.py
"""
Módulo de monitoramento do espectrômetro Minihorn.

Este módulo implementa classes para monitoramento em tempo real
do desempenho do espectrômetro, incluindo taxa de dados, saúde
da queue, e estatísticas de processamento.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""
from typing import Dict, Optional, List, Callable
import logging
import time
import threading
import queue
from collections import deque

log = logging.getLogger("minihorn.monitor")


class SpectrometerMonitor:
    """
    Monitor de performance do espectrômetro em tempo real.
    
    Monitora taxa de aquisição, saúde da queue, e outras métricas
    importantes para garantir operação estável do sistema.
    
    Args:
        data_queue: Queue de dados do espectrômetro
        report_interval: Intervalo entre relatórios em segundos
        history_length: Número de medidas a manter no histórico
    """
    
    def __init__(
        self,
        data_queue: queue.Queue,
        report_interval: float = 10.0,
        history_length: int = 100
    ):
        """Inicializa monitor do espectrômetro."""
        
        self.data_queue = data_queue
        self.report_interval = report_interval
        self.history_length = history_length
        
        # Contadores
        self.spectra_count = 0
        self.dropped_count = 0
        self.total_bytes = 0
        
        # Timestamps
        self.start_time = time.time()
        self.last_report_time = self.start_time
        self.last_spectrum_time = None
        
        # Histórico de performance (usando deque para eficiência)
        self.rate_history = deque(maxlen=history_length)
        self.queue_size_history = deque(maxlen=history_length)
        self.timestamp_history = deque(maxlen=history_length)
        
        # Callbacks opcionais
        self.alert_callbacks: List[Callable] = []
        
        # Configurações de alerta
        self.max_queue_size = 150  # Alerta se queue > 150
        self.min_rate = 0.1        # Alerta se taxa < 0.1 esp/s
        self.max_gap = 30.0        # Alerta se gap > 30s entre espectros
        
        log.info("📊 Monitor do espectrômetro inicializado")
    
    def record_spectrum(self, spectrum_size_bytes: Optional[int] = None) -> None:
        """
        Registra recebimento de um novo espectro.
        
        Args:
            spectrum_size_bytes: Tamanho do espectro em bytes (opcional)
        """
        
        current_time = time.time()
        
        self.spectra_count += 1
        self.last_spectrum_time = current_time
        
        if spectrum_size_bytes:
            self.total_bytes += spectrum_size_bytes
        
        # Verificar se é hora de fazer relatório
        if current_time - self.last_report_time >= self.report_interval:
            self._generate_report()
            self.last_report_time = current_time
    
    def record_dropped_spectrum(self) -> None:
        """Registra um espectro perdido/descartado."""
        self.dropped_count += 1
        log.warning(f"⚠️ Espectro descartado (total: {self.dropped_count})")
    
    def _generate_report(self) -> None:
        """Gera relatório periódico de performance."""
        
        current_time = time.time()
        elapsed_total = current_time - self.start_time
        
        # Calcular taxa média
        if elapsed_total > 0:
            avg_rate = self.spectra_count / elapsed_total
        else:
            avg_rate = 0
        
        # Status da queue
        queue_size = self.data_queue.qsize()
        
        # Armazenar no histórico
        self.rate_history.append(avg_rate)
        self.queue_size_history.append(queue_size)
        self.timestamp_history.append(current_time)
        
        # Gerar relatório
        log.info(
            f"📈 Monitor: {self.spectra_count} espectros "
            f"| Taxa: {avg_rate:.1f} esp/s "
            f"| Queue: {queue_size} "
            f"| Perdidos: {self.dropped_count}"
        )
        
        # Adicionar info de bytes se disponível
        if self.total_bytes > 0:
            data_rate_mbps = (self.total_bytes / elapsed_total) / (1024 * 1024)
            log.info(f"💾 Taxa de dados: {data_rate_mbps:.2f} MB/s")
        
        # Verificar alertas
        self._check_alerts(avg_rate, queue_size, current_time)
    
    def _check_alerts(self, current_rate: float, queue_size: int, current_time: float) -> None:
        """Verifica condições de alerta."""
        
        alerts = []
        
        # Alerta: Taxa muito baixa
        if current_rate < self.min_rate and self.spectra_count > 10:
            alerts.append(f"Taxa baixa: {current_rate:.2f} esp/s")
        
        # Alerta: Queue muito cheia
        if queue_size > self.max_queue_size:
            alerts.append(f"Queue cheia: {queue_size}")
        
        # Processar alertas
        for alert in alerts:
            log.warning(f"🚨 ALERTA: {alert}")
    
    def get_statistics(self) -> Dict:
        """
        Retorna estatísticas detalhadas do monitor.
        
        Returns:
            Dict com todas as métricas coletadas
        """
        
        current_time = time.time()
        elapsed = current_time - self.start_time
        
        stats = {
            "spectra_count": self.spectra_count,
            "dropped_count": self.dropped_count,
            "total_bytes": self.total_bytes,
            "elapsed_time_s": elapsed,
            "average_rate_spectra_per_s": self.spectra_count / elapsed if elapsed > 0 else 0,
            "queue_size": self.data_queue.qsize(),
        }
        
        return stats