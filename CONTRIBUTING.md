# Contributing to Minihorn

Obrigado pelo interesse em contribuir para o Minihorn! Este guia orienta como contribuir efetivamente para o projeto.

## Como Contribuir

### 1. Configuração do Ambiente de Desenvolvimento

```bash
# Clone o repositório
git clone https://github.com/bingo-project/minihorn.git
cd minihorn

# Crie um ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/macOS
# ou
venv\Scripts\activate     # Windows

# Instale em modo de desenvolvimento
pip install -e .[dev]

# Configure pre-commit hooks
pre-commit install
```

### 2. Estrutura do Projeto

```
minihorn/
├── src/minihorn/           # Código fonte principal
│   ├── spectrometer/       # Módulos do espectrômetro
│   └── viewer/            # Interface de visualização
├── tests/                 # Testes automatizados
├── docs/                  # Documentação
├── notebooks/             # Jupyter notebooks
└── tools/                 # Utilitários auxiliares
```

### 3. Convenções de Código

- **Estilo**: Use `snake_case` para funções, variáveis e arquivos
- **Formatação**: Black (configurado para linha de 88 caracteres)
- **Imports**: isort para organização automática
- **Linting**: flake8 para verificação de qualidade
- **Tipo**: mypy para verificação de tipos

### 4. Fluxo de Desenvolvimento

1. **Crie uma Issue** descrevendo a mudança ou problema
2. **Fork o repositório** e crie uma branch:
   ```bash
   git checkout -b feature/nova-funcionalidade
   # ou
   git checkout -b fix/correcao-bug
   ```

3. **Implemente suas mudanças**:
   - Escreva código seguindo as convenções
   - Adicione tests para novas funcionalidades
   - Update documentação se necessário

4. **Execute os testes localmente**:
   ```bash
   # Testes
   pytest tests/ -v
   
   # Quality checks
   black src/ tests/
   isort src/ tests/
   flake8 src/ tests/
   mypy src/
   
   # Pre-commit (roda tudo)
   pre-commit run --all-files
   ```

5. **Commit suas mudanças**:
   ```bash
   git add .
   git commit -m "feat: adiciona nova funcionalidade X"
   ```

6. **Push e crie Pull Request**:
   ```bash
   git push origin feature/nova-funcionalidade
   ```

### 5. Tipos de Commit

Use conventional commits:

- `feat:` Nova funcionalidade
- `fix:` Correção de bug
- `docs:` Apenas mudanças em documentação  
- `test:` Adiciona ou corrige testes
- `refactor:` Mudanças de código sem alterar funcionalidade
- `perf:` Melhorias de performance
- `ci:` Mudanças na CI/CD
- `deps:` Atualizações de dependências

### 6. Testes

#### Estrutura de Testes

```python
# tests/test_module.py
import pytest
from minihorn.spectrometer import Spectrometer

def test_spectrometer_initialization():
    """Test spectrometer basic initialization."""
    spec = Spectrometer()
    assert spec is not None

@pytest.mark.integration
def test_hdf5_writing():
    """Integration test for HDF5 data writing."""
    # Test implementation
    pass

@pytest.mark.hardware
def test_rtlsdr_connection():
    """Hardware test requiring RTL-SDR device."""
    # Test implementation  
    pass
```

#### Executando Testes

```bash
# Todos os testes
pytest

# Apenas testes unitários
pytest -m "not integration and not hardware"

# Com cobertura
pytest --cov=minihorn --cov-report=html

# Testes específicos
pytest tests/test_spectrometer.py::test_initialization
```

### 7. Documentação

- Use docstrings Google-style para todas as funções públicas
- Mantenha README.md atualizado
- Adicione exemplos nos notebooks/ quando relevante
- Documente mudanças no CHANGELOG.md

#### Exemplo de Docstring

```python
def process_spectrum(data: np.ndarray, sample_rate: float) -> np.ndarray:
    """
    Process raw spectrum data applying calibration and filtering.
    
    Args:
        data: Raw spectrum data array
        sample_rate: Sampling rate in Hz
        
    Returns:
        Processed spectrum array with same shape as input
        
    Raises:
        ValueError: If sample_rate is not positive
        
    Example:
        >>> data = np.random.randn(1024)
        >>> processed = process_spectrum(data, 2.4e6)
        >>> len(processed) == len(data)
        True
    """
```

### 8. Contexto de Radioastronomia

Ao contribuir, considere:

- **Precisão científica**: Verifique algoritmos contra referências
- **Performance em tempo real**: Otimize para operação contínua
- **Compatibilidade de hardware**: Teste com diferentes dispositivos
- **Formato de dados**: Mantenha compatibilidade HDF5
- **Calibração**: Documente procedimentos de calibração

### 9. Hardware de Teste

Se possível, teste mudanças com:

- RTL-SDR (driver rtl_sdr)
- USRP B200/B210 (driver UHD)
- GNU Radio >= 3.8
- Diferentes sistemas operacionais

### 10. Review Process

1. **Automated checks**: CI deve passar em todas as plataformas
2. **Code review**: Pelo menos um maintainer deve aprovar
3. **Testing**: Mudanças significativas precisam de teste em hardware
4. **Documentation**: Novidades devem estar documentadas

### 11. Questões e Suporte

- **Issues**: Use templates apropriados para bugs/features
- **Discussões**: Use GitHub Discussions para questões gerais
- **Contato**: BINGO Collaboration <bingo@example.com>

### 12. Código de Conduta

Seguimos o [Contributor Covenant](https://www.contributor-covenant.org/). 
Seja respeitoso e construtivo em todas as interações.

### 13. Licença

Ao contribuir, você concorda que suas contribuições serão licenciadas 
sob a mesma licença do projeto.

---

Obrigado por contribuir para o Minihorn! 🛰️📡

*Desenvolvido pela BINGO Collaboration - 2026*