# Dummy Source

```{currentmodule} minihorn.dummy_source
```

O módulo `dummy_source` fornece simulação avançada de sinais astronômicos para 
testes, desenvolvimento e demonstração do espectrômetro sem necessidade de hardware.

## Classes Principais

```{autoclass} DummySource
:members:
:undoc-members:
:show-inheritance:
:special-members: __init__
```

```{autoclass} AstronomicalSignalGenerator  
:members:
:undoc-members:
:show-inheritance:
:special-members: __init__
```

## Tipos de Sinais Disponíveis

### 1. Ruído Gaussiano

Simula ruído térmico de receptor:

$$s(t) = \mathcal{N}(0, \sigma^2)$$

onde $\sigma$ é o desvio padrão configurável.

```python
from minihorn.dummy_source import DummySource

# Ruído branco gaussiano
dummy = DummySource(
    signal_type='gaussian_noise',
    noise_power=-60.0,  # dBm
    sample_rate=20e6
)
```

### 2. Linha Espectral H I

Simula a linha de hidrogênio neutro em 21 cm:

$$S(f) = S_0 \exp\left(-\frac{(f-f_0)^2}{2\sigma_f^2}\right)$$

```python
# Linha H I com múltiplas componentes
dummy = DummySource(
    signal_type='hi_line',
    rest_frequency=1.420405751e9,
    line_components=[
        {'velocity': 0.0, 'amplitude': 1.0, 'width': 10.0},     # km/s
        {'velocity': 50.0, 'amplitude': 0.5, 'width': 15.0},   # Componente secundária
    ]
)
```

### 3. Continuum Galáctico

Modela emissão de continuum da Via Láctea:

$$S(f) = S_{\text{ref}} \left(\frac{f}{f_{\text{ref}}}\right)^{\alpha}$$

com índice espectral $\alpha \approx -2.6$.

```python
# Continuum sincrótron
dummy = DummySource(
    signal_type='galactic_continuum',
    reference_flux=100.0,        # Jy
    spectral_index=-2.6,        
    reference_freq=1.42e9
)
```

### 4. Pulsar

Simula sinais pulsados periódicos:

$$s(t) = A(t) \cos(2\pi f_0 t + \phi(t))$$

```python
# Pulsar B0329+54
dummy = DummySource(
    signal_type='pulsar',
    period=0.714518,          # segundos
    pulse_width=0.05,         # fração do período
    dispersion_measure=26.8,   # pc cm⁻³
    flux_density=150e-3       # Jy  
)
```

### 5. RFI (Interferência)

Simula interferência de radiofrequência:

```python
# RFI de banda estreita
dummy = DummySource(
    signal_type='rfi',
    rfi_frequencies=[1.42e9 + 10e3, 1.42e9 - 5e3],  # Hz
    rfi_powers=[10.0, 5.0],                          # dB acima do ruído
    rfi_bandwidths=[100, 50]                         # Hz
)
```

## Configuração Astronômica

### Sistema de Coordenadas

```python
from astropy.coordinates import SkyCoord
from astropy.time import Time
import astropy.units as u

# Configurar coordenadas do alvo
target = SkyCoord(
    ra=83.633083*u.deg,    # M42 - Nebulosa de Órion
    dec=-5.391111*u.deg,
    frame='icrs'
)

dummy = DummySource(
    target_coordinates=target,
    observation_time=Time.now(),
    site_latitude=-7.0*u.deg,     # BINGO
    site_longitude=-36.0*u.deg
)
```

### Efeitos Físicos

**1. Efeito Doppler**

$$f_{\text{obs}} = f_0 \left(1 + \frac{v_r}{c}\right)$$

```python
# Incluir velocidade radial
dummy.set_radial_velocity(50.0)  # km/s (recessão)
```

**2. Rotação Diferencial Galáctica**

$$v(R) = \Theta_0 \left(\frac{R_0}{R}\right)^{\beta}$$

```python
# Modelar rotação da Via Láctea
dummy.set_galactic_rotation(
    v0=220.0,     # km/s (velocidade local)
    beta=0.0      # Curva de rotação plana
)
```

**3. Dispersão Interestelar**

$$\tau = 4.149 \times 10^3 \text{ DM } f^{-2}$$ (ms)

```python
# Dispersão temporal (pulsares)
dummy.set_dispersion_measure(26.8)  # pc cm⁻³
```

## Configurações Realísticas

### Observação H I Galáctica

```python
from minihorn.dummy_source import AstronomicalSignalGenerator

# Simular survey H I
generator = AstronomicalSignalGenerator(
    # Parâmetros de observação
    sample_rate=20e6,
    center_freq=1.42e9,
    bandwidth=10e6,
    
    # Ruído do sistema
    system_temperature=50.0,     # K
    antenna_gain=25.0,          # dB
    
    # Linha H I
    hi_components=[
        # Disco galáctico
        {'velocity': 0.0, 'temperature': 80.0, 'width': 8.0},
        # Componente quente
        {'velocity': 5.0, 'temperature': 20.0, 'width': 25.0},
        # Nuvem de alta velocidade  
        {'velocity': -150.0, 'temperature': 5.0, 'width': 15.0}
    ],
    
    # Continuum de fundo
    continuum_temperature=10.0,  # K
    
    # RFI ocasional
    rfi_probability=0.01,        # 1% chance por espectro
    rfi_strength_range=(1.0, 20.0)  # dB
)

# Gerar dados
spectrum = generator.generate_spectrum(integration_time=1.0)
```

