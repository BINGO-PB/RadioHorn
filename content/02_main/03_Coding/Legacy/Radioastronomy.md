# Análise do Código Legado `radiotelescope`

> **Diretório:** `src/legacy/radiotelescope/`  
> **Arquitetura-alvo (radiohorn):** `src/radioastro/` (DDD + Hexagonal)

---

## 1. Caso de Uso End-2-End Típico

### Cadeia de chamadas a partir de `controller/main.py`

O sistema é um **orquestrador distribuído de observações radioastronômicas**, que coordena múltiplos hosts (máquinas), devices (Callisto, USRP, CalibrationUnit), pipelines GNU Radio e um banco de dados PostgreSQL.

Abaixo, a sequência completa de um ciclo de inicialização + observação típica:

#### Fase 1 — Inicialização do `Worker`

**`main.Worker.__init__(config_file=None)`**
1. **Localiza o arquivo de configuração** via `Folder.find_file()` — busca recursiva no `repo_path` por um arquivo JSON/YAML com as configs do telescópio.
2. **Carrega `MainConfig`** — modelo Pydantic que contém:
   - `HostsConf` — lista de hosts remotos/locais com protocolos, devices, credenciais
   - `Logger` — config de logging (STREAM, FILE, TCP, ROTATE)
   - `Watchers` — observadores de diretório para sincronização de arquivos
   - `DB_credentials` — credenciais do PostgreSQL
   - `ScienceGoals` — objetivos científicos da observação
   - `Softwares` — lista de softwares para versionamento
3. **Inicializa o Logger** — se configurado para `localhost`, cria um `Logger` customizado com saída em JSON (via `pythonjsonlogger`) e múltiplos handlers.
4. **Logger principal** — obtém `logging.getLogger(__name__)` com formato texto simples como fallback.

#### Fase 2 — Descoberta de Hosts e Devices

**`Worker.run()` → `Worker.initialize_hosts()`**
1. Identifica o **localhost** — percorre `HostsConf`, verifica se algum IP da máquina local corresponde via `_is_local_machine()` (compara IPs das interfaces de rede).
2. **Lista de remotos** — todos os `HostConf` que não são o localhost.
3. Cria um **`HostEngine(localhostConf)`** — coleta informações detalhadas do host local:
   - Sistema operacional, CPU, memória RAM, disco, interfaces de rede, usuário/grupos
   - Usa `platform`, `psutil` para leitura dos dados
   - Armazena em `HostInfo` (SQLModel, tabela `hosts`)

**`Worker.check_remotes()`**
1. Para cada host remoto, verifica **alcançabilidade** via `_reachable_hosts()` (testa se o IP está na mesma LAN) e **online** via `_online_hosts()` (tenta conexão TCP nas portas especificadas).
2. Filtra `self.remotes` para incluir apenas hosts online.

**`Worker.find_devices()`**
1. Itera sobre **todos os hosts** (local + remotos)
2. Para cada device declarado no `HostConf.Devices`, chama **`DeviceFactory.create_device(device, host)`**:
   - `DeviceFactory` identifica o tipo (`DeviceEnum`: CALLISTO, USRP, CAL_UNIT)
   - Instancia o handler correspondente: `Callisto`, `Usrp`, ou `CalibrationUnit`
   - Cada handler herda de `DeviceHandler(ABC)` com métodos abstratos `test_connection()`, `start()`, `stop()`

#### Fase 3 — Inicialização do Runner e Database

**`Worker._initialize_runner()`**
1. Cria um **`Runner(self.config)`** — o executor central com:
   - `ThreadPoolExecutor(max_threads=5)` — para tarefas CALLABLE
   - `ProcessPoolExecutor(max_processes=2)` — para tarefas CONCURRENT_PROCESS
   - `Scheduler(self)` — agendador baseado em `sched.scheduler` com eventos temporais
   - Suporte a SSH (`SSHRunner`), subprocessos assíncronos (`SubprocessRunner`), corrotinas, daemons

**`Worker._start_database()`**
1. Tenta conectar ao PostgreSQL via `Database.create_engine()` (SQLAlchemy + psycopg2)
2. Se falha, cria uma **Task do tipo `DATABASE`** e submete ao Runner para executar `docker-compose up -d`

#### Fase 4 — Observação Científica (via `gr_runner.py`)

