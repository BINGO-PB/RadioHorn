# Minihorn Makefile (Modularizado)
# BINGO Collaboration - 2026

# Variables
PYTHON := python3
CONDA_ENV := minihorn
TOOLS_DIR := tools

# Colors for output
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

.PHONY: help env install install-dev clean test lint format check quality run docs

# Default target
help: ## Show this help message
	@echo "Minihorn - Espectrômetro de Radioastronomia"
	@echo "==========================================="
	@echo ""
	@echo "Targets disponíveis:"
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  $(YELLOW)%-15s$(NC) %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# Environment and installation (delegated to tools)
env: ## Criar ambiente conda
	@echo "$(GREEN)📦 Configurando ambiente...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/setup_dev_environment.py --env-name $(CONDA_ENV)

install: ## Instalação completa
	@echo "$(GREEN)📦 Instalação completa...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/setup_dev_environment.py --env-name $(CONDA_ENV)

install-dev: install ## Instalar dependências de desenvolvimento
	@echo "$(GREEN)🛠️ Dependências de desenvolvimento já incluídas$(NC)"

install-package: ## Instalar pacote em modo desenvolvimento
	@echo "$(GREEN)📦 Instalando Minihorn em modo desenvolvimento...$(NC)"
	pip install -e .[dev]

# Code quality (delegated to tools)
test: ## Executar testes
	@echo "$(GREEN)🧪 Executando testes...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/code_quality_check.py --env-name $(CONDA_ENV) --format-only --no-tests
	@conda run -n $(CONDA_ENV) pytest tests/ -v

lint: ## Executar linting
	@echo "$(GREEN)🔍 Executando linting...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/code_quality_check.py --env-name $(CONDA_ENV) --lint-only

format: ## Formatar código
	@echo "$(GREEN)🎨 Formatando código...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/code_quality_check.py --env-name $(CONDA_ENV) --fix

check: ## Verificar formatação
	@echo "$(GREEN)✅ Verificando formatação...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/code_quality_check.py --env-name $(CONDA_ENV) --format-only

quality: ## Verificar qualidade completa
	@echo "$(GREEN)🏆 Verificando qualidade completa...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/code_quality_check.py --env-name $(CONDA_ENV)

# System checks (delegated to tools)
check-system: ## Verificar dependências do sistema
	@echo "$(GREEN)🔍 Verificando sistema...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/system_check.py --env-name $(CONDA_ENV)

check-system-basic: ## Verificação básica do sistema
	@echo "$(GREEN)🔍 Verificação básica do sistema...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/system_check.py --basic

check-hardware: ## Verificar hardware (USRP/UHD)
	@echo "$(GREEN)📡 Verificando hardware...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/system_check.py --env-name $(CONDA_ENV) --hardware

# Running
run: ## Executar espectrômetro
	@echo "$(GREEN)🚀 Iniciando espectrômetro...$(NC)"
	conda run -n $(CONDA_ENV) minihorn-run

run-dummy: ## Executar com fonte simulada
	@echo "$(GREEN)🧪 Iniciando com fonte simulada...$(NC)"
	conda run -n $(CONDA_ENV) minihorn-run --dummy

run-viewer: ## Iniciar visualizador
	@echo "$(GREEN)📊 Iniciando visualizador...$(NC)"
	conda run -n $(CONDA_ENV) minihorn-viewer

# Documentation
docs: ## Gerar documentação
	@echo "$(GREEN)📚 Gerando documentação...$(NC)"
	conda install -n $(CONDA_ENV) -c conda-forge sphinx sphinx_rtd_theme myst-parser -y
	conda run -n $(CONDA_ENV) sphinx-build -b html docs/source docs/build/html

docs-serve: ## Servir documentação
	@echo "$(GREEN)🌐 Servindo documentação em http://localhost:8000$(NC)"
	conda run -n $(CONDA_ENV) python -m http.server 8000 -d docs/build/html

# Testing
test-cli: ## Testar comandos CLI
	@echo "$(GREEN)🧪 Testando comandos CLI...$(NC)"
	conda run -n $(CONDA_ENV) minihorn-run --help
	@echo "\n$(GREEN)Testando viewer CLI...$(NC)"
	conda run -n $(CONDA_ENV) minihorn-viewer --help || echo "$(YELLOW)⚠️ Viewer é GUI$(NC)"

test-dummy: ## Testar fonte simulada
	@echo "$(GREEN)🧪 Testando fonte simulada...$(NC)"
	conda run -n $(CONDA_ENV) python -m minihorn.test_dummy_source

# Cleanup
clean: ## Limpar arquivos temporários
	@echo "$(GREEN)🧹 Limpando arquivos temporários...$(NC)"
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	rm -rf build/ dist/ *.egg-info/ .pytest_cache/

clean-all: clean ## Limpeza completa
	@echo "$(GREEN)🧹 Limpeza completa...$(NC)"
	conda env remove -n $(CONDA_ENV) -y 2>/dev/null || true

# Development workflow
dev-setup: env ## Setup completo de desenvolvimento
	@echo "$(GREEN)🎯 Setup de desenvolvimento completo...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/system_check.py --env-name $(CONDA_ENV)
	@echo "$(GREEN)✅ Ambiente pronto!$(NC)"
	@echo "$(YELLOW)💡 Próximos passos:$(NC)"
	@echo "  1. conda activate $(CONDA_ENV)"
	@echo "  2. make run-dummy"

# Build and distribution
build: ## Construir pacote
	@echo "$(GREEN)🔨 Construindo pacote...$(NC)"
	python -m build

# Version and info
version: ## Mostrar informações de versão
	@echo "Minihorn Spectrometer"
	@echo "BINGO Collaboration - 2026"
	@git describe --tags --dirty --always 2>/dev/null || echo "Versão: desenvolvimento"

# Tools maintenance
tools-test: ## Testar scripts de tools
	@echo "$(GREEN)🔧 Testando scripts de tools...$(NC)"
	@$(PYTHON) $(TOOLS_DIR)/system_check.py --basic
	@echo "$(GREEN)✅ Scripts de tools OK$(NC)"

# Convenience aliases
install-usrp: ## Instalar drivers USRP (Ubuntu/Debian)
	@echo "$(GREEN)📡 Instalando drivers USRP...$(NC)"
	sudo apt-get update
	sudo apt-get install -y libuhd-dev uhd-host
	sudo /usr/lib/uhd/utils/uhd_images_downloader.py
	@echo "$(GREEN)✅ Drivers USRP instalados!$(NC)"

# Legacy compatibility targets (redirect to new system)
dev-full: dev-setup ## Alias para dev-setup
quality-full: quality ## Alias para quality