### Pulsar B0329+54

```python
# Simular pulsar famoso
pulsar_dummy = DummySource(
    signal_type='pulsar_b0329',
    
    # Parâmetros conhecidos
    period=0.714518618,       # s (muito preciso!)
    period_derivative=2.06e-15, # s/s  
    dispersion_measure=26.833, # pc cm⁻³
    
    # Observação
    observation_frequency=1.42e9,
    bandwidth=10e6,
    integration_time=60.0,    # 1 minuto
    
    # Perfil do pulso
    pulse_components=[
        {'phase': 0.0, 'width': 0.02, 'amplitude': 1.0},      # Componente principal
        {'phase': 0.1, 'width': 0.03, 'amplitude': 0.3},      # Componente secundário
    ]
)
```

### Calibrador Cas A

```python
# Simular fonte de calibração
casa_dummy = DummySource(
    signal_type='point_source',
    
    # Cassiopeia A
    flux_density=2720.0,      # Jy @ 1 GHz
    spectral_index=-0.77,     # Índice espectral
    
    # Variabilidade (remanescente de supernova)
    secular_decline=-0.5,     # %/ano
    
    # Estrutura angular (não resolvida)
    angular_size=320.0        # arcsec
)
```

## Modelagem de Instrumentos

### Função de Transferência

```python
# Modelar resposta do receptor
dummy.set_instrument_response({
    'passband_shape': 'gaussian',
    'center_frequency': 1.42e9,
    'bandwidth_3db': 10e6,
    'sidelobe_level': -40.0,    # dB
    'group_delay': 1e-6         # s
})
```

### Não-linearidades

```python
# Saturação do receptor
dummy.set_nonlinearities({
    'compression_point': -10.0,  # dBm (P1dB)
    'third_order_intercept': 10.0,  # dBm (IP3)
    'noise_figure': 2.5         # dB
})
```

### Quantização ADC

```python
# Efeitos de digitalização
dummy.set_adc_model({
    'bits': 14,                 # Resolução
    'full_scale': 1.0,         # V
    'dither': True,            # Dither automático
    'sampling_jitter': 1e-12   # s RMS
})
```

## Cenários de Teste

### Teste de Sensibilidade

```python
def test_sensitivity():
    """Testar limiar de detecção."""
    
    snr_values = np.logspace(-1, 1, 20)  # SNR de 0.1 a 10
    detection_rate = []
    
    for snr in snr_values:
        dummy = DummySource(
            signal_type='weak_line',
            snr=snr,
            line_width=5.0  # km/s
        )
        
        # Simulação Monte Carlo
        detections = 0
        for trial in range(100):
            spectrum = dummy.generate_spectrum()
            if detect_line(spectrum, threshold=3.0):
                detections += 1
                
        detection_rate.append(detections / 100.0)
    
    return snr_values, detection_rate
```

### Teste de RFI

```python
def test_rfi_mitigation():
    """Testar algoritmos de mitigação de RFI."""
    
    dummy = DummySource(
        signal_type='hi_line_with_rfi',
        hi_snr=5.0,
        rfi_types=['narrowband', 'broadband', 'impulsive'],
        rfi_strengths=[10.0, 15.0, 20.0]  # dB
    )
    
    # Dados com RFI
    raw_spectrum = dummy.generate_spectrum()
    
    # Aplicar mitigação
    clean_spectrum = rfi_mitigation(raw_spectrum)
    
    return raw_spectrum, clean_spectrum
```

## Integração com GNU Radio

### Bloco GNU Radio Customizado

```python
from gnuradio import gr
import numpy as np

class DummySourceBlock(gr.sync_source):
    """Bloco GNU Radio para DummySource."""
    
    def __init__(self, dummy_source):
        gr.sync_source.__init__(
            self,
            name="dummy_source",
            in_sig=None,
            out_sig=[np.complex64]
        )
        self.dummy = dummy_source
        
    def work(self, input_items, output_items):
        output_items[0][:] = self.dummy.get_samples(len(output_items[0]))
        return len(output_items[0])
```

### Flowgraph de Teste

```python  
from gnuradio import gr, blocks
from minihorn.dummy_source import DummySource

def create_test_flowgraph():
    tb = gr.top_block()
    
    # Criar fonte simulada
    dummy = DummySource(signal_type='hi_line')
    source = DummySourceBlock(dummy)
    
    # Pipeline de processamento
    fft = blocks.stream_to_vector(gr.sizeof_gr_complex, 4096)
    sink = blocks.vector_sink_c()
    
    # Conectar
    tb.connect(source, fft, sink)
    
    return tb
```

## Reprodutibilidade

### Semente Determinística 

```python
# Garantir resultados reproduzíveis
dummy = DummySource(
    signal_type='gaussian_noise',
    random_seed=42
)

# Mesmos dados a cada execução
spectrum1 = dummy.generate_spectrum()
dummy.reset_seed(42)
spectrum2 = dummy.generate_spectrum()

assert np.allclose(spectrum1, spectrum2)
```

### Configuração de Benchmark

```python
# Salvar configuração para referência
config = dummy.get_configuration()
with open('test_config.json', 'w') as f:
    json.dump(config, f, indent=2)

# Reproduzir posteriormente 
with open('test_config.json', 'r') as f:
    config = json.load(f)
    
dummy_replica = DummySource.from_config(config)
```

Ver também: {doc}`spectrometer`, {doc}`viewer`, {doc}`monitor`