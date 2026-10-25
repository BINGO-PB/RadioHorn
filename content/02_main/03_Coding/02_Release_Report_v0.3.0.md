---
subject: Engenharia de Software — Relatório de Release
topic: Minihorn v0.3.0
---

# Relatório de Release — Minihorn v0.3.0

**Data:** 25/10/2026 · **Versão:** `0.3.0` · **Tag:** `v0.3.0` · **Branch:** `LB_integration_rfstream`
**Ambiente:** Python 3.11–3.13 · `uv` · Linux (desenvolvimento), CI em `ubuntu-latest`

Este documento consolida o estado técnico do Minihorn para a release `0.3.0`:
qualidade de código, funcionalidades entregues, limitações conhecidas, análise
de segurança, desempenho/concorrência, próximos passos, roadmap e os modelos
UML/casos de uso do console científico.

---

## 1. Resumo executivo

O Minihorn é um espectrômetro de radioastronomia para a linha de 21 cm do HI,
com um console científico em Panel/HoloViews que controla o `rfstream`, grava
observações em SDHDF v4.0 (via `bingo_sdhdf`) e oferece calibração HOT/COLD,
baseline espectral, planejamento de apontamento e histórico de observações.

**Estado da release**

| Indicador | Valor |
|---|---|
| Código de produção | 7.335 linhas em `src/radioastro` (44 arquivos `.py`) |
| Código de teste | 1.574 linhas em `tests/` |
| Testes | **60 passando** (59 unitários + 1 de integração `fake://` → SDHDF) |
| Tempo da suíte | ~35 s (offline, sem hardware) |
| Cobertura | **64%** (1.158 de 3.236 statements sem cobertura) |
| `ruff check` | limpo |
| Empacotamento | wheel + sdist `0.3.0` validados com `twine check` |
| Dependências | travadas por `uv.lock`; irmãos `rfstream`/`bingo_sdhdf` em commits fixados |

**Riscos que merecem atenção antes de uso em produção**

1. **Desempenho no laço de eventos**: com espectros ruidosos de 4.096 canais, o
   cálculo de baseline (arPLS, executado duas vezes por atualização) leva
   ~0,39 s por *tick*; o `poll` roda a 5 Hz no mesmo laço que serve a interface.
2. **Exposição de rede**: o servidor sobe em `0.0.0.0:5006` sem autenticação.
3. **Estado compartilhado**: o `Template` é criado uma vez no import do módulo;
   todas as sessões do navegador compartilham o mesmo `ControlPanel` e a mesma
   aquisição.

Nenhum desses itens impede a operação em bancada (`fake://`), mas todos devem
entrar na `0.3.1` de *hardening*.

---

## 2. Resumo de features

### 2.1 Aquisição e controle

| Recurso | Descrição | Onde |
|---|---|---|
| Fontes RF | Detecção de simulação (`fake://`), USRP (`uhd://`) e RTL-SDR, com *refresh* manual | `adapters/rf_sources.py` |
| Plano de controle | `configure` / `start` / `stop` / `status` sobre `rfstream.ObservationService` | `adapters/rfstream_adapter.py` |
| Aquisição ao vivo | *Polling* a 5 Hz, drenagem de eventos e de espectros, publicação no `LiveDataHub` | `RFStreamController.poll` |
| Gravação incremental | Cada bloco é anexado ao SDHDF na chegada (sem bufferizar a sessão) | `adapters/sdhdf_adapter.py` |

### 2.2 Calibração e baseline

| Recurso | Descrição |
|---|---|
| Calibração por troca de posições | HOT/COLD → temperatura de antena (`Calibracao.calibrar`) |
| Calibração a partir de arquivos | Um HDF com blocos HOT e COLD ou dois arquivos separados |
| Medidas em dB | A T_A é convertida para dB no console (`linear_para_db`) |
| Baseline arPLS | Estimativa por mínimos quadrados penalizados (Baek et al., 2015) |
| Captura automática | Janela de 5 min mais quieta do histórico |
| Captura manual | Área visível do waterfall (*zoom/pan*, via `RangeXY`) |
| Subtração de baseline | Switch no console; baseline recalculada no domínio calibrado |
| Raw × calibrado | Switches independentes para espectro integrado e para o waterfall |

### 2.3 Visualização

