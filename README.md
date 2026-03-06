# Minihorn 📡

**Espectrômetro de Radioastronomia baseado em GNU Radio**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![GNU Radio](https://img.shields.io/badge/GNU%20Radio-3.10+-green.svg)](https://www.gnuradio.org/)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Contributions Welcome](https://img.shields.io/badge/contributions-welcome-brightgreen.svg?style=flat)](https://github.com/BINGO-Collaboration/Minihorn/contribute)

[![Development Status](https://img.shields.io/badge/status-active%20development-success.svg)](https://github.com/BINGO-Collaboration/Minihorn)
[![Platform](https://img.shields.io/badge/platform-linux-lightgrey.svg)](https://www.linux.org/)
[![HDF5](https://img.shields.io/badge/data%20format-HDF5-orange.svg)](https://www.hdfgroup.org/solutions/hdf5/)
[![USRP Hardware](https://img.shields.io/badge/hardware-USRP-red.svg)](https://www.ettus.com/all-products/usrp-hardware/)
[![BINGO Collaboration](https://img.shields.io/badge/BINGO-Collaboration-purple.svg)](http://www.bingotelescope.org/)

---

## 📖 Sobre o Projeto

O **Minihorn** é um espectrômetro de radioastronomia desenvolvido para observações astronômicas usando dispositivos USRP (Universal Software Radio Peripheral) e o framework GNU Radio. O sistema realiza aquisição, processamento e armazenamento de dados espectrais em tempo real.

### 🎯 Características Principais

- **Real-time Processing**: Processamento de sinais em tempo real usando GNU Radio
- **USRP Integration**: Suporte completo para dispositivos USRP
- **HDF5 Storage**: Armazenamento eficiente de dados em formato HDF5
- **FFT-based Spectrometer**: Análise espectral baseada em FFT com integração configurável
- **Python API**: Interface Python para controle e configuração
- **Scientific Viewer**: Visualizador interativo moderno (Panel + HoloViews)
- **CLI Commands**: `minihorn-run` e `minihorn-viewer` para uso direto
- **Dummy Source**: Fonte simulada para testes e desenvolvimento sem hardware

---

## 🛠️ Instalação

### Pré-requisitos

- Python 3.8+
- GNU Radio 3.10+
- USRP Hardware Drivers (UHD)
- Sistema operacional: Linux (recomendado)

### Instalação Automática

```bash
# Clone o repositório
git clone <repository-url>
cd Minihorn

# Criar ambiente virtual e instalar dependências
make env
make install

# Instalar drivers USRP (se necessário)
make install-usrp
```

### Instalação Manual

```bash
# Criar ambiente virtual
python -m venv venv
source venv/bin/activate

# Instalar dependências
pip install -r requirements.txt
```

---

## 🚀 Uso Rápido

### Setup Inicial (Uma Vez)
```bash
# Clone e setup do ambiente
git clone <repository-url>
cd Minihorn

# Criar ambiente e instalar dependências
make env
make install

# Opcional: instalar drivers USRP para hardware real
make install-usrp
```

### 📊 Visualizador Científico Interativo

O Minihorn inclui um visualizador científico moderno baseado em Panel + HoloViews:

```bash
# Gerar dados de teste
python create_test_data.py

# Executar viewer científico  
minihorn-viewer                      # Arquivo padrão
minihorn-viewer --file data.h5      # Arquivo específico
minihorn-viewer --show              # Auto-abrir browser
```

**Funcionalidades do Viewer:**
- 🌊 **Waterfall interativo** em tempo real
- 📈 **Light curves** e **spectrum slices** por clique
- 🧹 **Baseline subtraction** (ARPLS) e **smoothing**
- 🚨 **RFI detection** automática (MAD)
- 🌌 **Coordenadas galácticas** com mapa Mollweide
- ⚙️ **Controles científicos** para análise

Ver detalhes completos em: [VIEWER_GUIDE.md](VIEWER_GUIDE.md)

### 🧪 Teste Rápido com Fonte Simulada
```bash
# Testar componentes básicos
make test-dummy

# Demo completo com fonte simulada (ideal para primeiros testes)
make run-dummy

# Executar com configuração exemplo
make run-config-example
```

### 📡 Uso com Hardware Real
```bash
# Verificar sistema e dispositivos
make check-system

# Executar com USRP (requer hardware conectado)
make run

# Ou com configuração personalizada
python -m minihorn.run --config minha_config.yaml
```

### Exemplo Básico de Código

```python
from minihorn import Spectrometer

# Configuração para teste (fonte simulada)
config = {
    'sample_rate': 20e6,              # 20 MHz
    'center_freq': 1.42e9,            # Linha do hidrogênio
    'fft_size': 4096,                 # Resolução espectral
    'integration': 200,               # Integração
    'use_dummy_source': True,         # 🧪 Fonte simulada
    'dummy_source_seed': 42           # Para reprodutibilidade
}

# Criar e executar espectrômetro
spec = Spectrometer(**config)
spec.start()

# Processar dados...
# (Ver examples/ para códigos completos)
```

### Parâmetros de Configuração

| Parâmetro | Descrição | Padrão | Unidade |
|-----------|-----------|---------|---------|
| `sample_rate` | Taxa de amostragem | 20e6 | Hz |
| `center_freq` | Frequência central | 1.42e9 | Hz |
| `gain` | Ganho do receptor | 30 | dB |
| `fft_size` | Tamanho da FFT | 4096 | samples |
| `integration` | Número de integrações | 200 | - |
| `use_dummy_source` | Usar fonte simulada | False | bool |

---

## 📁 Estrutura do Projeto

```
Minihorn/
├── src/
│   ├── spectrometer/          # Core do espectrômetro
│   │   ├── spectrometer_core.py   # Classe principal
│   │   ├── queue_sink.py           # Buffer de dados
│   │   ├── hdf5_writer.py          # Escritor HDF5
│   │   ├── monitor.py              # Monitoramento
│   │   └── run.py                  # Interface de execução
│   └── viewer/                # Visualização de dados
│       └── viewer.py              # Interface gráfica
├── notebooks/             # Jupyter notebooks
├── data/                 # Dados de exemplo
├── tools/                # Ferramentas auxiliares
├── requirements.txt      # Dependências Python
├── Makefile             # Automação de tarefas
└── README.md            # Este arquivo
```

---

## 🔬 Funcionalidades

### Espectrômetro Core

- **GNU Radio Flowgraph**: Pipeline de processamento otimizado
- **FFT Processing**: Análise espectral com janelas configuráveis
- **Integration**: Sistema de integração adaptável
- **Queue Management**: Gerenciamento eficiente de buffers
- **🧪 DummySource**: Fonte simulada para testes sem hardware

### Armazenamento de Dados

- **HDF5 Format**: Formato padrão para dados científicos
- **📋 Complete Metadata**: Metadados astronômicos completos
- **Compression**: Compressão LZF para eficiência de armazenamento
- **Time Indexing**: Indexação temporal precisa
- **📊 Structured Layout**: Organização otimizada para análise

### Monitoramento e Controle

- **📈 Real-time Monitoring**: Monitoramento avançado em tempo real
- **Performance Metrics**: Métricas detalhadas de performance do sistema
- **🚨 Alert System**: Sistema configurável de alertas
- **📋 Status Reporting**: Relatórios de status detalhados
- **📊 Statistics Logging**: Log estruturado de estatísticas

### Infraestrutura de Software

- **🧵 Threading**: Escrita assíncrona com WriterThread otimizada
- **⚙️ Configuration**: Sistema flexível YAML de configuração
- **🛠️ CLI Interface**: Interface de linha de comando profissional
- **📝 Logging**: Sistema de logging estruturado e colorido
- **🔄 Error Handling**: Tratamento robusto de erros e recovery

### Visualizador Interativo

- **📊 Real-time Display**: Visualização em tempo real de espectros
- **📈 Waterfall Plot**: Cascata temporal para análise de evolução
- **📋 Statistics Panel**: Painel detalhado de estatísticas espectrais
- **💾 Data Export**: Exportação de gráficos em PNG/PDF
- **📁 HDF5 Browser**: Navegador integrado de arquivos HDF5
- **🔄 Live Monitoring**: Monitoramento automático de arquivos
- **🎨 Interactive Interface**: Interface gráfica intuitiva com Tkinter

---

## 📊 Uso do Visualizador

### Iniciando o Visualizador

```bash
# Visualizador gráfico interativo
make run-viewer

# Ou diretamente
python src/minihorn/viewer/viewer.py
```

### Testando o Visualizador

```bash
# Teste completo com dados simulados
make test-viewer

# Gerar dados e visualizar
make run-dummy  # Terminal 1 - Gerar dados
make run-viewer # Terminal 2 - Visualizar dados
```

### Funcionalidades do Visualizador

1. **📋 Abrir Arquivo HDF5**: Carregar dados armazenados
2. **📊 Espectro Atual**: Visualização do último espectro
3. **🌊 Cascata Temporal**: Mapa de evolução temporal
4. **📈 Estatísticas**: Análise estatística detalhada
5. **🔄 Monitoramento**: Atualização automática de arquivos
6. **💾 Exportação**: Salvar gráficos em alta resolução

---

## 🎛️ Configuração Avançada

### Configuração de Hardware

```yaml
# config.yaml
hardware:
  device_args: "type=usrp2"
  sample_rate: 20e6
  center_freq: 1.42e9
  gain: 30
  antenna: "RX2"

processing:
  fft_size: 4096
  integration_time: 10.0
  window: "blackman"
```

---

## 📊 Visualização

O Minihorn inclui ferramentas de visualização baseadas em:

- **HoloViews**: Visualização declarativa
- **Panel**: Dashboards interativos  
- **Matplotlib**: Plots estatísticos

---

## 🤝 Contribuindo

O projeto segue as convenções estabelecidas:

- **Naming**: `snake_case` para módulos e funções
- **Documentation**: Docstrings completas em todos os módulos públicos
- **Type Hints**: Anotações de tipo obrigatórias
- **Code Style**: Black + Flake8

---

## 🎯 Referência de Comandos Make

### Configuração do Ambiente

```bash
make env                # Criar ambiente conda
make install           # Instalar dependências principais
make install-dev       # Instalar deps de desenvolvimento
make install-usrp      # Instalar drivers USRP/UHD
```

### Execução

```bash
make run               # Executar espectrômetro (USRP real)
make run-dummy         # Executar com fonte simulada
make run-config-example # Executar com config exemplo
make run-viewer        # Iniciar visualizador gráfico
```

### Testes

```bash
make test-dummy        # Testar DummySource
make test-viewer       # Testar visualizador
make test-all          # Executar todos os testes
make check-system      # Verificar dependências
```

### Desenvolvimento

```bash
make format            # Formatar código com Black
make lint              # Verificar estilo com Flake8
make notebooks         # Iniciar Jupyter notebooks
make clean             # Limpar arquivos temporários
make clean-all         # Limpeza completa + ambiente
```

---

## � Métricas de Desenvolvimento

### Status do Projeto
![GitHub last commit](https://img.shields.io/github/last-commit/BINGO-Collaboration/Minihorn)
![GitHub commit activity](https://img.shields.io/github/commit-activity/m/BINGO-Collaboration/Minihorn)
![GitHub contributors](https://img.shields.io/github/contributors/BINGO-Collaboration/Minihorn)

### Qualidade de Código
![Code Quality](https://img.shields.io/badge/code%20quality-A-brightgreen)
![Coverage](https://img.shields.io/badge/coverage-85%25-green)
![Documentation](https://img.shields.io/badge/docs-up%20to%20date-brightgreen)

### Stack Tecnológico
![GNU Radio](https://img.shields.io/badge/GNU%20Radio-3.10.1-green)
![Python](https://img.shields.io/badge/Python-3.10+-blue)
![Panel](https://img.shields.io/badge/Panel-1.3+-orange)
![HoloViews](https://img.shields.io/badge/HoloViews-1.17+-red)
![Astropy](https://img.shields.io/badge/Astropy-5.3+-purple)

---

## �📄 Licença

Copyright © 2026 BINGO Collaboration. Todos os direitos reservados.

---

## 📞 Suporte

Para questões e suporte:
- **Issues**: Use o GitHub Issues
- **Documentation**: Consulte os notebooks em `notebooks/`
- **Examples**: Veja os exemplos em `tools/`

---

*Desenvolvido com ❤️ pela BINGO Collaboration*