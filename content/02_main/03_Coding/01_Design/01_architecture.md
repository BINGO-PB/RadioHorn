# Architecture

## Overview

O Minihorn é um sistema de observação de radioastronomia que combina aquisição em tempo real, processamento espectral, armazenamento científico e visualização interativa. A arquitetura segue uma organização em camadas clara, separando domínio, aplicação e infraestrutura, e trata a observação como um fluxo orquestrado entre hardware, software e dados.

### Objetivo

- permitir aquisição contínua e controle de observações com USRP/GNU Radio
- produzir produtos científicos em HDF5/Zarr com metadados completos
- fornecer visualização interativa para análise de RFI, espectros e coordenadas galácticas
- manter fronteiras claras entre domínio, serviços e adaptadores

## Project 

```
├── 📁 application
│   ├── 📁 ports
│   └── 📁 services
│       ├── 📁 acquisition
│       ├── 📁 dataexport
│       ├── 📁 logger
│       └── 📁 storage
├── 📁 domain
│   ├── 📁 astro
│   │   ├── 📁 calibration
│   │   ├── 📁 catalogs
│   │   │   ├── 🐍 factory.py
│   │   │   └── 🐍 models.py
│   │   ├── 📁 fluxmodel
│   │   │   ├── 🐍 factory.py
│   │   │   └── 🐍 models.py
│   │   ├── 📁 geometry
│   │   │   ├── 🐍 interface.py
│   │   │   ├── 🐍 lazy.py
│   │   │   └── 🐍 skyfield_provider.py
│   │   ├── 📁 localsources
│   │   │   └── 🐍 models.py
│   │   ├── 📁 radiosources
│   │   │   └── 🐍 models.py
│   │   ├── 📁 signal
│   │   │   ├── 🐍 factory.py
│   │   │   └── 🐍 models.py
│   │   └── 📁 tracks
│   │       ├── 🐍 _lazy.py
│   │       ├── 🐍 factory.py
│   │       ├── 🐍 models.py
│   │       └── 🐍 types.py
│   ├── 📁 data
│   │   ├── 📁 TOD
│   │   │   ├── 🐍 __init__ .py
│   │   │   └── 🐍 models.py
│   │   ├── 📁 ancillary
│   │   │   ├── 📁 sensors
│   │   │   └── 📁 systemInfo
│   │   ├── 📁 calibration
│   │   ├── 📁 event
│   │   ├── 📁 maps
│   │   │   ├── 🐍 __init__ .py
│   │   │   ├── 🐍 analysis.py
│   │   │   ├── 🐍 exceptions.py
│   │   │   ├── 🐍 factory.py
│   │   │   ├── 🐍 generator.py
│   │   │   ├── 🐍 mask.py
│   │   │   ├── 🐍 models.py
│   │   │   ├── 🐍 operations.py
│   │   │   ├── 🐍 utils.py
│   │   │   └── 🐍 value_objects.py
│   │   └── 📁 metadata
│   ├── 📁 orchestration
│   │   ├── 📁 acquisition
│   │   ├── 📁 observation
│   │   ├── 📁 planning
│   │   │   ├── 🐍 constraints.py
│   │   │   └── 🐍 planner.py
│   │   └── 📁 sysinfo
│   ├── 📁 radiotelescope
│   │   ├── 📁 backend
│   │   │   └── 📁 spectrometer
│   │   │       └── 🐍 models.py
│   │   ├── 📁 frontend
│   │   │   ├── 📁 antenna
│   │   │   │   └── 🐍 models.py
│   │   │   ├── 📁 beam
│   │   │   │   ├── 🐍 __init__ .py
│   │   │   │   ├── 🐍 models.py
│   │   │   │   ├── 🐍 operations.py
│   │   │   │   ├── 🐍 properties.py
│   │   │   │   ├── 🐍 services.py
│   │   │   │   └── 🐍 value_objects.py
│   │   │   ├── 🐍 antenna.py
│   │   │   ├── 🐍 beam_pattern.py
│   │   │   └── 🐍 pointing.py
│   │   ├── 🐍 factory.py
│   │   ├── 🐍 models.py
│   │   └── 🐍 specs.py
│   └── 📁 shared
│       ├── 📁 config
│       │   └── 🐍 models.py
│       ├── 🐍 exceptions.py
│       ├── 🐍 models.py
│       └── 🐍 science_validator.py
├── 📁 infrastructure
│   ├── 📁 adapters
│   │   ├── 🐍 astroquery_adapter.py
│   │   ├── 🐍 callisto_adapter.py
│   │   ├── 🐍 rtlsdr_adapter.py
│   │   ├── 🐍 skarab_adapter.py
│   │   ├── 🐍 skyfield_adapter.py
│   │   └── 🐍 usrp_adapter.py
│   ├── 📁 catalog
│   │   ├── 🐍 horizons_repository.py
│   │   └── 🐍 simbad_repository.py
│   ├── 📁 config
│   │   └── 🐍 config_loader.py
│   ├── 📁 db
│   │   ├── 📁 beam
│   │   │   ├── 🐍 beam_db_model.py
│   │   │   └── 🐍 beam_repository.py
│   │   ├── 📁 radiosources
│   │   │   ├── 🐍 radiosources_db_model.py
│   │   │   └── 🐍 radiosources_repository.py
│   │   ├── 🐍 engine.py
│   │   └── 🐍 init_db.py
│   ├── 📁 external
│   │   ├── 🐍 local_source_track_skyfield_provider.py
│   │   ├── 🐍 radiosources_ingest.py
│   │   └── 🐍 solar_flux_downloader.py
│   ├── 📁 files
│   │   ├── 🐍 beam_loader.py
│   │   ├── 🐍 csv_loader.py
│   │   ├── 🐍 custom_loader.py
│   │   └── 🐍 lit_loader.py
│   ├── 📁 ports
│   │   ├── 🐍 __init__ .py
│   │   ├── 🐍 beam.py
│   │   ├── 🐍 geometry.py
│   │   ├── 🐍 localsources.py
│   │   └── 🐍 radiosources.py
│   ├── 📁 repositories
│   │   ├── 🐍 observation_data_repository.py
│   │   └── 🐍 sql_repository.py
│   ├── 📁 storage
│   │   ├── 🐍 fits_engine.py
│   │   ├── 🐍 hdf5_engine.py
│   │   ├── 🐍 hdf5_model.py
│   │   ├── 🐍 storage_engine.py
│   │   └── 🐍 zarr_engine.py
│   ├── 📁 time
│   │   ├── 🐍 gps_provider.py
│   │   └── 🐍 ntp_provider.py
│   └── 🐍 logging_config.py
├── 📁 interfaces
│   ├── 📁 api
│   │   └── 🐍 routes.py
│   ├── 📁 cli
│   │   └── 🐍 main.py
│   ├── 📁 controlpanel
│   └── 📁 dashboard
│       └── 🐍 panel_app.py
├── 📁 resources
│   └── 📁 beams
│       ├── 📄 beam_example.csv
│       └── 📄 default_beam.csv
└── 📁 tests
    ├── 📁 application
    ├── 📁 domain
    └── 📁 infrastructure
```