| Recurso | Descrição |
|---|---|
| Waterfall | Imagem frequência × tempo (s), *tooltip* e exportação PNG |
| Espectro integrado | Banda e janela temporal selecionáveis, média ou mediana |
| Camadas do espectro | Métrica, suavizada (Savitzky–Golay), baseline contínua, mínimo e máximo |
| Escala adaptativa | `ylim` com 8% de folga sobre os dados finitos |
| Legenda | Rótulos por camada, posição superior direita |
| Planejamento | Polar Alt/Az 1:1, Mollweide RA/Dec com trajetória, mapa OSM do sítio |
| Histórico | Tabela paginada com filtros, metadados e recarga da observação |
| Dashboard | Aba implementada, porém **desabilitada** (`ENABLE_DASHBOARD = False`) |

### 2.4 Dados e operação

- Formato único **SDHDF v4.0**: `beam_0/band_0/astronomy_data/{data,time,frequency}`,
  `beam_0/metadata/band_parameters`, `metadata/primary_header`, `metadata/history`,
  `metadata/software_versions`.
- Sky e calibração no **mesmo HDF**, com reconstrução de blocos por modo a partir
  do histórico (`modo=` + `integrations=`).
- Retomada de arquivo interrompido (`resume`) e recusa de sobrescrita acidental.
- Importação de observação/configuração completa em TOML, com trava opcional dos
  parâmetros (somente o modo de observação permanece editável).
- Configuração persistida em `settings.toml` (tomllib/tomli-w), com
  `MINIHORN_SETTINGS` e `MINIHORN_PORT`/`MINIHORN_HOST`.

---

## 3. Arquitetura, UML e casos de uso

### 3.1 Visão de componentes

```mermaid
flowchart TB
    subgraph UI["Interfaces (Panel/HoloViews)"]
        CP["ControlPanel"]
        PT["PlanningTab"]
        SM["SkyMapViewer"]
        HP["HistoryPanel"]
        DB["Dashboard (desabilitado)"]
    end

    subgraph APP["Application"]
        CAL["calibration.py<br/>arPLS, Calibracao"]
        HUB["live_data.py<br/>LiveDataHub"]
        SYN["synthetic.py<br/>observações sintéticas"]
    end

    subgraph DOM["Domain"]
        MODELS["models e value objects"]
        PATHS["paths.py"]
    end

    subgraph INFRA["Infrastructure (adapters)"]
        RFS["RFStreamController"]
        SDH["SdhdfRecorder / SdhdfProvider"]
        SKY["SkyfieldAdapter"]
        SRC["rf_sources"]
    end

    subgraph EXT["Externos"]
        OBS["rfstream.ObservationService"]
        SDHPKG["bingo_sdhdf"]
        SKYPKG["skyfield / astropy"]
    end

    CP --> RFS
    CP --> HUB
    CP --> CAL
    CP --> SDH
    PT --> SKY
    SM --> SKY
    HP --> SDH
    DB --> HUB
    RFS --> OBS
    SDH --> SDHPKG
    SKY --> SKYPKG
    CAL --> MODELS
    HUB --> MODELS
    SDH --> PATHS
```

### 3.2 Classes principais

```mermaid
classDiagram
    class ControlPanel {
        +settings
        +controller
        +waterfall_data()
        +integrated_spectrum()
        +spectrum_stats(power)
        +calibracao_disponivel()
        +_push_integrated()
        +_push_waterfall()
        +_poll()
    }

    class RFStreamController {
        +config
        +connect()
        +configure()
        +start(recorder)
        +stop()
        +poll()
        +status()
    }

    class LiveDataHub {
        +subscribe(listener)
        +publish(snapshot)
        +last
    }

    class SpectrumSnapshot {
        +frequencies_mhz
        +power_db
        +timestamp
        +utc_start
        +status
    }

    class SdhdfRecorder {
        +open()
        +append(power, timestamps, frequencies_hz)
        +close(status)
        +rows_written
    }

    class SdhdfProvider {
        +metadados(path)
        +carregar_lazy(path)
        +carregar(path)
        +validar(path)
    }

    class Calibracao {
        +frequencies_mhz
        +hot_db
        +cold_db
        +calibrar(power_db)
    }

    ControlPanel --> RFStreamController
    ControlPanel --> LiveDataHub
    ControlPanel --> Calibracao
    ControlPanel --> SdhdfRecorder
    RFStreamController --> LiveDataHub
    RFStreamController --> SdhdfRecorder
    LiveDataHub --> SpectrumSnapshot
```

