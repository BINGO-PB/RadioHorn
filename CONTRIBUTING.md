# Contributing to Minihorn

Obrigado pelo interesse em contribuir para o Minihorn! Este guia orienta como contribuir efetivamente para o projeto.

## Como Contribuir

### 1. Configuração do Ambiente de Desenvolvimento

```bash
# Clone o repositório
git clone https://github.com/barosil/Minihorn.git
cd Minihorn

# Crie um ambiente virtual
python3 -m venv .venv
source .venv/bin/activate  # Linux/macOS
# ou
.venv\Scripts\activate     # Windows

# Instale em modo de desenvolvimento com dependências completas
pip install -e .[dev]

# Configure os pre-commit hooks
pre-commit install
```

### 2. Estrutura do Projeto

```
Minihorn/
├── src/radioastro/         # Código fonte principal
│   ├── domain/             # Entidades e modelos de domínio
│   ├── application/        # Orquestração e casos de uso
│   ├── infrastructure/     # Adaptadores de hardware (USRP), HDF5 e ZMQ
│   └── interfaces/         # Visualizador científico (Panel + HoloViews)
├── tests/                  # Suíte de testes automatizados
├── notebooks/              # Jupyter notebooks para análise e prototipação
├── pyproject.toml          # Configuração de build e dependências
├── requirements.txt        # Dependências OS-agnósticas
└── MANIFEST.in             # Manifesto de empacotamento
```

### 3. Convenções de Código

- **Estilo**: Use `snake_case` para funções, variáveis e arquivos
- **Formatação**: Black (configurado para linha de 88 caracteres)
- **Imports**: `isort` para organização automática de imports
- **Linting**: `flake8` para verificação de qualidade de código
- **Tipagem**: `mypy` para verificação de tipos estáticos

### 4. Fluxo de Desenvolvimento

1. **Crie uma Issue** descrevendo a mudança ou problema
2. **Fork / Branch** e crie uma branch de trabalho:
   ```bash
   git checkout -b feature/nova-funcionalidade
   # ou
   git checkout -b fix/correcao-bug
   ```

3. **Implemente suas mudanças**:
   - Escreva código seguindo as convenções
   - Adicione testes automatizados em `tests/` para novas funcionalidades
   - Atualize a documentação se necessário

4. **Execute as verificações de qualidade localmente**:
   ```bash
   # Executar suíte de testes
   pytest tests/ -v
   
   # Formatação e linting
   black src/ tests/
   isort src/ tests/
   flake8 src/ tests/
   mypy src/
   
   # Verificação completa com pre-commit
   pre-commit run --all-files
   ```

5. **Commit das mudanças**:
   ```bash
   git add .
   git commit -m "feat: adiciona nova funcionalidade X"
   ```

6. **Push e Pull Request**:
   ```bash
   git push origin feature/nova-funcionalidade
   ```

### 5. Tipos de Commit

Utilize a convenção de **Conventional Commits**:

- `feat:` Nova funcionalidade
- `fix:` Correção de bug
- `docs:` Mudanças apenas na documentação
- `test:` Adição ou correção de testes
- `refactor:` Refatoração sem alterar comportamento externo
- `perf:` Melhorias de performance
- `ci:` Mudanças na integração contínua (CI/CD)
- `deps:` Atualizações de dependências
- `chore:` Tarefas de manutenção ou configuração

### 6. Executando os Testes

```bash
# Todos os testes
pytest

# Apenas testes unitários
pytest -m "not integration and not hardware"

# Com cobertura de código
pytest --cov=radioastro --cov-report=html

# Teste específico
pytest tests/test_planning.py
```

### 7. Documentação

- Use docstrings legíveis em todas as funções e classes públicas
- Mantenha o `README.md` atualizado com novos parâmetros ou comandos
- Documente novas APIs ou modificações em arquitetura

### 8. Licença e Direitos

Ao contribuir para o Minihorn, você concorda que suas contribuições serão licenciadas sob a mesma [Licença MIT](LICENSE) do repositório.

---

*Desenvolvido pela BINGO Collaboration - 2026*