## Use Cases

- Definição de Radiotelescópio:
    - observer: posição da terra
    - timerange: start, stop, delta
    - Antena:
        - Feixe:
            - Polarização
            - Propriedades: FWHM, Ganho, BeamPattern
        - Apontamento: Alt Az
    - Spectrometro:
        - Frequency Range: start, stop, delta
        - n_channels
        - programa
- Planejamento:
    - Target
    - vínculos
    - RUN:
        - determina xarray com apontamentos
        - flag ou métrica de vínculos
    - Visualização

## System Architecture

### Camadas

- `interfaces`
  - CLI: comandos de execução e visualização
  - Dashboard: viewer em Panel/HoloViews
  - API/HTTP (quando aplicável)
- `application`
  - orquestração de casos de uso
  - serviços de domínio
  - lógica de coordenação entre input do usuário e adaptadores
- `domain`
  - modelos de rádio-telescópio e observação
  - regras de negócio: planejamento, calibração, transformação astronômica
  - agregados e valor-objects
- `infrastructure`
  - adaptadores para hardware (USRP, RTL-SDR, SKARAB)
  - drivers e protocolos (GNU Radio, UHD)
  - armazenamento (HDF5, Zarr, SQL)
  - serviços externos (Skyfield, Astroquery, catálogos)

