# Spectrometer

```{currentmodule} minihorn.spectrometer_core
```

O módulo `spectrometer_core` implementa o núcleo do espectrômetro de radioastronomia,
integrando GNU Radio, processamento FFT e gerenciamento de dados em tempo real.

## Classe Principal

```{autoclass} Spectrometer
:members:
:undoc-members:
:show-inheritance:
:special-members: __init__
```

## Arquitetura GNU Radio

O espectrômetro utiliza um flowgraph GNU Radio otimizado:

```
Source → Filtro → FFT → Integrador → Sink
```

### Componentes do Pipeline

**1. Source (Entrada)**
   * USRP Source para dispositivos USRP
   * RTL-SDR Source para dongles RTL
   * File Source para testes com arquivos

**2. Filtro Anti-aliasing**
   * Filtro passa-baixa configurável
   * Decimação opcional
   * Controle automático de ganho (AGC)

**3. FFT (Análise Espectral)**
   * FFT de tamanho configurável (512 a 65536 pontos)
   * Janelamento Hann/Hamming/Blackman
   * Overlap configurável (0-75%)

**4. Integrador**
   * Promediação temporal configurável
   * Buffer circular para eficiência
   * Sincronização de timestamps

**5. Sink (Saída)**
   * Queue Sink para processamento Python
   * File Sink para depuração
   * Vector Sink para análise offline

## Configuração Avançada

### Parâmetros de Performance

| Parâmetro | Faixa | Padrão | Descrição |
|-----------|-------|--------|-----------|
| **FFT Size** | 512-65536 | 4096 | Resolução espectral |
| **Integration** | 0.1-3600s | 1.0s | Tempo de integração |
| **Overlap** | 0-75% | 50% | Sobreposição FFT |
| **Decimation** | 1-1024 | 1 | Redução taxa de amostragem |

### Otimização de Threads

```python
# Configurar threads GNU Radio
spec = Spectrometer(
    sample_rate=20e6,
    center_freq=1.42e9,
    max_noutput_items=4096,    # Tamanho do buffer
    min_noutput_items=1024,     # Buffer mínimo
    thread_priority='high'      # Prioridade da thread
)
```

## Processamento de Sinais

### FFT e Janelamento

O sistema implementa FFT otimizada com diferentes tipos de janela:

$$W_{\text{Hann}}(n) = 0.5 - 0.5\cos\left(\frac{2\pi n}{N-1}\right)$$

$$W_{\text{Hamming}}(n) = 0.54 - 0.46\cos\left(\frac{2\pi n}{N-1}\right)$$

$$W_{\text{Blackman}}(n) = 0.42 - 0.5\cos\left(\frac{2\pi n}{N-1}\right) + 0.08\cos\left(\frac{4\pi n}{N-1}\right)$$

```python
# Configurar janelamento
spec.set_window_function('hann')
spec.set_fft_size(4096)
spec.set_overlap_factor(0.5)
```

### Integração Temporal

A integração temporal é implementada como:

$$S_{\text{int}}(f) = \frac{1}{N} \sum_{i=1}^{N} |FFT(x_i(t))|^2$$

onde $N$ é o número de FFTs integradas e $x_i(t)$ são os segmentos de dados.

### Calibração

```python
# Calibração básica
spec.set_calibration_mode('auto')

# Calibração manual
cal_data = {
    'system_temperature': 50.0,  # Kelvin
    'gain_curve': numpy.array([...]),
    'noise_figure': 2.5  # dB
}
spec.apply_calibration(cal_data)
```

## Hardware Suportado

### USRP (Ettus Research)

```python
# Configuração USRP
spec = Spectrometer(
    source_type='usrp',
    device_args='type=b200',
    sample_rate=20e6,
    center_freq=1.42e9,
    gain=30,
    antenna='RX2'
)
```

**Dispositivos Testados:**
- B200/B210: 70 MHz - 6 GHz
- N200/N210: Com daughterboards
- X300/X310: Performance máxima

### RTL-SDR

```python
# Configuração RTL-SDR  
spec = Spectrometer(
    source_type='rtlsdr',
    device_index=0,
    sample_rate=2.4e6,
    center_freq=1.42e9,
    gain=30,
    bias_tee=False
)
```

**Dongles Suportados:**
- RTL2832U + R820T/R828D
- Faixa: 24-1766 MHz
- Taxa máxima: 3.2 MS/s

### Modo Simulado

```python
# Usar DummySource
from minihorn.dummy_source import DummySource

dummy = DummySource(
    sample_rate=20e6,
    center_freq=1.42e9,
    signal_type='gaussian_noise'
)

spec = Spectrometer(source=dummy)
```

## Monitoramento e Controle

### Status em Tempo Real

```python
# Verificar status
status = spec.get_status()
print(f"Taxa atual: {status['actual_sample_rate']} Hz")
print(f"CPU usage: {status['cpu_usage']}%") 
print(f"Underruns: {status['underruns']}")
print(f"Overruns: {status['overruns']}")
```

### Controle Dinâmico

```python
# Ajustar parâmetros durante operação
spec.set_center_frequency(1.421e9)  # Ajustar frequência
spec.set_gain(25)                   # Ajustar ganho
spec.set_integration_time(2.0)      # Mudar integração
```

### Tratamento de Erros

```python
try:
    spec.start()
except RuntimeError as e:
    if "USRP" in str(e):
        print("Hardware USRP não encontrado")
        spec.use_dummy_source()
    elif "sample_rate" in str(e):
        print("Taxa de amostragem não suportada")
        spec.set_sample_rate(10e6)
```

## Exemplo de Uso Avançado

```python
import numpy as np
from minihorn.spectrometer_core import Spectrometer
from minihorn.hdf5_writer import HDF5Writer
import time

# Configuração completa
spec = Spectrometer(
    source_type='usrp',
    device_args='type=b200',
    sample_rate=20e6,
    center_freq=1.42e9,
    fft_size=4096,
    integration_time=1.0,
    window='hann',
    overlap=0.5,
    gain=30,
    antenna='RX2'
)

# Conectar writer
writer = HDF5Writer("observacao_hi.h5")
spec.connect_sink(writer)

# Configuração dinâmica
def adaptive_gain_control():
    """Controle automático de ganho."""
    while spec.is_running():
        power_level = spec.get_power_level()
        if power_level < -60:  # dBm
            spec.set_gain(min(spec.get_gain() + 1, 50))
        elif power_level > -30:  # dBm  
            spec.set_gain(max(spec.get_gain() - 1, 0))
        time.sleep(5)

# Iniciar com controle adaptativo
spec.start()
threading.Thread(target=adaptive_gain_control, daemon=True).start()

# Observação
try:
    time.sleep(3600)  # 1 hora
except KeyboardInterrupt:
    print("Interrompido pelo usuário")

# Finalizar
spec.stop()
writer.close()
```

## Performance e Otimização

### Benchmarks Típicos

| Hardware | Taxa (MS/s) | FFT Size | CPU Usage |
|----------|-------------|----------|-----------|
| Intel i7-8700K | 20 | 4096 | 45% |
| Intel i5-6500 | 10 | 2048 | 60% |
| Raspberry Pi 4 | 2.4 | 1024 | 85% |

### Dicas de Otimização

1. **Use FFT sizes como potências de 2**
2. **Ajuste max_noutput_items baseado na RAM**
3. **Use decimação para reduzir carga de CPU**
4. **Configure prioridade alta para threads críticas**

Ver também: {doc}`hdf5_writer`, {doc}`monitor`, {doc}`viewer`