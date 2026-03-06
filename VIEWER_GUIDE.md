# 🛰️ Minihorn Scientific Viewer - Guia de Uso

## Visualizador Científico Interativo

O **Minihorn Scientific Viewer** é um visualizador moderno baseado em **Panel + HoloViews** para análise de dados espectrais de radioastronomia em tempo real.

## ✨ Funcionalidades Científicas

### 🌊 Waterfall Interativo
- Visualização de cascata temporal em tempo real
- Crosshair para exploração contínua
- Dynamic range ajustável com auto-escala
- Colormap científico (viridis)

### 📊 Análise Espectral
- **Light Curves**: Clique em frequência → série temporal
- **Spectrum Slices**: Clique no tempo → espectro instantâneo  
- **Average Spectrum**: Espectro médio para calibração

### 🧹 Processamento de Sinais
- **Baseline Subtraction**: Algoritmo ARPLS para correção de linha de base
- **Smoothing**: Filtro gaussiano ajustável (0-5 canais)
- **RFI Detection**: Detecção automática usando MAD (Median Absolute Deviation)

### 🌌 Coordenadas Astronômicas
- Conversão automática Alt/Az → Galáctico (l, b)
- Mapa Mollweide com trajetória do feixe
- Telemetria em tempo real
- Overlay do plano galáctico

### ⚙️ Controles Interativos
- Resampling temporal via xarray
- Threshold de RFI ajustável
- Modo dinâmico/estático
- Auto-escala de percentis

## 🚀 Como Usar

### 1. Instalação
```bash
# Instalar dependências
pip install -e .

# Verificar comandos disponíveis
minihorn-viewer --help
```

### 2. Gerar Dados de Teste
```bash
# Criar dados simulados para demo
python create_test_data.py
```

### 3. Executar o Viewer

#### Modo Básico
```bash
# Usar arquivo padrão spectrometer.h5
minihorn-viewer
```

#### Modo Avançado
```bash
# Arquivo específico
minihorn-viewer --file dados.h5

# Porta personalizada
minihorn-viewer --port 5007

# Auto-abrir browser
minihorn-viewer --show
```

### 4. Acesso Web
O viewer roda como aplicação web:
- **URL**: http://localhost:5006/
- **Interface**: Moderna e responsiva
- **Performance**: ~3-4% CPU, 50MB RAM

## 📋 Interface do Viewer

```
+--------------------------------------+
| Controls                             |
| [Baseline] [Smoothing] [Dyn Range]   |
+--------------------------------------+

+--------------------------------------+ | Telemetry    |
| Waterfall Realtime                   | | Alt: 45.2°   |
| (crosshair interativo)               | | Az: 180.1°   |
|                                      | | l: 125.3°    |
|                                      | | b: -2.1°     |
+--------------------------------------+ +--------------+

+------------------+-------------------+
| Light Curve      | Spectrum Slice    |
| (freq selecion.) | (tempo selection) |
+------------------+-------------------+

+--------------------------------------+
| Average Spectrum                     |
+--------------------------------------+

+--------------------------------------+
| Galactic Mollweide Map               |
| (trajetória + posição atual)         |
+--------------------------------------+
```

## 🔬 Funcionalidades Científicas Detalhadas

### Baseline Subtraction (ARPLS)
- **Algoritmo**: Asymmetric Least Squares
- **Parâmetro λ**: 1×10⁵ (otimizado para espectros HI)
- **Uso**: Remove deriva instrumental e continuum

### RFI Detection (MAD)
- **Método**: Median Absolute Deviation
- **Threshold**: 6σ (configurável)
- **Visualização**: Pontos vermelhos no espectro
- **Robustez**: Resistente a outliers

### Coordenadas Galácticas
- **Conversão**: Alt/Az → (l,b) via Astropy
- **Site**: BINGO telescope (Paraíba, Brasil)
- **Projeção**: Mollweide para mapa celeste
- **Tempo**: Coordenadas UTC com correção

### Performance em Tempo Real
- **Taxa**: 25 spectra/s (típico)
- **Buffer**: 500 linhas circulares
- **Atualização**: 200ms (5 Hz)
- **Overhead**: < 5% CPU sem GPU

## 📁 Formato de Dados

### Estrutura HDF5 Esperada
```
spectrometer.h5
├── waterfall (time × frequency)  # Dados principais
├── frequency                     # Array de frequências [Hz]
├── time                         # Timestamps ISO
├── alt                         # Altitude [graus]
└── az                         # Azimute [graus]
```

### Metadados Opcionais
```python
attrs = {
    'center_frequency': 1420.4e6,    # Hz
    'sample_rate': 20e6,             # Hz  
    'telescope': 'BINGO',
    'location': 'Paraíba, Brazil'
}
```

## 🛠️ Troubleshooting

### Problemas Comuns

**1. Astropy não disponível**
```
Warning: Astropy not available - galactic coordinates disabled
```
- **Solução**: `pip install astropy>=5.0.0`
- **Impacto**: Coordenadas galácticas desabilitadas

**2. Arquivo HDF5 não encontrado**
```
FileNotFoundError: spectrometer.h5
```
- **Solução**: `python create_test_data.py`
- **Alternativa**: `minihorn-viewer --file seu_arquivo.h5`

**3. Porta ocupada**
```
OSError: Address already in use
```
- **Solução**: `minihorn-viewer --port 5007`

### Dependências Mínimas
```
panel>=0.14.0
holoviews>=1.14.0  
numpy>=1.21.0
h5py>=3.6.0
scipy>=1.8.0
astropy>=5.0.0     # Opcional
```

## 🎯 Casos de Uso Científicos

### 1. Monitoramento RFI
- Visualização em tempo real de interferências
- Detecção automática com MAD
- Correlação RFI vs pointing

### 2. Calibração Espectral
- Average spectrum para bandpass
- Baseline correction para drift
- Dynamic range para ganho

### 3. Observação HI
- Line detection em 1420.4 MHz
- Velocity mapping via Doppler
- Galactic coordinate overlay

### 4. Análise Temporal
- Light curves para variabilidade
- Scan pattern verification
- Data quality assessment

## 🚀 Próximas Melhorias

### Planejadas
- [ ] Spectral kurtosis para RFI
- [ ] Hot/cold calibration 
- [ ] Bandpass correction automática
- [ ] Export de dados processados

### Avançadas (Futuro)
- [ ] HEALPix mapping en tempo real
- [ ] Machine learning RFI detection
- [ ] Doppler correction automática
- [ ] Multi-beam support

---

## 📞 Suporte

**BINGO Collaboration - 2026**
- 📧 Email: bingo@example.com
- 📚 Docs: [CONTRIBUTING.md](CONTRIBUTING.md)
- 🐛 Issues: GitHub Issues
- 💬 Discussões: GitHub Discussions

---

*Desenvolvido para radioastronomia moderna com Python científico* 🐍🔭