### 3.3 Sequência — iniciar, adquirir e parar

```mermaid
sequenceDiagram
    actor U as Operador
    participant CP as ControlPanel
    participant C as RFStreamController
    participant S as ObservationService
    participant R as SdhdfRecorder
    participant H as LiveDataHub
    participant V as Gráficos

    U->>CP: Iniciar Observação
    CP->>C: configure(center, rate, gain, fft, integration)
    CP->>R: open() (novo ou resume)
    CP->>C: start(recorder)
    C->>S: start()
    loop a cada 200 ms (5 Hz)
        CP->>C: poll()
        C->>S: drena events/spectra
        C->>R: append(power, timestamps, frequencies)
        C->>H: publish(SpectrumSnapshot)
        H->>CP: _on_snapshot()
        CP->>V: _push_waterfall() + _push_integrated()
    end
    U->>CP: Parar Observação
    CP->>C: poll() + stop()
    C->>R: close(status="closed")
    R-->>CP: UTC_END + integrations
```

### 3.4 Estados da observação

```mermaid
stateDiagram-v2
    [*] --> Desconectado
    Desconectado --> Conectado: Verificar Conexão
    Conectado --> Configurado: configure()
    Configurado --> Gravando: start()
    Gravando --> Gravando: poll() a 5 Hz
    Gravando --> Encerrado: stop() / erro
    Encerrado --> Configurado: nova observação
    Encerrado --> [*]: arquivo fechado (UTC_END)
```

### 3.5 Casos de uso

```mermaid
flowchart LR
    OP([Operador])
    AN([Analista])

    OP --> UC1(["UC1 Verificar conexão"])
    OP --> UC2(["UC2 Configurar e iniciar aquisição"])
    OP --> UC3(["UC3 Carregar observação/configuração TOML"])
    OP --> UC4(["UC4 Gravar HOT/COLD e SKY no mesmo HDF"])
    OP --> UC5(["UC5 Carregar calibração e alternar raw/calibrado"])
    OP --> UC6(["UC6 Capturar baseline (auto/manual)"])
    OP --> UC7(["UC7 Planejar apontamento e visibilidade"])
    OP --> UC8(["UC8 Exportar gráficos em PNG"])
    AN --> UC9(["UC9 Consultar e filtrar histórico"])
    AN --> UC10(["UC10 Validar metadados de uma observação"])
```

| Caso de uso | Caminho principal | Cobertura de teste |
|---|---|---|
| UC1 | `_on_checar` → `RFStreamController.connect` | `test_controlpanel` |
| UC2 | `_on_iniciar`/`_on_parar` → `configure/start/stop` | `test_controlpanel`, `test_rfstream_integration` |
| UC3 | `FileInput` → `_on_load_observation` → `_apply_loaded_settings` | `test_controlpanel` |
| UC4 | `_arquivo_da_observacao` + `resume=True` | `test_calibration::test_mesmo_hdf_recebe_calibracao_e_astronomy` |
| UC5 | `_on_carregar_calibracao` → `_push_integrated`/`_push_waterfall` | `test_calibration`, `test_controlpanel` |
| UC6 | `_on_capturar_baseline_auto/manual` | `test_calibration`, `test_controlpanel` |
| UC7 | `PlanningTab` + `SkyfieldAdapter` | `test_planning`, `test_skymap` |
| UC8 | `default_tools=["save", "reset"]` | validação manual |
| UC9 | `HistoryPanel` + `SdhdfProvider` | `test_history` |
| UC10 | `SdhdfProvider.metadados` + `validar` | `test_sdhdf` |

---

## 4. Qualidade de código

### 4.1 Métricas

| Métrica | Resultado | Comentário |
|---|---|---|
| `ruff check src/radioastro tests` | **limpo** | Gate do CI |
| `ruff format --check` | **22 arquivos** divergentes | Formatação não é gate do CI |
| `mypy src/radioastro` | **197 erros em 22 arquivos** | `controlpanel.py` (35) e `planning_tab.py` (33) concentram |
| Testes | 60 (59 unit + 1 integração) | 1 teste marcado `integration`, 0 `hardware` |
| Cobertura total | 64% | Núcleo científico e UI majoritariamente cobertos |
| Avisos em teste | ~1.100 | `Widget.name`/`button_type` depreciados no Panel 2.0 |

### 4.2 Cobertura por área

