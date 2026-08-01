# Minihorn 📡

**Espectrômetro de Radioastronomia baseado em GNU Radio e Painel Interativo Científico**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![GNU Radio](https://img.shields.io/badge/GNU%20Radio-3.10+-green.svg)](https://www.gnuradio.org/)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![BINGO Collaboration](https://img.shields.io/badge/BINGO-Collaboration-purple.svg)](http://www.bingotelescope.org/)

---

## 📖 Sobre o Projeto

O **Minihorn** é um espectrômetro de radioastronomia desenvolvido para observações astronômicas utilizando dispositivos USRP (Universal Software Radio Peripheral) e o framework GNU Radio, acompanhado por um console interativo científico moderno para controle de parâmetros e análise espectral.

### 🎯 Características Principais

- **Scientific Viewer (Frontend)**: Console tático/científico interativo construído com Panel e HoloViews (Obsidian/Âmbar theme).
- **USRP Integration**: Interface de controle de frequência central, ganho e taxa de amostragem.
- **HDF5 Storage**: Estruturação de metadados espectrais para gravação científica em HDF5.
- **Skyfield Integration**: Cálculo de efemérides e apontamento astronômico.
- **CLI Command**: `radioastro-viewer` para inicialização direta da interface.

---

## 🛠️ Instalação

### Pré-requisitos

- Python 3.8+
- GNU Radio 3.10+ *(Requerido para integração com hardware USRP)*

### Instalação em Desenvolvimento

```bash
# Clone o repositório
git clone https://github.com/barosil/Minihorn.git
cd Minihorn

# Criar ambiente virtual
python3 -m venv .venv
source .venv/bin/activate

# Instalar dependências e pacote em modo editável
pip install -e .
```

---

## 🚀 Uso Rápido (Interface Gráfica)

Para rodar a interface web interativa do **Minihorn**:

```bash
# Opção 1: Via comando CLI instalado
radioastro-viewer

# Opção 2: Via módulo Panel diretamente
PYTHONPATH=src python3 -m panel serve src/radioastro/interfaces/viewer/app.py --port 5006 --show
```

Acesse o console no navegador em `http://localhost:5006/app`.

---

## 📁 Estrutura do Projeto

```
Minihorn/
├── src/
│   └── radioastro/                 # Pacote Python principal
│       ├── domain/                 # Entidades e modelos de domínio
│       ├── application/            # Casos de uso e orquestração
│       ├── infrastructure/         # Adaptadores USRP, HDF5 e ZMQ
│       └── interfaces/
│           └── viewer/             # Interface Científica (Panel + HoloViews)
├── tests/                          # Suíte de testes unitários e de integração
├── pyproject.toml                  # Configuração padrão de build e empacotamento
├── requirements.txt                # Dependências OS-agnósticas
├── MANIFEST.in                     # Inclusão de assets não-Python (HTML/CSS)
└── LICENSE                         # Licença MIT
```

---

## 🚧 Status dos Componentes Backend (TO BE IMPLEMENTED)

Algumas funcionalidades do backend continuam em desenvolvimento ativo pela equipe de infraestrutura:

- ⏳ **Integração nativa de hardware USRP UHD via C++/PyBind** `(TO BE IMPLEMENTED)`
- ⏳ **Pipeline de Calibração ARPLS em tempo real no DSP** `(TO BE IMPLEMENTED)`
- ⏳ **Reconexão automática contra falhas físicas de hardware** `(TO BE IMPLEMENTED)`

---

## 🤝 Contribuindo

Consulte o arquivo [CONTRIBUTING.md](CONTRIBUTING.md) para diretrizes sobre estilo de código, testes e convenções do repositório.

---

## 📄 Licença

Este projeto é licenciado sob os termos da [Licença MIT](LICENSE).

*Desenvolvido com ❤️ pela BINGO Collaboration*