# Minihorn 📡

**Espectrômetro de radioastronomia baseado em rfstream, com console científico em Panel/HoloViews e dados em SDHDF v4.0.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![uv](https://img.shields.io/badge/managed%20by-uv-261230.svg)](https://docs.astral.sh/uv/)
[![BINGO Collaboration](https://img.shields.io/badge/BINGO-Collaboration-purple.svg)](http://www.bingotelescope.org/)

[![CI](https://github.com/BINGO-PB/RadioHorn/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/BINGO-PB/RadioHorn/actions/workflows/ci-cd.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)

---

## O que o Minihorn é

O Minihorn reúne três camadas com contratos explícitos:

```
Interface (Panel/HoloViews)
        │  configuração, start/stop, espectros
        ▼
RFStreamController ── rfstream.ObservationService ── RFClient (fake | uhd:// | host)
        │                                    │
        │  snapshots xarray                  └─ plano de controle: configure/start/stop/status
        ▼
SdhdfRecorder ── bingo_sdhdf ── arquivo .hdf (SDHDF v4.0 / variante BINGO)
```

- **Aquisição e DSP** são do [`rfstream`](https://github.com/BINGO-PB/rfstream):
  protocolo CU8 sobre UDP, `fake://` para bancada, `uhd://` para USRP e host
  remoto com `rfstreamd`.
- **Formato de dados** é o [`bingo_sdhdf`](https://github.com/BINGO-PB/bingo_sdhdf):
  gravação incremental em `beam_0/band_0/astronomy_data/{data,time,frequency}`,
  com `metadata/primary_header`, `history` e `software_versions`.
- **Interface científica** é deste repositório: seis abas (Planejamento,
  Controle SDR, Tempo Real — hoje desabilitada, Mapa Celeste, Observações e
  Console de diagnóstico/logs).

Não existe mais um mock próprio nem um segundo formato HDF5: tudo o que a
interface exibe ou grava vem do mesmo pipeline.

## Instalação (uv workspace)

O Minihorn usa `uv` e espera os dois repositórios irmãos:

```
RADIOHORN_PROJECT/
├── RadioHorn/       # este repositório
├── rfstream/       # BINGO-PB/rfstream (commit fixado no scripts/bootstrap.sh)
└── bingo_sdhdf/    # BINGO-PB/bingo_sdhdf (commit fixado no scripts/bootstrap.sh)
```

O caminho mais curto:

```bash
git clone https://github.com/BINGO-PB/RadioHorn.git
cd RadioHorn
./scripts/bootstrap.sh        # clona os irmãos e roda `uv sync`
```

Manualmente:

```bash
git clone https://github.com/BINGO-PB/rfstream ../rfstream
git clone https://github.com/BINGO-PB/bingo_sdhdf ../bingo_sdhdf
uv sync
```

`uv.lock` é o artefato de reprodutibilidade; `requirements.txt` e `setup.cfg`
foram removidos na migração. O `environment.yml` permanece apenas para quem
precisa de GNU Radio/UHD via conda.

### Extras opcionais

```bash
uv sync --extra uhd     # pyuhd (só há wheel no PyPI para Windows)
uv sync --extra zmq     # legado ZMQ (não usado pelo caminho principal)
uv sync --group docs    # Sphinx/Myst
```

No Linux os bindings do UHD vêm do próprio build do UHD, não do PyPI. Depois de
`uv sync`, ligue-os no ambiente:

```bash
../rfstream/scripts/link_pyuhd.sh        # ou: ../rfstream/scripts/link_pyuhd.sh .venv
```

Sem isso o alvo `uhd://` e a enumeração por `pyuhd` não funcionam; a descoberta
cai para o CLI `uhd_find_devices`, que precisa estar no `PATH`.

## Uso

```bash
uv run radioastro-viewer
# http://localhost:5006
```

Para encerrar o console que está rodando (em outro terminal):

```bash
uv run radioastro-stop           # encerra o serviço em execução
uv run radioastro-stop --status  # só informa se há serviço no ar
uv run radioastro-viewer --stop  # atalho equivalente
```

O PID fica em `data/run/viewer.pid` (ou em `MINIHORN_PID_FILE`), então parar o
serviço não depende de caçar o processo na mão.

Equivalente via Panel (útil em desenvolvimento):

```bash
uv run panel serve src/radioastro/interfaces/viewer/app.py --port 5006 --show
```

### Fonte de RF

Em `settings.toml`:

```toml
[rfstream]
target = "fake://"        # bancada
# target = "uhd://192.168.10.50"
# target = "raspberry.local"   # host com rfstreamd
publish_hz = 5.0
history_rows = 300
```

O painel **Controle SDR** permite trocar o `target` em tempo de execução e
mostra o estado do plano de controle (centro, taxa, ganho, amostras, pacotes
perdidos). O arquivo só é criado ao iniciar a observação e é finalizado com
`UTC_END`/`OBSERVATION_STATUS` ao parar.

### Descoberta de hardware

A varredura é do `rfstream` (`rfstream.discovery`), não da interface: o console
só traduz o resultado em rótulos. O `rfstream` varre as sub-redes de
`[discovery] subnets`, pergunta ao UHD pelos USRPs e, para os hosts que aceitam
SSH, confirma com as credenciais indicadas se há um RTL-SDR plugado ou o
`rfstreamd` instalado.

```toml
[discovery]
subnets = ["192.168.10.0/24"]   # vazio = sub-rede das interfaces locais
timeout = 1.0                   # por host, em segundos
username = "uirapuru"
key_path = "~/.ssh/id_ed25519"
# password = ""                 # prefira MINIHORN_SSH_PASSWORD no ambiente
```

A senha nunca deve ser versionada: use `export MINIHORN_SSH_PASSWORD=...`, que
tem precedência sobre o arquivo. A varredura roda em segundo plano ao abrir o
console e no botão de atualizar da aba **Controle SDR**; sem hardware novo, a
simulação continua disponível. Detalhes do contrato em
`rfstream/docs/HARDWARE.md` (seção *Find the hardware*).

## Dados e Skyfield

- Observações: `data/observations/*.hdf` (relativo à raiz do projeto;
  configurável por `MINIHORN_OBSERVATIONS_DIR` ou `[output].directory`).
- Efemérides: `data/skyfield/de421.bsp` (configurável por
  `MINIHORN_SKYFIELD_DIR` / `MINIHORN_SKYFIELD_EPHEMERIS`).
- Configuração: `settings.toml` na raiz do repositório
  (`MINIHORN_SETTINGS` para outro caminho).

## Desenvolvimento

```bash
uv sync
uv run ruff check src/radioastro tests
uv run pytest
```

A suíte roda offline: o Astropy usa a tabela IERS embarcada
(`tests/conftest.py`) e o Skyfield usa a efeméride local.

## Estrutura

```
src/radioastro/
├── application/              # hub de dados ao vivo
├── domain/                   # modelos e value objects (Pydantic v2/Astropy)
├── infrastructure/adapters/  # rfstream, SDHDF, Skyfield, GNU Radio (opcional)
└── interfaces/viewer/        # console Panel (5 abas) e design system
tests/                        # unitários + integração fake -> SDHDF
data/skyfield/                # efeméride de421.bsp
scripts/bootstrap.sh          # workspace uv (Minihorn + rfstream + bingo_sdhdf)
```

## Pendências conhecidas

- Calibração física (`SKY/COLD/WARM/HOT`) ainda é apenas metadado no SDHDF.
- O caminho GNU Radio/UHD nativo deste repositório não é usado pela interface;
  a aquisição oficial é a do `rfstream`.
- Validação com dados reais de campo e catálogo de produtos ainda não fazem
  parte deste branch.

## Licença

MIT — veja [LICENSE](LICENSE).

*Desenvolvido pela BINGO Collaboration.*