| Módulo | Cobertura |
|---|---|
| `application/live_data.py` | 100% |
| `application/synthetic.py` | 98% |
| `application/calibration.py` | 91% |
| `infrastructure/adapters/rfstream_adapter.py` | 90% |
| `interfaces/viewer/historypanel.py` | 90% |
| `interfaces/viewer/skymap_viewer.py` | 95% |
| `infrastructure/adapters/sdhdf_adapter.py` | 85% |
| `interfaces/viewer/planning_tab.py` | 83% |
| `interfaces/viewer/controlpanel.py` | 80% |
| `interfaces/viewer/dashboard.py` | 81% |
| `domain/shared/value_objects/time_range.py` | 52% |
| `domain/shared/value_objects/observatory.py` | 47% |
| `domain/*/models.py`, `waterfall_processor.py` | **0%** |
| `adapters/gnuradio_adapter.py`, `adapters/spectrometer/*` | **0%** |

### 4.3 Pontos fortes

- Separação de camadas coerente: a UI não importa `h5py`/`rfstream` fora dos
  adaptadores e o domínio não depende de Panel/HoloViews.
- Testes offline determinísticos (`fake://`, IERS desabilitado, observação
  sintética com verdade conhecida).
- Gravação incremental e `close()` sempre com `UTC_END`/`OBSERVATION_STATUS`.
- Uso de `axiswise` e dimensões exclusivas evita o compartilhamento indevido de
  escalas do HoloViews.
- Toolchain reprodutível (`uv.lock`, irmãos em commits fixados, CI em 3 versões
  de Python).

### 4.4 Dívida técnica

1. **`mypy` não é gate**: a convenção do `CONTRIBUTING.md` pede tipos em funções
   públicas, mas há 197 erros. O `pre-commit` roda `mypy`, porém o job do CI usa
   `continue-on-error: true` e os hooks não estão instalados no repositório.
2. **Duplicação de ferramentas**: `ruff` convive com `black`/`isort`/`flake8` no
   `pre-commit`, com configurações e alvos diferentes (`py38` no black vs `py311`
   no meu/ruff).
3. **Código legado não exercitado**: `adapters/spectrometer/*`,
   `gnuradio_adapter.py`, `domain/*/models.py` e `src/legacy` não participam do
   caminho principal, mas continuam no pacote (o lint de `src/legacy` é excluído).
4. **Dashboard duplicado**: `dashboard.py` reimplementa parte da visualização do
   `ControlPanel` e está desabilitado; manter os dois aumenta o custo de mudança.
5. **Metadados fixos na gravação**: polarização `XX`, 1 polarização, 1 bin e
   `OBSERVATION_TYPE="TRACK"` são constantes em `_build_metadata`; a unidade de
   `CHANNEL_WIDTH` (kHz) precisa ser confrontada com o esquema `bingo_sdhdf`.
6. **Versão do software gravada no SDHDF** era literal `0.2.0`; corrigida nesta
   release para `radioastro.__version__` (com teste de regressão).

---

## 5. Eficiência, thread safety, memória e CPU

### 5.1 Modelo de concorrência

| Contexto | Quem executa | Observações |
|---|---|---|
| Laço de eventos do Panel/Tornado | Handlers de widget, `_poll` (200 ms) e renderização dos `DynamicMap` | Todo o processamento de snapshot roda aqui |
| Thread de trabalho do `rfstream` | `ObservationService`/`RFClient` | Comandos retornam `Future`; espectros chegam por fila limitada |
| Threads do Dask | Leitura *lazy* de HDF no histórico | `da.from_array(..., lock=True)` serializa o acesso ao HDF5 |
| `LiveDataHub` | Qualquer thread que publique | `RLock` protege a lista; *listeners* são chamados fora do lock |

**Garantias existentes**: `RFStreamController._lock` protege a criação do
serviço; o hub é seguro para múltiplos assinantes; o recorder é *single-writer*
por construção (um por observação).

**Lacunas de sincronização**

- `RFStreamController._recorder` e `_publish` não são protegidos: um `stop()`
  concorrente pode fechar o recorder enquanto `poll()` ainda grava.
- `SdhdfRecorder` não tem lock próprio; a segurança depende de um único produtor.
- `ControlPanel` é compartilhado por todas as sessões: `_history`, `_waterfall`,
  `_baseline` e o controlador são estado global do processo.
- O processamento pesado ocorre no laço de eventos; um cliente lento bloqueia
  todos os demais e atrasa os *ticks*.