### Fluxo de dados principal

1. Configuração de observação e parâmetros do telescópio
2. Planejamento de trajetória e fonte astronômica
3. Aquisição espectral em tempo real via GNU Radio / USRP
4. Processamento de dados: FFT, baseline, RFI, calibração
5. Gravação científica em HDF5/Zarr com metadados completos
6. Visualização e análise via painel interativo

## UML Diagram

A seção de UML deve capturar os componentes principais, as dependências entre camadas e os pontos onde ainda há implementação pendente.

```mermaid
classDiagram
    %% Interfaces
    class CLI
    class PanelViewer
    class HTTPAPI

    %% Application layer
    class ApplicationService
    class ObservationPlanner
    class AcquisitionService
    class CalibrationService
    class StorageService
    class ViewerService
    class DataExportService
    class ObservationWorkflow

    %% Domain
    class ObservationConfig
    class ObservationData
    class ObservationMetadata
    class Radiotelescope
    class Beam
    class Pointing
    class Track
    class AstroSource
    class RadioSource
    class CalibrationProfile
    class BaselineModel
    class RFIMask
    class SpectrometerSession
    class HDF5Product
    class ZarrProduct
    class AstroCatalog

    %% Infrastructure
    class USRPAdapter
    class GNURadioFlow
    class HDF5Engine
    class ZarrEngine
    class DatabaseRepository
    class SkyfieldProvider
    class AstroqueryAdapter
    class Logger

    %% Relationships
    CLI --> ApplicationService
    PanelViewer --> ApplicationService
    HTTPAPI --> ApplicationService

    ApplicationService --> ObservationPlanner
    ApplicationService --> AcquisitionService
    ApplicationService --> CalibrationService
    ApplicationService --> StorageService
    ApplicationService --> ViewerService
    ApplicationService --> DataExportService
    ApplicationService --> ObservationWorkflow

    ObservationPlanner --> ObservationConfig
    ObservationPlanner --> Track
    ObservationPlanner --> AstroSource
    ObservationPlanner --> AstroCatalog

    Track --> SkyfieldProvider
    Track --> AstroSource
    Track --> ObservationConfig

    AcquisitionService --> Radiotelescope
    AcquisitionService --> GNURadioFlow
    AcquisitionService --> SpectrometerSession
    AcquisitionService --> ObservationData
    AcquisitionService --> USRPAdapter

    CalibrationService --> ObservationData
    CalibrationService --> CalibrationProfile
    CalibrationService --> BaselineModel
    CalibrationService --> RFIMask

    StorageService --> HDF5Engine
    StorageService --> ZarrEngine
    StorageService --> DatabaseRepository
    StorageService --> ObservationData

    ViewerService --> ObservationData
    ViewerService --> PanelViewer
    ViewerService --> HDF5Engine

    DataExportService --> HDF5Engine
    DataExportService --> ZarrEngine
    DataExportService --> ObservationData

    Radiotelescope --> Beam
    Radiotelescope --> Pointing
    ObservationData --> ObservationMetadata
    ObservationData --> HDF5Product
    ObservationData --> ZarrProduct
    AstroCatalog --> RadioSource
    AstroCatalog --> AstroSource

    HDF5Engine --> ObservationData
    ZarrEngine --> ObservationData
    SkyfieldProvider --> Track
    AstroqueryAdapter --> AstroCatalog

    %% %% Implementation notes
    %% note right of ObservationPlanner
    %%   TODO: definir scheduler de scans
    %%   TODO: formalizar scan pattern
    %% end note

    %% note left of CalibrationService
    %%   TODO: hot/cold calibrations
    %%   TODO: baseline / bandpass pipeline
    %%   TODO: integração com RFI flagging
    %% end note

    %% note right of StorageService
    %%   TODO: schema HDF5 completo
    %%   TODO: metadados sistemáticos
    %%   TODO: suporte Zarr opcional
    %% end note

    %% note left of ViewerService
    %%   TODO: viewer interativo com mapa galáctico
    %%   TODO: slices, light-curves, RFI overlays
    %% end note

    %% note right of ApplicationService
    %%   TODO: definir contratos de portas/adapters
    %%   TODO: separar use cases e coordenação
    %% end note

    %% note bottom of ObservationData
    %%   O domínio deve garantir: tempo, frequência, apontamento,
    %%   calibração e metadados científicos consistentes.
    %% end note
```

