# Viewer

```{currentmodule} minihorn.viewer.viewer
```

O módulo `viewer` fornece uma interface gráfica interativa para visualização e 
análise de dados espectrais em tempo real e offline, desenvolvida com Tkinter 
e Matplotlib.

## Classe Principal

```{autoclass} SpectralViewer
:members:
:undoc-members:
:show-inheritance:
:special-members: __init__
```

## Interface do Usuário

O SpectralViewer apresenta uma interface intuitiva com três abas principais:

### 1. Aba "Espectro"
- **Plot principal**: Visualização do espectro em tempo real
- **Controles de escala**: Linear/Logarítmica em X e Y  
- **Zoom interativo**: Mouse wheel e seleção por região
- **Cursor**: Frequência e amplitude sob o mouse
- **Marcadores**: Linhas espectrais conhecidas

### 2. Aba "Waterfall" 
- **Plot 2D**: Espectrograma temporal colorido
- **Escala de cores**: Configurável (viridis, plasma, jet)
- **Navegação temporal**: Barra de rolagem
- **Sobreposição**: Espectro médio opcional

### 3. Aba "Estatísticas"
- **Resumo dos dados**: Informações do arquivo HDF5
- **Metadados**: Observação, instrumento, localização
- **Histogramas**: Distribuição de potência por canal
- **Estatísticas descritivas**: Média, desvio, min/max

## Funcionalidades Avançadas

### Análise Interativa

```python
from minihorn.viewer.viewer import SpectralViewer
import tkinter as tk

# Criar interface
root = tk.Tk()
viewer = SpectralViewer(root)

# Carregar dados
viewer.load_hdf5_file("observacao.h5")

# Configurar análise
viewer.enable_line_detection(threshold=3.0)
viewer.set_frequency_range(1.42e9 - 1e6, 1.42e9 + 1e6)
viewer.set_colormap('viridis')

root.mainloop()
```

### Detecção de Linhas Espectrais

O viewer implementa algoritmos para detectar automaticamente linhas espectrais:

$$S_{\text{line}} = \frac{S(f) - \langle S \rangle}{\sigma_S} > \text{threshold}$$

onde $\langle S \rangle$ é a média espectral e $\sigma_S$ é o desvio padrão.

```python
# Configurar detecção
viewer.line_detection_params = {
    'threshold': 3.0,        # Limiar em sigmas
    'min_width': 3,          # Largura mínima em canais
    'max_width': 50,         # Largura máxima em canais
    'prominence': 0.1        # Proeminência relativa
}
```

### Exportação de Dados

```python
# Exportar espectro selecionado
viewer.export_spectrum(
    filename="spectrum_export.txt",
    format="ascii",          # ascii, fits, hdf5
    frequency_unit="MHz",    # Hz, kHz, MHz, GHz
    flux_unit="K"           # K, Jy, arbitrary
)

# Exportar figura
viewer.export_plot(
    filename="spectrum_plot.png",
    dpi=300,
    format="png"            # png, pdf, svg, eps
)
```

## Configuração de Visualização

### Personalizar Cores e Estilo

```python
# Tema escuro
viewer.set_theme({
    'bg_color': '#2e2e2e',
    'fg_color': '#ffffff', 
    'grid_color': '#404040',
    'line_color': '#00ff00',
    'marker_color': '#ff0000'
})

# Configurar matplotlib
viewer.configure_matplotlib({
    'figure.facecolor': '#2e2e2e',
    'axes.facecolor': '#2e2e2e',
    'axes.edgecolor': '#ffffff',
    'axes.labelcolor': '#ffffff',
    'xtick.color': '#ffffff',
    'ytick.color': '#ffffff'
})
```

### Layout Responsivo

```python
# Configurar layout
viewer.configure_layout({
    'plot_height': 400,      # pixels
    'control_width': 200,    # pixels  
    'status_height': 30,     # pixels
    'toolbar_height': 40     # pixels
})
```

## Análise de Dados

### Ferramentas de Medição

**1. Cursor Interativo**
- Mostra frequência e amplitude em tempo real
- Diferença entre dois pontos (Δf, ΔS)
- Conversão de unidades automática

**2. Zoom e Pan**
- Zoom com roda do mouse
- Pan com botão direito + arrastar
- Reset com duplo clique

**3. Seleção de Região**
- Selecionar região com Shift + arrastar
- Calcular estatísticas da região
- Ajustar linha de base

### Calibração Visual

```python
# Aplicar calibração visual
viewer.apply_calibration_curve(
    calibration_data=cal_data,
    reference_frequency=1.42e9,
    flux_standard="Cas A"    # Padrão de fluxo
)

# Conversão de unidades
viewer.convert_units(
    from_unit="arbitrary",
    to_unit="K",            # Kelvin
    system_temperature=50.0
)
```