### 5.2 Medições (Python 3.13, 4.096 canais, 1 núcleo)

| Operação | Tempo | Contexto |
|---|---|---|
| `arpls_baseline` — espectro suave (convergência rápida) | **6–8 ms** | 2–3 iterações |
| `arpls_baseline` — espectro ruidoso (40 iterações) | **~211 ms** | Caso realista de céu |
| `_push_integrated` (ruído, 300 ou 4.000 linhas) | **~390 ms** | Inclui **duas** chamadas de arPLS |
| `suavizar_savitzky` (janela 31, ordem 3) | **~1,1 ms** | Uma por render |
| Calibração do waterfall (100 × 4.096) | **~54 ms** | Switch raw → calibrado |
| `np.roll` do waterfall | **~1,6 MB copiados/tick** | 5 Hz → ~8 MB/s de alocação |

**Orçamento**: o `poll` roda a cada 200 ms. Com dados ruidosos, um único
`_push_integrated` consome ~390 ms — quase o dobro do período — e o trabalho se
acumula no laço de eventos. Efeitos práticos: interface travada, atraso entre
aquisição e tela e risco de *backlog* na fila do `rfstream`.

**Causas principais**

1. `arpls_baseline` é chamada em `_push_integrated` e novamente dentro de
   `spectrum_stats` (duas soluções esparsas por atualização).
2. O arPLS faz até 40 soluções de sistema esparso de 4.096 canais; em ruído o
   critério de parada não é atingido.
3. Recalcular baseline a cada *frame* é desnecessário: ela varia lentamente.

### 5.3 Memória

| Estrutura | Dimensionamento | Pior caso |
|---|---|---|
| `_history` | 4.000 espectros × `fft_bins` × `float32` | **65,5 MB** com 4.096 canais; **131 MB** com 8.192 (TOML) |
| `_waterfall` | 100 × `fft_bins` × `float32` | 1,6 MB (4.096) / 3,3 MB (8.192) |
| Janela de integração | linhas da janela × canais | ~0,8 MB (10 s a 5 Hz) a ~4,9 MB (60 s) |
| Waterfall calibrado | mesma forma do waterfall | +1,6 MB por atualização (temporário) |
| Leitura de histórico | Dask + chunks | limitada pelo Datashader |
| sdist | efeméride `de421.bsp` | ~16 MB |

### 5.4 Recomendações de desempenho

1. **Calcular a baseline uma vez** e passar o resultado para
   `spectrum_stats` (ganho imediato de ~50%).
2. **Desacoplar/limitar o arPLS**: recalcular a cada N segundos ou quando a
   banda mudar; reduzir `max_iter` para 10–15 ou ajustar `lam`.
3. **Downsample do arPLS**: estimar em ~512 canais e interpolar (ganho de ~8×
   com perda desprezível em baseline suave).
4. **Mover o processamento para fora do laço de eventos** (`pn.state.execute`
   ou thread dedicada + fila com descarte de quadros antigos).
5. **Ring buffer** em vez de `np.roll` no waterfall, evitando 1,6 MB/tick.
6. **Cache da calibração do waterfall** por versão da matriz, não por *frame*.

---

## 6. Vulnerabilidades e superfície de ataque