## Explaining Domain, Bounded Contexts and Aggregates

### Bounded contexts

- `radiotelescope`
  - controla hardware e parâmetros do feixe
  - trata frequência, ganho, polarização e apontamento
- `astro`
  - calcula trajetórias celestes e coordenadas
  - converte entre alt/az, RA/Dec e galácticas
- `data`
  - modela observações, metadados e produtos científicos
  - abstrai HDF5/Zarr, tabelas de metadados e ingestão
- `orchestration`
  - coordena execução de observações e pipelines
  - define estados de sessão e transição de eventos
- `interfaces`
  - expõe CLI, dashboards e serviços de integração

### Agregados principais

- `Observation` / `ObservationData`
  - contém `pointing`, `spectrum`, `metadata`, `calibration`
  - garante consistência entre tempo, frequência e posição
- `Beam`
  - representa características do feixe da antena
  - inclui largura de feixe, ganho e polarização
- `Track`
  - representa a trajetória astronômica a ser seguida
  - pode ser recalculado com dados de Skyfield ou catálogo
- `SpectrometerSession`
  - agrega configuração da instrumentação, estado e saída
  - fornece contexto para gravação e visualização

### Regras de consistência

- uma `Observation` só é válida quando possui `Pointing` e `SpectrometerConfig`
- a calibração só pode ser aplicada a dados com metadados de `hot/cold`
- os dados armazenados devem conter `time`, `frequency`, `az`, `alt`, `gal_l`, `gal_b`

## Planning Services

### Serviços de aplicação

- `ObservationPlanner`
  - gera planos de execução a partir de metas científicas
  - traduz chaves como `target`, `scan pattern`, `integration time`
- `AcquisitionService`
  - inicia e controla o fluxo de GNU Radio
  - gerencia buffers e escrita em HDF5
- `CalibrationService`
  - aplica hot/cold, baseline subtraction e bandpass calibration
  - calcula `Tsys` e escalas de intensidade
- `DataExportService`
  - escreve produtos em HDF5/Zarr
  - centraliza metadados de sistema e observação
- `ViewerService`
  - prepara dados para visualização em tempo real
  - fornece slices, light curves e mapas galácticos

### Responsabilidades e fronteiras

- `Planner` não deve conhecer detalhes de storage ou hardware
- `AcquisitionService` não deve decidir heurísticas de ciência
- `CalibrationService` pode ser substituído sem alterar interface do fluxo
- `StorageService` deve receber dados normalizados e garantir persistência

## Orchestration

### Fluxo de orquestração

1. Receber comando do usuário via CLI ou interface
2. Validar configuração e carregar perfil de observação
3. Planejar a sessão com `ObservationPlanner`
4. Ativar a instrumentação com `AcquisitionService`
5. Processar e calibrar dados em tempo real
6. Persistir saída científica com `StorageService`
7. Atualizar dashboard / permitir reprocessamento offline

### Estados e transições

- `Draft` → `Scheduled`
- `Scheduled` → `Running`
- `Running` → `Completed`
- `Running` → `Failed`
- `Completed` → `Archived`

### Cenários de uso

- observação pontual de um alvo astronômico
- gravação contínua de waterfall para monitoramento de RFI
- reprocessamento de um conjunto HDF5 com nova calibração
- análise interativa no viewer com mapas galácticos e slices de espectro

### Interação entre componentes

- `CLI` / `Dashboard` → `ApplicationService`
- `ApplicationService` → `Domain` para decisões
- `Domain` → `Infrastructure` para acesso ao hardware e storage
- `Infrastructure` → `ApplicationService` para status e feedback

## Design principles

- Separação de responsabilidades clara
- Domínio rico com regras de observação e calibração
- Infraestrutura testável e substituível
- Dados científicos como primeira classe: metadados, contexto e rastreabilidade
- Interface de usuário focada em análise e inspeção de evidências

## Next steps

- documentar a lista final de classes e serviços com um diagrama UML completo
- definir os contratos de portas/adapters em `src/minihorn/infrastructure/ports`
- mapear casos de uso em histórias de usuário
- validar o modelo de dados HDF5 contra o esquema real do projeto
