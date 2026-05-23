# Minihorn Spectrometer Documentation

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)

**Espectrômetro de Radioastronomia baseado em GNU Radio**

O **Minihorn** é um espectrômetro de radioastronomia desenvolvido para observações 
astronômicas usando dispositivos USRP (Universal Software Radio Peripheral) e o 
framework GNU Radio. O sistema realiza aquisição, processamento e armazenamento 
de dados espectrais em tempo real.

## Características Principais

* **Real-time Processing**: Processamento de sinais em tempo real usando GNU Radio
* **USRP Integration**: Suporte completo para dispositivos USRP  
* **HDF5 Storage**: Armazenamento eficiente de dados em formato HDF5
* **FFT-based Spectrometer**: Análise espectral baseada em FFT com integração configurável
* **Python API**: Interface Python para controle e configuração
* **Interactive Viewer**: Visualizador gráfico interativo para análise de dados espectrais  
* **Dummy Source**: Fonte simulada para testes e desenvolvimento sem hardware

## Início Rápido

```bash
# Instalar o Minihorn
git clone <repository-url>
cd Minihorn
make env
make install

# Executar com fonte simulada
make run-dummy

# Visualizar dados
make run-viewer
```

## Índice da Documentação

### Guia do Usuário

```{toctree}
:maxdepth: 2
:caption: Guia do Usuário

user_guide/installation
user_guide/quickstart  
user_guide/configuration
user_guide/usage
user_guide/visualization
```

### API Reference

```{toctree}
:maxdepth: 2
:caption: API Reference

api/minihorn
api/spectrometer
api/viewer
api/dummy_source
api/hdf5_writer
api/monitor
```

### Desenvolvimento

```{toctree}
:maxdepth: 2
:caption: Desenvolvimento

dev_guide/architecture
dev_guide/contributing
dev_guide/testing
dev_guide/examples
```

### Extras

```{toctree}
:maxdepth: 1  
:caption: Extras

changelog
license
glossary
```

## Informações do Projeto

* **Versão**: |version|
* **Autor**: BINGO Collaboration
* **Licença**: MIT License
* **Repositório**: [GitHub](https://github.com/BINGO-Collaboration/Minihorn)
* **Documentação**: [Read the Docs](https://minihorn.readthedocs.io/)

## Índices e Tabelas

* {ref}`genindex`
* {ref}`modindex`
* {ref}`search`