| ID | Severidade | Descrição | Evidência | Mitigação recomendada |
|---|---|---|---|---|
| V1 | **Alta** | Servidor escuta em todas as interfaces sem autenticação | `app.py`: `address=os.environ.get("MINIHORN_HOST", "0.0.0.0")`; `pn.serve` sem OAuth | Padrão `127.0.0.1`, proxy reverso com TLS/OIDC, firewall de bancada |
| V2 | **Alta** | Sessões compartilham controlador, histórico e aquisição | `app = create_app()` no import; um único `ControlPanel` | Fábrica por sessão (`pn.serve(create_app)`) ou `pn.state.cache` por `curdoc` |
| V3 | Média | Upload TOML sem limite de tamanho nem validação de esquema | `FileInput(accept=".toml")` + `tomllib.loads` | Limitar tamanho, validar chaves/tipos, rejeitar valores absurdos |
| V4 | Média | Possível XSS em painéis Markdown alimentados por nomes de arquivo/exceções | `calib_pane`, `baseline_pane`, `historypanel` interpolam strings | Escapar HTML (`html.escape`) ou desabilitar HTML nos `Markdown` panes |
| V5 | Baixa | Sanitização incompleta do prefixo do arquivo | `prefix.strip().strip("/")` preserva `..`/`\` | `Path(prefix).name` + lista de caracteres permitidos |
| V6 | Baixa | Leitura de HDFs arbitrários do diretório de observações | `_provider().carregar/metadados` em *globs* | Validar com `SdhdfProvider.validar` antes de abrir; diretório com permissões restritas |
| V7 | Média | Dependências publicadas apenas com limite inferior | `pyproject.toml` (`numpy>=1.26`, `panel>=1.4`, …) | Instalar a partir do `uv.lock`/wheel testado; revisar Dependabot |
| V8 | Média | Sem TLS/autenticação de transporte | `pn.serve` HTTP puro | Proxy reverso (Caddy/Nginx) na estação |
| V9 | Baixa | Dados de observação sem verificação de integridade | SDHDF não assinado | Hash/checksum no catálogo + backup |
| V10 | Informativa | Sem execução dinâmica de código no backend | nenhum `eval`/`exec`/`pickle`; `subprocess` com lista fixa (`uhd_find_devices`) | Manter política |

**Observações**

- Não há segredos no repositório; o único token é `PYPI_API_TOKEN` (GitHub
  Actions secret), usado no job de publicação.
- `tomllib` é seguro por construção (sem execução de código).
- O `sdist` inclui a efeméride de 16 MB, o que é um custo de distribuição, não
  uma vulnerabilidade.
- A superfície de ataque cresce com o uso remoto: o console foi desenhado para
  bancada/estação local, onde V1/V2 são aceitáveis; fora disso, exigem correção.

---

## 7. Não implementado e limitações conhecidas

### 7.1 Funcionalidades

- **Dashboard em tempo real desabilitado** (`ENABLE_DASHBOARD = False`); o
  fluxo vivo está no Controle SDR.
- **Uma polarização / um bin**: a interface exibe e grava `XX`, 1 polarização e
  1 bin; o pipeline não trata Stokes nem *binning*.
- **Apontamento não persistido**: o planejamento calcula Alt/Az e RA/Dec, mas
  esses valores não são gravados em `metadata/beam_parameters`.
- **RFI flagging não implementado**: há mitigação pela mediana temporal, mas não
  há detecção MAD/flag por canal.
- **Temperaturas de calibração fixas** (`T_hot = 300 K`, `T_cold = 10 K`) sem
  edição na UI.
- **Baseline não persistida**: a baseline capturada não é gravada no HDF nem
  reaproveitada entre sessões.
- **Modo `WARM`** existe no seletor, mas não tem processamento/calibração
  específicos.
- **Gestão de observações** limitada a listar/carregar; não há remoção,
  renomeação ou catálogo.
- **Sem hardware no CI**: apenas `fake://` é exercitado; `uhd://`/RTL-SDR
  dependem de teste manual.

### 7.2 Técnicas

- `mypy` com 197 erros e `ruff format` com 22 arquivos pendentes.
- Hooks de `pre-commit` não instalados; CI tolera falha (`continue-on-error`).
- `src/legacy` fora do lint; módulos de espectrômetro/GNU Radio sem testes.
- Avisos de depreciação do Panel 2.0 (`Widget.name`, `button_type`).
- Estado global compartilhado entre sessões e processamento no laço de eventos
  (ver §5).
- Metadados de polarização/bin fixos e unidade de `CHANNEL_WIDTH` a confirmar.
- Sem migração automática de arquivos gerados por versões anteriores do layout
  HDF5 (o formato antigo `Beam_0/Band_0` não é lido).

---

## 8. Próximos passos e issues sugeridas

