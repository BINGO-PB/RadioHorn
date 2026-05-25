# MiniHorn

## Introdução

Este documento expressa a visão de design para a suíte de radioastronomia do Minihorn e define a base de código que deve ser implementada em `src/radioastro`.

A ideia central é separar o sistema em domínios ricos, com contratos claros entre camadas, usando Domain-Driven Design, ports/adapters e um broker de eventos para orquestração. O modelo deve isolar regras de negócio do hardware e permitir evolução incremental sem ruptura.

## Escolhas de Design

### 1. Domínio rico e agregados

O domínio agrupa conceitos científicos e instrumentais. Os agregados encapsulam invariantes:

- `Radiotelescope` controla feixe, antena e receptor como um agregado coerente.
- `ObservationSession` representa a sessão de observação, validade temporal e estado do fluxo.
- `Track` e `Pointing` são objetos de valor do domínio de astrometria.
- `ObservationData` carrega o produto científico e os metadados associados.

### 2. Value Objects

Value objects são usados para modelar conceitos imutáveis e validáveis:

- `FrequencyRange`
- `TimeRange`
- `Location`
- `BeamProfile`
- `TargetPosition`
- `FluxSample`
- `ObservationMetadata`

Esses objetos não têm identidade própria, apenas valor e semântica.

### 3. Bounded Contexts

O sistema é dividido em contextos limitados com responsabilidades separadas:

- `instrument` (instrumento físico, antena, receptor, backend)
- `source` (fontes astronômicas, satélites, catálogos, dummy sources)
- `observation` (planejamento, execução, sessão, estado)
- `processing` (pipeline de dados, filtragem, mascaramento, resample)
- `calibration` (ganho, bandpass, fluxo absoluto)
- `data_product` (TOD, produtos de observação, metadados)
- `visualization` (viewer, mapas, espectro, dashboards)
- `workflow` (pipeline, tarefas, orquestração)

### 4. Portas e Adapters

A arquitetura hexagonal (ports/adapters) garante que o domínio não dependa de infra:

- ports: repositórios, provedores de tempo, adaptadores de hardware, broker de eventos
- adapters: USRP/RTL-SDR, GNU Radio, HDF5/Zarr, Skyfield, Astroquery, ZMQ/event bus

### 5. Event Broker

O broker de eventos é o backbone da orquestração, conectando produtores e consumidores de eventos:

- eventos de comando: `ObservationRequested`, `StartAcquisition`, `StartCalibration`
- eventos de domínio: `TrackCalculated`, `DataChunkCaptured`, `CalibrationApplied`
- eventos de integração: `DataPersisted`, `ViewerUpdated`, `ObservationCompleted`

Esse broker pode ser um barramento interno com pub/sub e também suportar ZMQ ou Redis no futuro.

## Domínios, Agregados e Value Objects

### Domain: Instrument

- `Radiotelescope` (Aggregate Root)
- `Antenna` (Aggregate / VO)
- `BeamProfile` (Value Object)
- `Receiver` (Aggregate Root)
- `SpectrometerSession` (Aggregate Root)
- `Controller`, `Sensor`, `Monitor` (subdomínios instrumentais)

### Domain: Source

- `AstroSource` / `RadioSource` (Aggregate Root)
- `LocalSource` / `SatelliteSource` / `PlanetSource` / `SunSource` / `MoonSource`
- `CatalogSource`, `DummySource`, `ExtendedSource`
- `SourcePosition`, `SourceFluxModel` (Value Objects)

### Domain: Observation

- `ObservationSession` (Aggregate Root)
- `ObservationPlan` / `ObservationRequest`
- `Target` (Value Object)
- `Track` (Value Object)
- `Pointing` (Value Object)
- `Signal` / `ObservationData`
- `ObservationMetadata` (Value Object)

### Domain: Processing e Calibration

- `Pipeline` / `Task` / `Workflow`
- `Filter`, `Resample`, `Mask`, `Convolve`
- `GainCalibration`, `BandPassCalibration`, `FluxCalibration`
- `BaselineModel`, `RFIMask`, `QualityMask`

### Domain: Data Product