### Filtros e Processamento

```python
# Aplicar filtros
viewer.apply_filter({
    'type': 'savgol',       # Savitzky-Golay
    'window': 11,           # Janela do filtro
    'poly_order': 3         # Ordem polinomial
})

# Subtração de linha de base
viewer.subtract_baseline({
    'method': 'polynomial', # polynomial, spline
    'order': 3,            # Ordem do polinômio
    'exclude_ranges': [(1.42e9-5e5, 1.42e9+5e5)]  # Excluir linhas
})
```

## Integração com Espectrômetro

### Monitoramento em Tempo Real

```python
from minihorn.spectrometer_core import Spectrometer
from minihorn.viewer.viewer import SpectralViewer
import tkinter as tk

# Configurar espectrômetro
spec = Spectrometer(sample_rate=20e6, center_freq=1.42e9)

# Criar viewer
root = tk.Tk()
viewer = SpectralViewer(root)

# Conectar para tempo real
viewer.connect_spectrometer(spec)

# Stream em tempo real
spec.start()
viewer.start_realtime_display(update_rate=2.0)  # 2 FPS

root.mainloop()
```

### Buffer Circular

O viewer mantém um buffer circular para dados em tempo real:

```python
# Configurar buffer
viewer.set_buffer_size(3600)  # 1 hora de dados
viewer.set_update_rate(1.0)   # 1 Hz

# Controles de playback
viewer.enable_playback_controls()
viewer.set_playback_speed(1.0)  # Tempo real
```

## Formatos de Arquivo Suportados

### HDF5 (Nativo)

```python
# Carregar arquivo HDF5
viewer.load_hdf5_file("observacao.h5")

# Navegação automática por datasets
datasets = viewer.list_available_datasets()
viewer.select_dataset("spectrum")
```

### Outros Formatos

```python
# FITS (Astronomy)
viewer.load_fits_file("spectrum.fits")

# ASCII/CSV
viewer.load_ascii_file("data.txt", delimiter=",")

# NumPy binário
viewer.load_numpy_file("spectrum.npy")
```

## Plugins e Extensões

### Sistema de Plugins

```python
# Registrar plugin customizado
class MyAnalysisPlugin:
    def __init__(self, viewer):
        self.viewer = viewer
        
    def process(self, spectrum, frequencies):
        # Análise personalizada
        result = custom_analysis(spectrum)
        return result

viewer.register_plugin("my_analysis", MyAnalysisPlugin)
```

### Extensões Disponíveis

- **Pulsar Analysis**: Busca por pulsares
- **RFI Detection**: Detecção de interferência
- **Doppler Correction**: Correção Doppler
- **Polarimetry**: Análise de polarização

## Exemplo Completo de Análise

```python
import tkinter as tk
from minihorn.viewer.viewer import SpectralViewer

# Criar aplicação de análise
def create_analysis_app():
    root = tk.Tk()
    root.title("Minihorn Spectral Analyzer")
    root.geometry("1200x800")
    
    # Criar viewer  
    viewer = SpectralViewer(root)
    
    # Configurar para linha H I
    viewer.set_rest_frequency(1.420405751e9)  # Hz
    viewer.enable_velocity_axis(reference_frame="LSRK")
    
    # Carregar dados
    if viewer.load_hdf5_file("hi_survey.h5"):
        # Configurar visualização
        viewer.set_frequency_range(1.42e9 - 5e6, 1.42e9 + 5e6)
        viewer.apply_hanning_smoothing(width=3)
        viewer.subtract_continuum(order=1)
        
        # Detectar linhas H I
        lines = viewer.detect_hi_lines(
            velocity_range=(-500, 500),  # km/s
            threshold=3.0
        )
        
        print(f"Detectadas {len(lines)} componentes H I")
        
    return root, viewer

# Executar aplicação
if __name__ == "__main__":
    root, viewer = create_analysis_app()
    root.mainloop()
```

## Atalhos de Teclado

| Tecla | Função |
|-------|---------|
| **Ctrl+O** | Abrir arquivo |
| **Ctrl+S** | Salvar dados |
| **Ctrl+E** | Exportar gráfico |
| **Space** | Pausar/retomar tempo real |
| **R** | Reset zoom |
| **L** | Alternar escala log/linear |
| **G** | Alternar grid |
| **C** | Cursor on/off |
| **M** | Marcadores on/off |

Ver também: {doc}`spectrometer`, {doc}`hdf5_writer`, {doc}`monitor`