| ID | Prioridade | Título | Critério de aceite |
|---|---|---|---|
| I1 | **P1** | Calcular arPLS uma vez por atualização | `_push_integrated` < 200 ms com 4.096 canais ruidosos |
| I2 | **P1** | Isolar sessões e autenticar o acesso | `create_app` por sessão; bind padrão `127.0.0.1`; doc de proxy/TLS |
| I3 | **P1** | Tirar o processamento pesado do laço de eventos | `poll` não bloqueia; UI responsiva com 5 Hz |
| I4 | P2 | `mypy` como gate do CI | 0 erros em `src/radioastro` |
| I5 | P2 | Unificar formatação (`ruff format`) e remover `black`/`isort`/`flake8` | `ruff format --check` limpo; pre-commit instalado |
| I6 | P2 | Persistir apontamento (Alt/Az, RA/Dec, FWHM) no SDHDF | Campos preenchidos em `metadata/beam_parameters` |
| I7 | P2 | Suporte a múltiplas polarizações e bins | Dimensões `(time, pol, channel, bin)` na UI e na gravação |
| I8 | P2 | Limitar upload e sanitizar texto exibido | TOML ≤ 1 MB; HTML escapado nos Markdown panes |
| I9 | P3 | RFI flagging (MAD) e máscara por canal | Relatório de flags no histórico e flag persistida |
| I10 | P3 | Baseline/calibração persistidas | Baseline gravada em `metadata` e recarregável |
| I11 | P3 | Reabilitar/reavaliar o Dashboard | Aba ativa com o mesmo hub e testes |
| I12 | P3 | Cobertura dos módulos legados ou remoção | ≥ 70% global ou código legado removido |
| I13 | P3 | *Smoke test* com USRP/RTL no CI noturno | Job opcional com hardware ou `rfstream` simulado |
| I14 | P3 | Revisar unidades de `CHANNEL_WIDTH` | Alinhamento documentado com `bingo_sdhdf` |

---

## 9. Roadmap para release

| Versão | Tema | Escopo | Critério de saída |
|---|---|---|---|
| **0.3.0** | Console integrado (atual) | rfstream + SDHDF v4.0, calibração HOT/COLD, baseline, planejamento, histórico | 60 testes, build/twine OK, tag `v0.3.0` |
| **0.3.1** | *Hardening* de bancada | I1–I3, I8, padrão `127.0.0.1`, documentação de proxy | UI responsiva a 5 Hz; checklist de segurança V1–V4 fechado |
| **0.4.0** | Ciência | I6, I7, I9, I10, calibração configurável | Apontamento e flags no SDHDF; multi-pol validado com dados reais |
| **0.5.0** | Operação | I11, I12, catálogo de observações, agendamento | Dashboard ativo; cobertura ≥ 70%; `mypy` limpo |
| **1.0.0** | Estabilidade | API de dados congelada, migração de formato, testes com hardware | 2 campanhas observacionais sem regressão; changelog de compatibilidade |

### 9.1 Checklist da release 0.3.0

- [x] Versão `0.3.0` em `pyproject.toml`, `radioastro.__version__` e `uv.lock`
- [x] `CHANGELOG.md` e categorias em `.github/release.yml`
- [x] Processo documentado em `CONTRIBUTING.md`
- [x] `ruff check` limpo e 60 testes passando
- [x] `uv build` + `twine check` (wheel e sdist)
- [x] Tag anotada `v0.3.0`
- [ ] Push do branch e da tag
- [ ] Publicação da GitHub Release (dispara o job `build` → PyPI)
- [ ] *Smoke test* em bancada com hardware real
- [ ] Smoke test do wheel em ambiente limpo

---

## 10. Anexos

### 10.1 Como reproduzir as medições

```bash
uv run pytest -q --cov=radioastro --cov-report=term
uv run ruff check src/radioastro tests
uv run ruff format --check src/radioastro tests
uv run mypy src/radioastro
uv run --with twine twine check dist/minihorn-0.3.0*
```

O *benchmark* de CPU pode ser reproduzido com um espectro sintético ruidoso de
4.096 canais, chamando `arpls_baseline` e `ControlPanel._push_integrated` em
laço (ver §5.2).

### 10.2 Layout de dados SDHDF

```
beam_0/band_0/astronomy_data/{data,time,frequency,flags,weights}
beam_0/band_0/calibrator_data/{data,time,frequency,flags,weights}
beam_0/metadata/band_parameters
beam_0/metadata/calibrator_band_parameters
metadata/primary_header          # UTC_START, CALIBRATION_MODE, OBSERVER, status
metadata/history                 # modo=... integrations=... (blocos por modo)
metadata/software_versions       # SOFTWARE_VERSION = versão do Minihorn
configuration/*                  # controle, instrumento, receptor, telescópio
```

### 10.3 Referências

- SDHDF v4.0 / `bingo_sdhdf` — esquema e *writers*.
- `rfstream` — plano de controle e serviço de observação.
- Baek et al. (2015), *Baseline correction using asymmetrically reweighted
  penalized least squares* (arPLS).
- Savitzky & Golay (1964) — suavização por mínimos quadrados.
- Panel/HoloViews/Bokeh — documentação de *periodic callbacks* e `DynamicMap`.
