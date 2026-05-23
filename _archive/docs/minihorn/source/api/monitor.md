# Monitor

```{currentmodule} minihorn.monitor
```

O módulo `monitor` fornece monitoramento avançado em tempo real do 
espectrômetro, incluindo métricas de performance, sistema de alertas 
configurável e logging estruturado.

## Classe Principal

```{autoclass} SpectrometerMonitor
:members:
:undoc-members:
:show-inheritance:
:special-members: __init__
```

## Métricas de Performance

O sistema monitora as seguintes métricas em tempo real:

**Processamento de Dados**
   * Taxa de throughput (espectros/segundo)
   * Latência de processamento
   * Uso de CPU e memória
   * Taxa de perda de dados

**Qualidade do Sinal**
   * Nível de potência média
   * Variação RMS
   * Detecção de saturation
   * SNR estimado

**Sistema GNU Radio**
   * Taxa de amostragem efetiva
   * Underruns/Overruns do buffer
   * Status das conexões
   * Uso de threads

**Armazenamento**
   * Taxa de escrita em disco
   * Espaço disponível
   * Compressão efetiva
   * Integridade dos arquivos

## Sistema de Alertas

O monitor implementa alertas configuráveis:

| Tipo de Alerta | Trigger | Ação |
|-----------------|---------|------|
| **CPU Alto** | > 90% por 30s | Log + notificação |
| **Memória Baixa** | < 100MB livre | Log + cleanup |
| **Disco Cheio** | < 1GB livre | Parar gravação |
| **Perda de Dados** | > 1% dropped | Ajustar buffers |
| **Hardware Falha** | USRP desconectado | Modo dummy |
| **Temporário** | Condição transitória | Log apenas |

## Configuração de Monitoramento

```python
from minihorn.monitor import SpectrometerMonitor

# Configurar monitor
monitor = SpectrometerMonitor(
    update_interval=1.0,        # Atualizar a cada 1 segundo
    alert_thresholds={
        'cpu_percent': 90.0,      # CPU > 90%
        'memory_mb': 100.0,       # Memória < 100MB
        'disk_gb': 1.0,          # Disco < 1GB
        'data_loss_percent': 1.0  # Perda > 1%
    },
    enable_alerts=True,
    log_level='INFO'
)

# Iniciar monitoramento
monitor.start()

# O monitor roda em thread separada
# Pode ser verificado com monitor.get_status()
```

## Relatórios de Status

O monitor gera relatórios estruturados:

```python
# Obter status atual
status = monitor.get_status()

print(f"CPU: {status['cpu_percent']:.1f}%")
print(f"Memória: {status['memory_mb']:.1f} MB")
print(f"Throughput: {status['spectra_per_second']:.1f} esp/s")
print(f"Latência: {status['processing_latency_ms']:.1f} ms")
```

Exemplo de relatório:

```json
{
  "timestamp": "2026-03-06T14:30:45.123Z",
  "system": {
    "cpu_percent": 45.2,
    "memory_mb": 512.0,
    "disk_gb": 15.4
  },
  "spectrometer": {
    "spectra_per_second": 5.0,
    "processing_latency_ms": 12.5,
    "data_loss_percent": 0.0
  },
  "gnuradio": {
    "sample_rate": 20000000.0,
    "underruns": 0,
    "overruns": 0
  }
}
```

## Logging Estruturado

O sistema de logging é colorido e estruturado:

```
[2026-03-06 14:30:45] INFO     📈 Performance: 5.2 esp/s
[2026-03-06 14:30:46] INFO     💾 Disk: 15.4 GB livres  
[2026-03-06 14:30:47] WARNING  ⚠️  CPU alto: 92.1%
[2026-03-06 14:30:48] ERROR    ❌ Hardware falha: USRP desconectado
```

## Integração com Espectrômetro

```python
from minihorn.spectrometer_core import Spectrometer
from minihorn.monitor import SpectrometerMonitor

# Criar espectrômetro
spec = Spectrometer(sample_rate=20e6, center_freq=1.42e9)

# Criar monitor
monitor = SpectrometerMonitor()

# Conectar monitor ao espectrômetro
monitor.attach_spectrometer(spec)

# Iniciar ambos
monitor.start()
spec.start()

# Monitor acompanha o espectrômetro automaticamente
```

## Notificações e Alertas

O sistema pode enviar notificações:

* **Console**: Logs coloridos
* **Arquivo**: Arquivo de log rotativo
* **Email**: SMTP configurável (futuro)
* **Webhook**: HTTP POST (futuro)

## Métricas Avançadas

Para análise detalhada:

```python
# Histórico de métricas
history = monitor.get_history(minutes=30)

# Análise estatística
stats = monitor.get_statistics()

# Exportar relatório
monitor.export_report("relatorio_20260306.json")
```

Ver também: {doc}`spectrometer`, {doc}`hdf5_writer`