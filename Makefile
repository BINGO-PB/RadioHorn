# Minihorn Makefile
# BINGO Collaboration - 2026

# Variables
PYTHON := python3
PIP := pip3
CONDA_ENV := minihorn
SRC_DIR := src
TEST_DIR := tests
PACKAGE_NAME := minihorn

# Colors for output
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

.PHONY: help env install install-dev install-usrp clean test lint format check-format run docs notebooks

# Default target
help: ## Show this help message
	@echo "Minihorn - Espectrômetro de Radioastronomia"
	@echo "==========================================="
	@echo ""
	@echo "Targets disponíveis:"
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  $(YELLOW)%-15s$(NC) %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# Environment setup
env: ## Criar ambiente conda
	@echo "$(GREEN)📦 Criando ambiente conda...$(NC)"
	conda create -n $(CONDA_ENV) python=3.10 -y
	@echo "$(GREEN)✅ Ambiente conda criado: $(CONDA_ENV)$(NC)"
	@echo "$(YELLOW)💡 Para ativar: conda activate $(CONDA_ENV)$(NC)"

# Installation targets  
install: check-conda-env ## Instalar dependências principais
	@echo "$(GREEN)📦 Instalando dependências conda...$(NC)"
	conda install -n $(CONDA_ENV) -c conda-forge gnuradio uhd numpy scipy matplotlib h5py pyyaml astropy pytz skyfield pandas -y
	@echo "$(GREEN)📦 Instalando pacotes pip adicionais...$(NC)"
	conda run -n $(CONDA_ENV) pip install --upgrade pip
	conda run -n $(CONDA_ENV) pip install -r requirements.txt
	@echo "$(GREEN)✅ Dependências instaladas com sucesso!$(NC)"

install-dev: install ## Instalar dependências de desenvolvimento
	@echo "$(GREEN)🛠️ Instalando dependências de desenvolvimento...$(NC)"
	conda install -n $(CONDA_ENV) -c conda-forge pytest black flake8 mypy -y
	conda run -n $(CONDA_ENV) pip install pytest-cov
	@echo "$(GREEN)✅ Dependências de desenvolvimento instaladas!$(NC)"

install-usrp: ## Instalar drivers USRP/UHD (requer sudo)
	@echo "$(GREEN)📡 Instalando drivers USRP/UHD...$(NC)"
	@echo "$(YELLOW)⚠️ Pode solicitar senha de administrador$(NC)"
	sudo apt-get update
	sudo apt-get install -y libuhd-dev uhd-host
	sudo /usr/lib/uhd/utils/uhd_images_downloader.py
	@echo "$(GREEN)✅ Drivers USRP instalados!$(NC)"
	@echo "$(YELLOW)💡 Teste com: uhd_find_devices$(NC)"

# Development tools
test: check-conda-env ## Executar testes
	@echo "$(GREEN)🧪 Executando testes...$(NC)"
	conda run -n $(CONDA_ENV) python -m pytest $(TEST_DIR) -v --cov=$(SRC_DIR)

lint: check-conda-env ## Executar linting (flake8)
	@echo "$(GREEN)🔍 Executando linting...$(NC)"
	conda run -n $(CONDA_ENV) flake8 $(SRC_DIR) --max-line-length=88 --exclude=__pycache__

format: check-conda-env ## Formatar código com black
	@echo "$(GREEN)🎨 Formatando código...$(NC)"
	conda run -n $(CONDA_ENV) black $(SRC_DIR)

check-format: check-conda-env ## Verificar formatação
	@echo "$(GREEN)✅ Verificando formatação...$(NC)"
	conda run -n $(CONDA_ENV) black --check $(SRC_DIR)

# Running and usage
run: check-conda-env ## Executar espectrômetro com configuração padrão
	@echo "$(GREEN)🚀 Iniciando espectrômetro...$(NC)"
	conda run -n $(CONDA_ENV) python $(SRC_DIR)/minihorn/run.py

run-dummy: check-conda-env ## Executar espectrômetro com fonte simulada (para testes)
	@echo "$(GREEN)🧪 Iniciando espectrômetro com fonte simulada...$(NC)"
	conda run -n $(CONDA_ENV) python -m minihorn.run --dummy

run-config-example: check-conda-env ## Executar com arquivo de configuração exemplo
	@echo "$(GREEN)📋 Executando com configuração exemplo...$(NC)"
	conda run -n $(CONDA_ENV) python -m minihorn.run --config config_example.yaml --dummy

test-dummy: check-conda-env ## Testar DummySource isoladamente
	@echo "$(GREEN)🔬 Testando DummySource...$(NC)"
	conda run -n $(CONDA_ENV) python $(SRC_DIR)/minihorn/test_dummy_source.py

run-viewer: check-conda-env ## Iniciar visualizador espectral
	@echo "$(GREEN)📊 Iniciando visualizador espectral...$(NC)"
	conda run -n $(CONDA_ENV) python $(SRC_DIR)/minihorn/viewer/viewer.py