**Fluxo alternativo — execução direta de `flowRunners/gr_runner.py`**:
1. **`set_jobs(n_repeat=5)`** — gera uma lista de jobs com:
   - Bandas de frequência: ex. `[1150, 1300]` MHz e `[1410, 1430]` MHz
   - `sample_rate=25`, `fraction=0.8` → calcula sub-bandas via `set_bands()`
   - Modos de calibração: `COLD`, `WARM`, `HOT`, `SKY` (mapeados para comandos `Tcold`, `Twarm`, `Thot`, `Tsky`)
   - Duração por modo: 600s (calibração) ou 2h (céu)
2. **`grHandler(filename).init()`** — carrega o flow graph GNU Radio:
   - Lê o arquivo `.py` do flow graph
   - Cria arquivo temporário, faz lint com ruff
   - Importa dinamicamente via `importlib`
   - Identifica a classe principal do flow
3. **`TCPSerialClient(("192.168.10.20", 8770))`** — conecta à unidade de calibração via TCP → ponte serial
4. **`GRRunner(flow=Flow, tcp_queue=client.queue)`** — runner dedicado que:
   - Processa jobs em fila (`queue.Queue`)
   - Para cada job: envia comando de modo para a CalibrationUnit (`set_cal_mode`), instancia o flow GNU Radio com os parâmetros da banda/frequência/duration, executa por `duration` segundos, para e espera.
5. **GNU Radio Flow** — o flow graph processa o sinal do rádio (USRP ou Callisto), integra no tempo, salva em HDF5.

#### Fase 5 — Alternativa: Agendamento via ObservationFactory

**`ObservationFactory` (em `obsRunner.py`)**:
1. Lê `ScienceGoals` de JSON, DataFrame ou lista → converte para `goals_df`
2. `set_bands()` — expande faixas de frequência em sub-bandas individuais
3. `set_delays()` — insere tarefas de reconfiguração entre observações
4. `_set_schedule()` — calcula timeline: agrupa por beam, ordena por frequência, distribui durações
5. Submete **system tasks** ao `Runner.scheduler` com dependências temporais

---

## 2. Conexões entre Módulos — Diagrama UML

```mermaid
flowchart TB
    subgraph Config["Configuração"]
        CFG["config.json"] --> MainConfig
        MainConfig -->|HostsConf| HostConf
        MainConfig -->|Watchers| FileObserver
        MainConfig -->|ScienceGoals| ScienceGoals
    end

    subgraph Entry["Entry Points"]
        MAIN["controller/main.py (Worker)"]
        GR["flowRunners/gr_runner.py (main())"]
    end

    subgraph Host["Host Management"]
        HostEngine
        host_utils["utils/utils.py (online/reachable)"]
    end

    subgraph Runners["Runners & Scheduler"]
        Runner -->|ThreadPool| CALLABLE
        Runner -->|ProcessPool| CONCURRENT_PROC
        Runner --> SSHRunner
        Runner --> SubprocessRunner
        Runner --> Scheduler
        Scheduler -->|sched.scheduler| tasks
    end

    subgraph Devices["Device Handlers"]
        DeviceHandler -->|abstract| Callisto
        DeviceHandler -->|abstract| CalibrationUnit
        DeviceHandler -->|abstract| Usrp
        DeviceFactory --> DeviceHandler
    end

    subgraph Services["Network Services"]
        TCPSerialClient
        SSHClient["asyncRemoteClient"]
        SerialServer["aSerialServer"]
        TCPServer["aTCPServer"]
    end

    subgraph FlowGraph["GNU Radio"]
        grHandler -->|load/import| Flow
        grHandler -->|lint| ruff
        GRRunner -->|instancia| Flow
        GRRunner -->|comandos| TCPSerialClient
    end

    subgraph Storage["Persistence"]
        DB["Database/engine.py"]
        HDF5["HDF5Handler"]
        DB -->|SQLModel| PostgreSQL
        HDF5 -->|h5py| HDF5_File[(HDF5)]
    end

    subgraph ObsFactory["Observation Factory"]
        ObservationFactory -->|read_goals| ScienceGoals
        ObservationFactory -->|set_bands| bands_df
        ObservationFactory -->|set_delays| schedule
        ObservationFactory -->|submit| Runner
    end

    subgraph Utils["Utilities"]
        Folder["fileHandler/Folder"]
        Watchers["watchers/WatchFile"]
    end

    MAIN --> Runner
    MAIN --> HostEngine
    MAIN --> DeviceFactory
    MAIN --> DB
    MAIN --> Folder
    HostEngine --> host_utils
    DeviceFactory --> Devices
    Callisto --> SSHClient
    CalibrationUnit --> TCPSerialClient
    GR --> grHandler
    GR --> GRRunner
    GR --> TCPSerialClient
    SSHRunner --> SSHClient
    SubprocessRunner -->|asyncio| subprocess
    ObsFactory --> Runner
    ObsFactory --> ScienceGoals
    Watchers --> Runner
    Folder -->|path| all_components
```

