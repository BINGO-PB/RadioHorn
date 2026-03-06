# Minihorn Package

```{currentmodule} minihorn
```

Esta é a documentação da API principal do pacote Minihorn. O Minihorn é um 
espectrômetro de radioastronomia baseado em GNU Radio que oferece aquisição, 
processamento e armazenamento de dados espectrais em tempo real.

## Módulos Principais

O pacote Minihorn está organizado nos seguintes módulos principais:

```{autosummary}
:toctree: generated/
:template: module.rst

minihorn.spectrometer_core
minihorn.dummy_source
minihorn.hdf5_writer
minihorn.monitor
minihorn.queue_sink
minihorn.run
minihorn.spectrometer_metadata
minihorn.writer_thread
minihorn.viewer
```

## Classes Principais

```{autosummary}
:toctree: generated/
:template: class.rst

spectrometer_core.Spectrometer
dummy_source.DummySource
dummy_source.AstronomicalSignalGenerator  
hdf5_writer.HDF5Writer
monitor.SpectrometerMonitor
queue_sink.QueueSink
spectrometer_metadata.ObservationMetadata
writer_thread.WriterThread
viewer.SpectralViewer
```

## Funções de Utilitários

```{autosummary}
:toctree: generated/

run.main
run.setup_logging
run.parse_arguments
```

## Arquitetura do Sistema

### Processamento de Dados

O Minihorn implementa um pipeline de processamento em tempo real:

```
USRP/RTL-SDR → GNU Radio → FFT → Integração → HDF5
                    ↓
                 Monitor → Alertas/Logs
                    ↓  
                  Queue → Viewer (opcional)
```

### Componentes Principais

| Componente | Função | Arquivo |
|------------|--------|----------|
| **Spectrometer** | Core do processamento | `spectrometer_core.py` |
| **DummySource** | Simulação de sinais | `dummy_source.py` |
| **HDF5Writer** | Armazenamento de dados | `hdf5_writer.py` |
| **Monitor** | Monitoramento em tempo real | `monitor.py` |
| **Viewer** | Visualização interativa | `viewer/viewer.py` |

## Configuração do Sistema

### Parâmetros Essenciais

```python
from minihorn import Spectrometer

# Configuração básica
spec = Spectrometer(
    sample_rate=20e6,        # 20 MHz
    center_freq=1.42e9,      # Linha H I
    fft_size=4096,          # 4K canais
    integration_time=1.0,    # 1 segundo
    gain=30                  # Ganho do receptor
)
```

### Hardware Suportado

* **USRP**: B200, B210, N200, N210, X300, X310
* **RTL-SDR**: Dongles RTL2832U com R820T/R828D
* **HackRF**: HackRF One (experimental)
* **BladeRF**: xA4, xA4, x115 (experimental)

## Exemplo de Uso Completo

```python
import numpy as np
from minihorn import (
    Spectrometer, 
    HDF5Writer, 
    SpectrometerMonitor,
    ObservationMetadata
)

# 1. Criar metadados da observação
metadata = ObservationMetadata(
    telescope_name="Minihorn",
    observer_name="Radioastrônomo",
    project_name="Survey H I",
    target_name="M31",
    ra_deg=10.6847,
    dec_deg=41.2687
)

# 2. Configurar espectrômetro
spec = Spectrometer(
    sample_rate=20e6,
    center_freq=1.42e9,
    fft_size=4096,
    integration_time=1.0
)

# 3. Configurar armazenamento
writer = HDF5Writer(
    filename="m31_hi_survey.h5",
    metadata=metadata
)

# 4. Configurar monitor
monitor = SpectrometerMonitor()
monitor.attach_spectrometer(spec)

# 5. Conectar pipeline
spec.connect_sink(writer)

# 6. Iniciar observação
monitor.start()
spec.start()

# 7. Observar por 1 hora
time.sleep(3600)

# 8. Finalizar
spec.stop()
monitor.stop()
writer.close()

print(f"Observação concluída: {writer.filename}")
```

## Calibração e Análise

### Calibração de Ganho

```python
# Medir ruído do sistema
noise_spectrum = spec.measure_system_noise(duration=60)
system_temp = spec.calculate_system_temperature(noise_spectrum)

# Aplicar calibração
spec.set_calibration(
    system_temperature=system_temp,
    gain_curve=gain_calibration_data
)
```

### Análise Espectral

```python
# Carregar dados observados
with h5py.File("observacao.h5", "r") as f:
    spectrum = f["spectrum"][:]
    frequencies = f["frequencies"][:]
    
# Análise básica
mean_spectrum = np.mean(spectrum, axis=0)
rms_noise = np.std(spectrum, axis=0)
snr = mean_spectrum / rms_noise

# Detectar linhas espectrais
lines = find_spectral_lines(mean_spectrum, threshold=3*rms_noise)
```

## Integração com Outras Ferramentas

### CASA (Common Astronomy Software Applications)

```python
# Converter para formato CASA
from minihorn.utils import convert_to_casa

convert_to_casa("observacao.h5", "observacao.ms")
```

### Astropy

```python
from astropy.coordinates import SkyCoord
from astropy.time import Time
import astropy.units as u

# Coordenadas do alvo
target = SkyCoord(
    ra=metadata.ra_deg*u.deg, 
    dec=metadata.dec_deg*u.deg
)

# Tempo da observação
obs_time = Time(metadata.start_time)
```

Ver também: {doc}`spectrometer`, {doc}`viewer`, {doc}`dummy_source`