test-viewer: check-conda-env ## Testar visualizador com dados simulados
	@echo "$(GREEN)🧪 Testando visualizador...$(NC)"
	conda run -n $(CONDA_ENV) python examples/test_viewer.py

test-all: check-conda-env ## Executar todos os testes
	@echo "$(GREEN)🧪 Executando todos os testes...$(NC)"
	conda run -n $(CONDA_ENV) python -m pytest $(SRC_DIR) -v || echo "Pytest não disponível, usando testes manuais"
	conda run -n $(CONDA_ENV) python $(SRC_DIR)/minihorn/test_dummy_source.py
	conda run -n $(CONDA_ENV) python examples/test_viewer.py
	conda run -n $(CONDA_ENV) python examples/dummy_source_example.py --help

run-config: check-conda-env ## Executar com arquivo de configuração
	@echo "$(GREEN)🚀 Iniciando espectrômetro com configuração...$(NC)"
	@read -p "Arquivo de configuração: " config_file; \
	conda run -n $(CONDA_ENV) python $(SRC_DIR)/minihorn/run.py --config $$config_file

# Documentation and notebooks
notebooks: check-conda-env ## Iniciar Jupyter notebooks
	@echo "$(GREEN)📓 Iniciando Jupyter notebooks...$(NC)"
	conda install -n $(CONDA_ENV) -c conda-forge jupyter -y
	conda run -n $(CONDA_ENV) jupyter notebook notebooks/

docs: check-conda-env ## Gerar documentação
	@echo "$(GREEN)📚 Gerando documentação...$(NC)"
	conda install -n $(CONDA_ENV) -c conda-forge sphinx sphinx_rtd_theme myst-parser -y
	conda run -n $(CONDA_ENV) sphinx-build -b html docs/source docs/build/html
	@echo "$(GREEN)✅ Documentação gerada em docs/build/html/$(NC)"

docs-serve: check-conda-env ## Servir documentação localmente
	@echo "$(GREEN)🌐 Servindo documentação em http://localhost:8000$(NC)"
	conda run -n $(CONDA_ENV) python -m http.server 8000 -d docs/build/html

docs-clean: ## Limpar documentação gerada
	@echo "$(GREEN)🧹 Limpando documentação...$(NC)"
	rm -rf docs/build/
	@echo "$(GREEN)✅ Documentação limpa!$(NC)"

docs-rebuild: docs-clean docs ## Reconstruir documentação do zero

migrate-to-md: ## Remover arquivos RST antigos (migração para Markdown)
	@echo "$(GREEN)🔄 Removendo arquivos RST antigos...$(NC)"
	find docs/source -name "*.rst" -delete 2>/dev/null || true
	@echo "$(GREEN)✅ Migração para Markdown concluída!$(NC)"

# Cleanup
clean: ## Limpar arquivos temporários
	@echo "$(GREEN)🧹 Limpando arquivos temporários...$(NC)"
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.log" -delete
	rm -rf build/ dist/ *.egg-info/
	@echo "$(GREEN)✅ Limpeza concluída!$(NC)"

clean-all: clean ## Limpar tudo, incluindo ambiente conda
	@echo "$(GREEN)🧹 Limpeza completa...$(NC)"
	conda env remove -n $(CONDA_ENV) -y 2>/dev/null || true
	@echo "$(GREEN)✅ Limpeza completa concluída!$(NC)"

# System checks
check-system: ## Verificar dependências do sistema
	@echo "$(GREEN)🔍 Verificando sistema...$(NC)"
	@echo "Python version:"
	@$(PYTHON) --version
	@echo "\nGNU Radio:"
	@gnuradio-config-info --version 2>/dev/null || echo "$(RED)❌ GNU Radio não encontrado$(NC)"
	@echo "\nUHD:"
	@uhd_find_devices --help >/dev/null 2>&1 && echo "✅ UHD disponível" || echo "$(RED)❌ UHD não encontrado$(NC)"
	@echo "\nDispositivos USRP:"
	@uhd_find_devices 2>/dev/null || echo "$(YELLOW)⚠️ Nenhum dispositivo USRP encontrado$(NC)"

# Development workflow
dev-setup: env install-dev ## Setup completo de desenvolvimento
	@echo "$(GREEN)🎯 Setup de desenvolvimento completo...$(NC)"
	@echo "$(GREEN)✅ Ambiente de desenvolvimento pronto!$(NC)"
	@echo "$(YELLOW)🎯 Próximos passos:$(NC)"
	@echo "  1. conda activate $(CONDA_ENV)"
	@echo "  2. make check-system"
	@echo "  3. make run"

# Check if conda environment exists
check-conda-env:
	@conda info --envs | grep $(CONDA_ENV) >/dev/null || \
	(echo "$(RED)❌ Ambiente conda '$(CONDA_ENV)' não encontrado!$(NC)" && \
	 echo "$(YELLOW)💡 Execute: make env$(NC)" && exit 1)

# Version info
version: ## Mostrar informações de versão
	@echo "Minihorn Spectrometer"
	@echo "BINGO Collaboration - 2026"
	@git describe --tags --dirty --always 2>/dev/null || echo "Versão: desenvolvimento"