### Diagrama de Sequência — Ciclo Completo

```mermaid
sequenceDiagram
    participant User
    participant Worker as Worker (main.py)
    participant HostEng as HostEngine
    participant DevFact as DeviceFactory
    participant Runner as Runner
    participant SSH as SSHRunner
    participant Cal as CalibrationUnit
    participant GFlow as GNU Radio Flow
    participant DB as Database

    User->>Worker: Worker(config_file).run()
    
    Worker->>Worker: initialize_hosts()
    Worker->>HostEng: HostEngine(localhostConf)
    HostEng-->>Worker: localhost (HostInfo)
    
    Worker->>Worker: check_remotes()
    Worker->>Worker: find_devices()
    Worker->>DevFact: DeviceFactory.create_device(dev, host)
    DevFact-->>Worker: [Callisto, CalibrationUnit, Usrp]
    
    Worker->>Runner: Runner(config).start()
    Worker->>DB: Database.create_engine()
    DB-->>Worker: engine
    
    Note over Worker,Runner: Agora o sistema está pronto para observações
    
    Worker->>Runner: submit_task(task)
    Runner->>SSH: run_ssh(task)
    SSH->>Cal: systemctl restart callisto.service
    Cal-->>SSH: OK
    SSH-->>Runner: stdout/stderr
    
    Worker->>Runner: submit_task(cal_task)
    Runner->>Cal: issue_command("Tsky")
    Cal-->>Runner: response
    
    Worker->>GFlow: GRRunner(flow, tcp_queue)
    GFlow->>GFlow: flow_worker(config)
    GFlow->>Cal: set_cal_mode(["HOT"])
    GFlow->>GFlow: Flow(**config).start()
    GFlow->>GFlow: await sleep(duration)
    GFlow->>GFlow: Flow.stop()
```

---

## 3. Caminhos para Migração — Legado → Radiohorn

### 3.1 Mapeamento Conceitual

| Conceito Legado | Destino Radiohorn | Status |
|---|---|---|
| `controller/main.Worker` | `application/` (Worker + Scheduler) | ⬜ Esqueletos criados |
| `devices/device.DeviceHandler` (ABC) | `domain/instrument/` + `adapters/hardware/` | ⬜ Stubs vazios |
| `devices/callisto/Callisto` | `adapters/hardware/callisto/` | ⬜ Vazio |
| `devices/usrp/Usrp` | `adapters/hardware/usrp/` | ⬜ Vazio |
| `controller/services/clients/TCPSerialClient` | `adapters/hardware/` (CalibrationUnit) | ⬜ Não existe |
| `controller/services/clients/sshClient` | `adapters/hardware/` (callisto) | ⬜ Não existe |
| `models/hostsModels.HostConf` | `domain/instrument/models.py` | ⬜ Vazio |
| `models/radioModels.ScienceGoals` | `domain/observation/models.py` | ⬜ Vazio |
| `models/HDF5Model` | `adapters/persistence/hdf5/` | ⬜ Vazio |
| `database/engine.Database` | `adapters/persistence/sql/` | ⬜ Vazio |
| `flowRunners/gr_runner.GRRunner` | `adapters/hardware/gnuradio/` | ⬜ Vazio |
| `handlers/grHandler` | `adapters/hardware/gnuradio/` | ⬜ Vazio |
| `handlers/HDF5Handler` | `adapters/persistence/hdf5/` | ⬜ Vazio |
| `handler/fileHandler.Folder` | `infrastructure/` (path resolution) | ⬜ Não existe |
| `models/hostsModels.MainConfig` | `application/` (config) | ⬜ Não existe |
| `models/commModels, ProtocolFactory` | `domain/instrument/` | ⬜ Vazio |
| `utils/utils.py` (set_bands, etc) | `domain/observation/` | ⬜ Vazio |

### 3.2 Roteiro de Migração Sugerido

#### Fase 1 — Domínio (o coração)
1. **Completar** `domain/shared/` (já bem encaminhado: FrequencyRange, AngularRange, TimeRange, Observatory)
2. **Implementar** `domain/instrument/models.py` — absorver `DeviceConf`, `DeviceEnum`, `HostConf` do legado
3. **Implementar** `domain/observation/models.py` — absorver `ScienceGoals`, `ObservationFactory`, `set_bands()`
4. **Implementar** `domain/calibration/models.py` — lógica de modos (Tsky, Thot, Tcold, Twarm)
5. **Implementar** `domain/data_product/models.py` — schema HDF5 (já esboçado no HDF5Model legado)

