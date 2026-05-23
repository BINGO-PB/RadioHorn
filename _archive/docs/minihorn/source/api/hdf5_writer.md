# HDF5 Writer

```{currentmodule} minihorn.hdf5_writer
```

O módulo `hdf5_writer` implementa o sistema de armazenamento de dados espectrais
em formato HDF5, incluindo compressão, metadados astronômicos completos e 
organização otimizada para análise científica.

## Classe Principal

```{autoclass} HDF5Writer
:members:
:undoc-members:
:show-inheritance:
:special-members: __init__
```

## Estrutura do Arquivo HDF5

Os arquivos gerados seguem a seguinte estrutura hierárquica:

```
arquivo.h5
├── spectrum [dataset]           # Dados espectrais (N x M)
├── frequencies [dataset]        # Eixo de frequências (M)
├── timestamps [dataset]         # Timestamps UTC (N)
├── metadata [group]
│   ├── observation [group]      # Metadados da observação
│   ├── instrument [group]       # Configuração do instrumento
│   ├── location [group]         # Localização geográfica
│   └── target [group]           # Informações do alvo
└── calibration [group]
    ├── gain [dataset]           # Calibração de ganho
    └── noise_temp [dataset]     # Temperatura de ruído
```

## Metadados Astronômicos

O sistema armazena metadados completos para análise científica:

**Observação**
   * Nome do telescópio
   * Nome do observador
   * Nome do projeto
   * Timestamp de início e fim
   * Condições meteorológicas

**Instrumento**
   * Taxa de amostragem
   * Frequência central
   * Configuração de ganho
   * Tamanho da FFT
   * Tempo de integração

**Localização**
   * Coordenadas geográficas (lat/lon/alt)
   * Fuso horário
   * Nome do sítio

**Alvo Astronômico**
   * Coordenadas equatoriais (RA/Dec)
   * Época das coordenadas
   * Nome do objeto
   * Velocidade radial

## Compressão e Otimização

O HDF5Writer implementa compressão avançada:

| Parâmetro | Valor | Descrição |
|-----------|-------|-----------|
| **Compressão** | LZF | Algoritmo rápido e eficiente |
| **Chunks** | Otimizado | Blocos para acesso eficiente |
| **Shuffle** | Habilitado | Melhora compressão |
| **Fletcher32** | Habilitado | Checksum para integridade |

## Exemplo de Uso

```python
from minihorn.hdf5_writer import HDF5Writer
from minihorn.spectrometer_metadata import ObservationMetadata
import numpy as np

# Criar metadados
metadata = ObservationMetadata(
    telescope_name="Minihorn",
    observer_name="Radioastrônomo",
    project_name="Linha H I"
)

# Criar writer
writer = HDF5Writer(
    filename="observacao.h5",
    metadata=metadata
)

# Escrever dados
frequencies = np.linspace(1.42e9, 1.42e9, 4096)
spectrum = np.random.exponential(1.0, 4096)

writer.write_spectrum(spectrum, frequencies)

# Finalizar arquivo
writer.close()
```

## Formato dos Dados

**Dataset 'spectrum'**
   * Dimensões: (N_tempos, N_canais)
   * Tipo: float32
   * Unidades: Potência arbitrária ou Kelvin
   * Compressão: LZF

**Dataset 'frequencies'**
   * Dimensões: (N_canais,)
   * Tipo: float64
   * Unidades: Hz
   * Precisão: Dupla para astronomia

**Dataset 'timestamps'**
   * Dimensões: (N_tempos,)
   * Tipo: string (ISO 8601)
   * Formato: \"2026-03-06T14:30:45.123456Z\"
   * Timezone: UTC

## Compatibilidade

Os arquivos HDF5 gerados são compatíveis com:

* **Python**: h5py, xarray, astropy
* **CASA**: Common Astronomy Software Applications  
* **MATLAB**: HDF5 toolbox
* **IDL**: HDF5 interface
* **VO Tools**: Virtual Observatory padrão

## Integração com Viewer

O {doc}`viewer` é otimizado para ler estes arquivos:

```python
from minihorn.viewer.viewer import SpectralViewer
import tkinter as tk

root = tk.Tk()
viewer = SpectralViewer(root)

# Carregar arquivo HDF5
viewer.current_file = "observacao.h5"
viewer._load_file_info()
viewer._load_spectrum_data()

root.mainloop()
```

Ver também: {doc}`spectrometer`, {doc}`viewer`, {doc}`monitor`