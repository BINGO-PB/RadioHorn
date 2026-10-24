# Contribuindo com o Minihorn

## Ambiente

O projeto usa **uv**. Não instale com `pip -e .`: o ambiente depende dos
repositórios irmãos `rfstream` e `bingo_sdhdf`.

```bash
cd Minihorn
./scripts/bootstrap.sh
# ou, se os irmãos já existem:
uv sync
```

Requisitos: Python 3.11–3.13 e `uv >= 0.9`.

## Comandos

```bash
uv run radioastro-viewer        # console em http://localhost:5006
uv run pytest                   # suíte completa
uv run pytest -m "not integration and not hardware"
uv run pytest --cov=radioastro --cov-report=html
uv run ruff check src/radioastro tests
uv run ruff format src/radioastro tests
uv run pre-commit run --all-files
```

## Convenções

- `snake_case` para funções, variáveis e arquivos.
- `ruff` para lint e formatação (linha 100); `black`/`isort` continuam no
  pre-commit para compatibilidade.
- Tipos em todas as funções públicas (`mypy`, Python 3.11).
- O domínio não importa `panel`, `holoviews` nem `rfstream`; essas dependências
  ficam nos adaptadores e na interface.
- Dados científicos passam por `SdhdfRecorder`/`SdhdfProvider`; não crie um
  segundo layout HDF5.
- Toda observação deve terminar com `UTC_END` e `OBSERVATION_STATUS` (o
  `SdhdfRecorder.close()` faz isso; use `status="aborted"` em falha).

## Fluxo

1. Crie uma issue descrevendo a mudança.
2. Branch a partir de `main` (ou do branch de integração corrente):
   `git checkout -b feat/minha-mudanca`.
3. Implemente com testes (unitário para domínio; `@pytest.mark.integration`
   para o caminho `fake://` → SDHDF).
4. Rode `uv run ruff check` e `uv run pytest`.
5. Commit em Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`,
   `test:`, `chore:`).
6. Abra o PR usando o template em `.github/`.

## Atualizando os irmãos

Os commits de `rfstream` e `bingo_sdhdf` estão fixados em
`scripts/bootstrap.sh` e no workflow de CI. Para subir de versão:

```bash
./scripts/bootstrap.sh --update
# ajuste o commit em scripts/bootstrap.sh e .github/workflows/ci-cd.yml
uv lock
uv run pytest
```

## Licença

Ao contribuir você concorda com a licença MIT deste repositório. `rfstream` é
MIT e `bingo_sdhdf` é BSD-3-Clause; mudanças neles devem ser feitas nos
respectivos repositórios.