- `TOD` / `Time-Ordered Data`
- `ObservationProduct`
- `SimulationProduct`
- `ImageCube`, `SkyMap`, `Mosaic`
- `Metadata` / `Provenance`

### Domain: Visualization

- `SkyChart`, `SpectrumViewer`, `ImageViewer`, `Dashboard`
- `LightCurve`, `WaterfallPlot`, `RFIOverlay`

## Arquitetura em Camadas

### Camada de Domínio

Contém os modelos puros, regras de negócio e invariantes. Não importa se a origem dos dados é hardware, arquivo HDF5 ou simulação.

### Camada de Aplicação

Responsável pela orquestração dos casos de uso:

- `ObservationPlanner`
- `AcquisitionService`
- `CalibrationService`
- `StorageService`
- `ViewerService`
- `DataExportService`
- `ObservationWorkflow`

Aqui estão os casos de uso, validações de processo e a conexão entre eventos.

### Camada de Infraestrutura

Implementa adaptadores concretos:

- hardware: `USRPAdapter`, `RTLSDRAdapter`, `GNURadioFlow`
- storage: `HDF5Engine`, `ZarrEngine`, `DatabaseRepository`
- serviços astronômicos: `SkyfieldProvider`, `AstroqueryAdapter`
- broker: `EventBusAdapter`, `ZMQBroker`
- logging e observabilidade

### Camada de Interfaces

Exposição para o usuário e sistemas externos:

- CLI
- Panel/HoloViews dashboard
- HTTP/REST API (futuro)
- comandos de execução e monitoramento

## Workflow Geral com Event Broker

O workflow deve ser dirigido por eventos e comandos:

1. Usuário define observação em `settings.toml` ou CLI
2. `ObservationPlanner` constrói `ObservationPlan` e publica `ObservationScheduled`
3. `ObservationWorkflow` recebe o evento e dispara `StartAcquisition`
4. `AcquisitionService` inicializa `Radiotelescope`, `SpectrometerSession` e `GNURadioFlow`
5. O broker propaga `DataChunkCaptured` para pipelines de `Processing` e `Storage`
6. `CalibrationService` aplica `GainCalibration` e `BandPassCalibration`
7. `StorageService` persiste `ObservationData` em HDF5/Zarr
8. `ViewerService` atualiza o painel em tempo real
9. Ao final, `ObservationCompleted` é emitido com metadata e produtos finais

### Event Broker como Orquestrador

O broker desacopla componentes:

- serviços não chamam diretamente uns aos outros
- cada etapa publica eventos e escuta eventos relevantes
- facilita replay, audit trail e integração de múltiplos consumidores

Exemplo de eventos:

- `ObservationRequested`
- `TrackCalculated`
- `AcquisitionStarted`
- `CalibrationStarted`
- `DataPersisted`
- `ObservationCompleted`

## Diagrama PUML Revisado