#### Fase 2 — Ports & Adapters
6. **Completar** `ports/` — EventBus (já iniciado como Protocol), criar ports para DeviceHandler, Storage, Scheduler
7. **Implementar** `adapters/hardware/` — mover `Callisto`, `CalibrationUnit`, `Usrp` com as interfaces corretas
8. **Implementar** `adapters/persistence/` — HDF5 + SQL, aproveitando `HDF5Handler` e `Database` do legado
9. **Implementar** `adapters/messaging/zmq/` — ZMQEventBus (já esboçado)

#### Fase 3 — Aplicação
10. **Completar** `application/scheduler/` — Worker, Scheduler, Task (já esboçados)
11. **Implementar** `application/viewer/` — interfaces de visualização

#### Fase 4 — Infraestrutura
12. **Implementar** `infrastructure/` — Broker, Repositories, GNU Radio Adapter, Skyfield Adapter

### 3.3 Observações Críticas

1. **⚠️ Import paths quebrados**: O legado usa `_archive._arquive.radiotelescope` — o caminho real é `src/legacy/radiotelescope/`. Isso indica que o código foi movido para `_archive/` e os imports não foram atualizados. O código **não executa** no estado atual sem ajustes.

2. **🧩 Mistura de responsabilidades**: `HostEngine` (hosts.py) coleta informações do sistema (OS, CPU, memória) mas também faz monitoramento — isso deveria ser um service/decorator, não parte do modelo de host.

3. **🔗 Dependência circular potencial**: `Task` referencia `HostConf` e `Runner`, e `Runner` cria `Task` — no radiohorn, `Task` deve ser um value object imutável, sem referências a serviços.

4. **🚦 Async inconsistente**: Parte do código usa `asyncio` (SSHRunner, SubprocessRunner), parte usa `threading` (GRRunner), parte usa `multiprocessing` (GRRunner.reconfigure). O radiohorn padroniza para **async/await** com `asyncio`.

5. **🗄️ ORM misturado com domínio**: `HostInfo`, `Pipeline`, `Observation`, `Flow`, `Device` no legado são SQLModels (SQLAlchemy) — no radiohorn, entidades de domínio devem ser Pydantic puras, com os models ORM em `adapters/persistence/sql/`.

6. **📋 ObservationFactory acoplada ao Runner**: Recebe `runner` e chama `runner.scheduler.submit()` diretamente. No radiohorn, o factory deve retornar uma **lista de comandos/eventos** e o application service os despacha.

7. **🔧 GNU Radio Handler complexo**: `grHandler` faz lint, import dinâmico, checksum, registro em DB e geração de filename — responsabilidades demais. Deve ser decomposto em: loader, linter, registry, factory.

8. **📊 HDF5Handler robusto**: Suporta escrita paralela, MPI, retry com backoff, metadata tracing — é o componente mais maduro do legado e deve ser preservado quase integralmente.

---

## 4. Resumo das Camadas do Legado

| Camada | Módulos | Responsabilidade |
|---|---|---|
| **Controller** | `main.py`, `hosts.py`, `logger.py` | Orquestração, descoberta de hosts, logging |
| **Runners** | `mainRunner.py`, `obsRunner.py`, `remoteRunner.py`, `systemRunner.py`, `taskScheduler.py` | Execução de tarefas (threads, processos, SSH, subprocessos, agendamento) |
| **Devices** | `device.py` (Callisto, CalibrationUnit, Usrp) | Handlers de hardware com factory |
| **Services** | `clients/` (TCP, SSH, Serial), `servers/` (TCP, Serial) | Comunicação em rede |
| **FlowRunners** | `gr_runner.py`, `gr_runner2.py` | Execução assíncrona de pipelines GNU Radio |
| **Handlers** | `fileHandler.py`, `HDF5Handler.py`, `grHandler.py`, `watchers.py` | I/O: arquivos, HDF5, GNU Radio, file watchers |
| **Database** | `engine.py` | PostgreSQL via SQLModel/SQLAlchemy |
| **Models** | `hostsModels.py`, `deviceModels.py`, `commModels.py`, `radioModels.py`, `HDF5Model.py`, `models.py` | Pydantic + SQLModel schemas |
| **Utils** | `utils.py` | Rede, transformação de dados, bandas de frequência |