```plantuml
@startuml RadioAstroArchitecture

skinparam packageStyle rectangle
skinparam componentStyle rectangle
skinparam shadowing false

title RadioAstro Architecture — Domínio, Aplicação, Infraestrutura

package "Interfaces" {
    component CLI
    component PanelViewer
    component "HTTP API" as HTTP_API
}

package "Application" {
    component ObservationWorkflow
    component ObservationPlanner
    component AcquisitionService
    component CalibrationService
    component StorageService
    component ViewerService
    component DataExportService
    component EventBroker
}

package "Domain" {
    component Radiotelescope
    component BeamProfile
    component Antenna
    component Receiver
    component SpectrometerSession
    component ObservationSession
    component ObservationPlan
    component Track
    component Pointing
    component AstroSource
    component RadioSource
    component ObservationData
    component ObservationMetadata
    component CalibrationProfile
    component BaselineModel
    component RFIMask
    component TOD
    component SkyMap
}

package "Infrastructure" {
    component USRPAdapter
    component GNURadioFlow
    component SkyfieldProvider
    component AstroqueryAdapter
    component HDF5Engine
    component ZarrEngine
    component DatabaseRepository
    component EventBusAdapter
    component Logger
}

CLI --> ObservationWorkflow
PanelViewer --> ViewerService
HTTP_API --> ObservationWorkflow

ObservationWorkflow --> ObservationPlanner
ObservationWorkflow --> AcquisitionService
ObservationWorkflow --> CalibrationService
ObservationWorkflow --> StorageService
ObservationWorkflow --> ViewerService
ObservationWorkflow --> DataExportService
ObservationWorkflow --> EventBroker

ObservationPlanner --> ObservationPlan
ObservationPlanner --> Track
ObservationPlanner --> AstroSource
ObservationPlanner --> RadioSource
ObservationPlanner --> SkyfieldProvider

AcquisitionService --> Radiotelescope
AcquisitionService --> SpectrometerSession
AcquisitionService --> GNURadioFlow
AcquisitionService --> HDF5Engine

CalibrationService --> CalibrationProfile
CalibrationService --> BaselineModel
CalibrationService --> RFIMask
CalibrationService --> ObservationData

StorageService --> ObservationData
StorageService --> HDF5Engine
StorageService --> ZarrEngine
StorageService --> DatabaseRepository

ViewerService --> ObservationData
ViewerService --> PanelViewer
ViewerService --> EventBroker

EventBroker --> EventBusAdapter
EventBroker --> ObservationWorkflow
EventBroker --> CalibrationService
EventBroker --> StorageService
EventBroker --> ViewerService

Radiotelescope --> BeamProfile
Radiotelescope --> Antenna
Radiotelescope --> Receiver

ObservationData --> ObservationMetadata
ObservationData --> TOD
ObservationData --> SkyMap

note right of ObservationPlanner
  TODO: validar scan patterns e schedules
end note

note left of CalibrationService
  TODO: hot/cold calibration, bandpass, RFI flagging
end note

note right of StorageService
  TODO: esquema HDF5/Zarr, metadados completos
end note

note left of EventBroker
  TODO: implementar canal de eventos desacoplado
end note

@enduml
```

## Estrutura de Arquivos em `/src/radioastro`

```
├── 📁 adapters
│   ├── 📁 catalog
│   ├── 📁 hardware
│   │   ├── 📁 callisto
│   │   ├── 📁 gnuradio
│   │   ├── 📁 rtlsdr
│   │   └── 📁 usrp
│   ├── 📁 import
│   │   └── 📁 fits
│   ├── 📁 messaging
│   │   └── 📁 zmq
│   └── 📁 persistence
│       ├── 📁 hdf5
│       └── 📁 sql
├── 📁 application
│   ├── 📁 handlers
│   ├── 📁 scheduler
│   ├── 📁 services
│   └── 📁 workflows
├── 📁 contracts
│   ├── 📁 commands
│   ├── 📁 events
│   ├── 📁 messaging
│   └── 📁 queries
├── 📁 docs
│   └── 📁 uml
├── 📁 domain
│   ├── 📁 calibration
│   │   └── 🐍 models.py
│   ├── 📁 data_product
│   │   └── 🐍 models.py
│   ├── 📁 dataproduct
│   ├── 📁 instrument
│   │   └── 🐍 models.py
│   ├── 📁 observation
│   │   └── 🐍 models.py
│   ├── 📁 processing
│   │   └── 🐍 models.py
│   ├── 📁 shared
│   │   ├── 📁 context
│   │   ├── 📁 entities
│   │   ├── 📁 events
│   │   └── 📁 value_objects
│   ├── 📁 source
│   │   └── 🐍 models.py
│   ├── 📁 visualization
│   │   └── 🐍 models.py
│   └── 📁 workflow
├── 📁 infrastructure
│   ├── 📁 adapters
│   │   ├── 🐍 gnuradio_adapter.py
│   │   ├── 🐍 skyfield_adapter.py
│   │   └── 🐍 storage_adapters.py
│   ├── 📁 config
│   ├── 📁 dependency_injection
│   ├── 📁 logging
│   ├── 📁 monitoring
│   ├── 📁 repositories
│   │   └── 🐍 data_repository.py
│   └── 🐍 broker.py
├── 📁 plugins
├── 📁 ports
│   ├── 📁 catalog
│   ├── 📁 hardware
│   ├── 📁 messaging
│   ├── 📁 repositories
│   ├── 📁 storage
│   └── 🐍 adapters.py
└── 📁 tests
```
