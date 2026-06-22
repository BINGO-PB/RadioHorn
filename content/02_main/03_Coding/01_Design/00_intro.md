# MiniHorn

## Introdução

Este documento expressa a visão de design para a suíte de radioastronomia do Minihorn e define a base de código que deve ser implementada em `src/radioastro`.

A ideia central é separar o sistema em domínios ricos, com contratos claros entre camadas, usando Domain-Driven Design, ports/adapters e um broker de eventos para orquestração. O modelo deve isolar regras de negócio do hardware e permitir evolução incremental sem ruptura.

## Escolhas de Design

### Tech Stack

- Modelagem: Pydantic
- Validação e Configuração: Pydantic, Pydantic.basesettings
- Configurações: toml
- messaging: ZMQ
- connectividade: httpx
- IO handling: async
- Task Scheduler: threadpool/futures
- Data: xarray + Dask (delayed)
- Persistence: SQLModel + Postgresql
- Visualização: Panel/Holoviews/Boked
- Armazenamento: HDF5
- Dados de ciência: astropy/skyfield/scipy
- Mapas: healpy
- Acesso a catálogos: astroquery/tap query/vizier


### File Tree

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
│   │       └── 🐍 event_bus.py
│   └── 📁 persistence
│       ├── 📁 hdf5
│       └── 📁 sql
├── 📁 application
│   ├── 📁 handlers
│   ├── 📁 scheduler
│   │   ├── 🐍 scheduler.py
│   │   ├── 🐍 task.py
│   │   └── 🐍 worker.py
│   ├── 📁 services
│   ├── 📁 viewer
│   │   ├── 🐍 beam_viewer.py
│   │   ├── 🐍 controlpanel.py
│   │   ├── 🐍 dashboard.py
│   │   ├── 🐍 skychart_viewer.py
│   │   └── 🐍 skymap_viewer.py
│   └── 📁 workflows
├── 📁 contracts
│   ├── 📁 commands
│   ├── 📁 events
│   ├── 📁 messaging
│   │   └── 🐍 envelope.py
│   └── 📁 queries
├── 📁 domain
│   ├── 📁 calibration
│   │   └── 🐍 models.py
│   ├── 📁 data_product
│   │   └── 🐍 models.py
│   ├── 📁 dataproduct
│   │   ├── 📁 entities
│   │   ├── 📁 metadata
│   │   ├── 📁 payload
│   │   ├── 📁 provenance
│   │   └── 📁 sensors
│   ├── 📁 instrument
│   │   ├── 📁 backend
│   │   │   ├── 📁 entities
│   │   │   ├── 📁 factories
│   │   │   └── 📁 services
│   │   ├── 📁 controller
│   │   ├── 📁 events
│   │   ├── 📁 factories
│   │   ├── 📁 frontend
│   │   │   ├── 📁 entities
│   │   │   ├── 📁 factories
│   │   │   └── 📁 services
│   │   ├── 📁 sensor
│   │   ├── 📁 value_objects
│   │   └── 🐍 models.py
│   ├── 📁 observation
│   │   ├── 📁 entities
│   │   ├── 📁 events
│   │   ├── 📁 services
│   │   └── 🐍 models.py
│   ├── 📁 processing
│   │   └── 🐍 models.py
│   ├── 📁 shared
│   │   ├── 📁 context
│   │   ├── 📁 entities
│   │   │   └── 🐍 entity.py
│   │   ├── 📁 events
│   │   │   └── 🐍 domain_event.py
│   │   └── 📁 value_objects
│   │       ├── 🐍 _frequency_range.py
│   │       ├── 🐍 angular_range.py
│   │       ├── 🐍 frequency_range.py
│   │       ├── 🐍 observatory.py
│   │       └── 🐍 time_range.py
│   ├── 📁 source
│   │   ├── 📁 extended_source
│   │   ├── 📁 local_source
│   │   ├── 📁 models
│   │   ├── 📁 radio_source
│   │   ├── 📁 services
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
│   │   └── 🐍 event_bus.py
│   ├── 📁 repositories
│   ├── 📁 storage
│   └── 🐍 adapters.py
└── 📁 tests
```

### 1. Domínio rico e agregados

#### Instrument

- `radiotelescope`: é um agregado de `frontend`, `backend` e `controller`.
  - `frontend` é um agregado de `antenna` e `receiver`.
    - `antenna` contém um modelo base com informações de `pointing` e de um `beam`.
      - `pointing` será restrito a um apontamento para telescópio de trânsito, com um par de ângulos `Alt` e `Az`.
      - `beam` é um modelo de dados que representa as informações de polarização, frequência e dependência angular do padrão de radiação e um modelo auxiliar com propriedades calculadas do feixe.
        - `beam` é criado via factory, importando arquivo csv, usando uma expressão de feixe analítico ou acessando repositório.
    - `receiver` é uma lista de componentes ativos ou passivos, simplesmente registrados em modelo base, informações de portas de entrada e portas de saída, cada entrada pode estar ligvada a uma antenna ou desligada e cada saida possui alguma operação com as entradas. Adicionalmente o receptor tem uma indicação de estados com a possível aplicação de ruídos e um `controller` responsável pela operação.
  - `backend`, no primeiro momento, contém um classe `Spectrometer` que é criada com uma abstract factory para implementar objetos das classes de spectrometros que queremos:
    - RTLSDRSpectrometer
    - USRPSpectrometer
    - CallistoSpectrometer
    - SKARABSpectrometer
    - GNURADIOSpectrometer
    - O foco inicial é da classe `GNURADIOSpectrometer` que recebe parâmetros do dispositivo conectado, um programa (python) e um `controller`
- `controller`: modelo abstrato de controlador dos instrumentos, implementa métodos star, stop, pause, ccontinue, connect, listen, publish, conforme o caso. Ele abstrai o comportamento se um host, remote host, raspberry ou arduino.
- `sensors`: comportamento para sensores de hardware, conectados em arduino com streaming dos dados, sensores ambientais e sensores de sistema que representam métricas que se desajam registram dos dispositivos em uso (mem, disk, lan, cpu...)

#### Source

- `radiosource`: representa uma radiofonte pontual, com informaçõees de posição e fluxo.

#### Observation

#### Dataproduct

#### Calibration

#### Processing

#### Workflow

#### Shared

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


## Estrutura de Arquivos em `/src/radioastro`



## Diagrama PUML Revisado

```plantuml
@startuml
package "Core Domains" {

    package "Instrument" {
      class RadioTelescope
      package "Frontend" {
          package "Antenna" {
            class Antenna
            class Beam
Antenna o-- Beam
          }
          package "Receiver" {
            class Receiver
            class Components
            class Inputs
            class Outputs
            class StateMachine
            class NoiseInjection
Receiver *-- Components
Receiver *-- Inputs
Receiver *-- Outputs
NoiseInjection --> StateMachine
Receiver --> StateMachine
          }
Frontend o-- Receiver
Frontend o-- Antenna
        }
      package "Backend" {
        class Spectrometer
        class RTLSDRSpectrometer
        class USRPSpectrometer
        class CallistoSpectrometer
        class SKARABSpectrometer
        class GNURADIOSpectrometer
Spectrometer <|.. RTLSDRSpectrometer
Spectrometer <|.. USRPSpectrometer
Spectrometer <|.. CallistoSpectrometer
Spectrometer <|.. SKARABSpectrometer
Spectrometer <|.. GNURADIOSpectrometer
      }
Backend o-- Spectrometer
      package "Sensor" {
        class HWSensor
        class EnvironmentSensor
        class SystemSensor
Sensor <|.. HWSensor
Sensor <|.. EnvironmentSensor
Sensor <|.. SystemSensor

      }

      class Controller
Backend --> Controller
Frontend--> Controller
"Sensor" --> Controller
RadioTelescope o-- Frontend
RadioTelescope o-- Backend
    }

  package "Source" {
    abstract class Source {

    +position()
    +flux()
    }


    class LocalSource

    class RadioSource

    class ExtendedSource

    class Sun
    class Moon
    class Planet
    class EarthSatellite
    class CatalogSource
class DummySource

class FluxModel

    Source <|-- LocalSource
    Source <|-- RadioSource
    Source <|-- ExtendedSource

    LocalSource <|-- Sun
    LocalSource <|-- Moon
    LocalSource <|-- Planet
    LocalSource <|-- EarthSatellite

    RadioSource <|-- CatalogSource
  }


  package "Observation" {

  class Observation <<AggregateRoot>>

  class ObservationPlanning
  class ObservationSession
  class ObservationSimulation
  class Target
  class Track
class Flux

  Observation *-- ObservationPlanning
  Observation *-- ObservationSession
  Observation *-- Track
Observation *-- Flux
  Observation --> Source

  }



package "DataProduct" {

abstract class DataProduct <<AggregateRoot>> {

+id:UUID

+metadata:Metadata

+provenance:Provenance

}


class Metadata {

+observation_id:UUID

+instrument_id:UUID

+frequency_range:FrequencyRange

+time_range:TimeRange

+tags:list[str]

}


class Provenance {

+created_at:datetime

+software_version:str

+processing_steps:list[str]

}


abstract class Payload


class RawData {

+data:bytes|ndarray

+sampling_rate:float

+encoding:str

+dimensions:tuple
}


class TOD

class IQData

class AstroEvent

class Spectrum

class CalibrationData

class CalibratedData

class ImageCube

class SkyMap

class SensorData


DataProduct *-- Metadata

DataProduct *-- Provenance

DataProduct *-- Payload


Payload <|-- RawData

RawData <|-- TOD
RawData <|-- IQData
RawData <|-- CalibrationData

Payload <|-- Spectrum
Payload <|-- CalibratedData
Payload <|-- ImageCube
Payload <|-- SkyMap
Payload <|-- SensorData
Payload <|-- AstroEvent
}


  package "Workflow" {

  class Workflow <<AggregateRoot>>

  class Pipeline
  class Step

  Workflow *-- Pipeline
  Pipeline *-- Step

  }


  package "Execution" {

  class Task

  class Scheduler

  class Worker

  Step --> Task : generates

  Scheduler --> Task

  Worker --> Task

  }

package "Shared" {
  class Context {

+science:ScienceContext

+execution:ExecutionContext

}


class ScienceContext {

+observation_id:UUID

+session_id:UUID

+target_id:UUID

+telescope_id:UUID

}


class ExecutionContext {

+workflow_id:UUID

+task_id:UUID

+worker_id:UUID

+correlation_id:UUID

}


Context *-- ScienceContext
Context *-- ExecutionContext



}




@enduml
```



```plantuml
@startuml
package "Core Domains" {

    package "Instrument" {
      class RadioTelescope
      package "Frontend" {
          package "Antenna" {
            class Antenna
            class Beam
Antenna o-- Beam
          }
          package "Receiver" {
            class Receiver
            class Components
            class Inputs
            class Outputs
            class StateMachine
            class NoiseInjection
Receiver *-- Components
Receiver *-- Inputs
Receiver *-- Outputs
NoiseInjection --> StateMachine
Receiver --> StateMachine
          }
Frontend o-- Receiver
Frontend o-- Antenna
        }
      package "Backend" {
        class Spectrometer
        class RTLSDRSpectrometer
        class USRPSpectrometer
        class CallistoSpectrometer
        class SKARABSpectrometer
        class GNURADIOSpectrometer
Spectrometer <|.. RTLSDRSpectrometer
Spectrometer <|.. USRPSpectrometer
Spectrometer <|.. CallistoSpectrometer
Spectrometer <|.. SKARABSpectrometer
Spectrometer <|.. GNURADIOSpectrometer
      }
Backend o-- Spectrometer
      package "Sensor" {
        class HWSensor
        class EnvironmentSensor
        class SystemSensor
Sensor <|.. HWSensor
Sensor <|.. EnvironmentSensor
Sensor <|.. SystemSensor

      }

      class Controller
Backend --> Controller
Frontend--> Controller
"Sensor" --> Controller
RadioTelescope o-- Frontend
RadioTelescope o-- Backend
    }

  package "Source" {
    abstract class Source {

    +position()
    +flux()
    }


    class LocalSource

    class RadioSource

    class ExtendedSource

    class Sun
    class Moon
    class Planet
    class EarthSatellite
    class CatalogSource
class DummySource

class FluxModel

    Source <|-- LocalSource
    Source <|-- RadioSource
    Source <|-- ExtendedSource

    LocalSource <|-- Sun
    LocalSource <|-- Moon
    LocalSource <|-- Planet
    LocalSource <|-- EarthSatellite

    RadioSource <|-- CatalogSource
  }


  package "Observation" {

  class Observation <<AggregateRoot>>

  class ObservationPlanning
  class ObservationSession
  class ObservationSimulation
  class Target
  class Track
class Flux

  Observation *-- ObservationPlanning
  Observation *-- ObservationSession
  Observation *-- Track
Observation *-- Flux
  Observation --> Source

  }



package "DataProduct" {

abstract class DataProduct <<AggregateRoot>> {

+id:UUID

+metadata:Metadata

+provenance:Provenance

}


class Metadata {

+observation_id:UUID

+instrument_id:UUID

+frequency_range:FrequencyRange

+time_range:TimeRange

+tags:list[str]

}


class Provenance {

+created_at:datetime

+software_version:str

+processing_steps:list[str]

}


abstract class Payload


class RawData {

+data:bytes|ndarray

+sampling_rate:float

+encoding:str

+dimensions:tuple
}


class TOD

class IQData

class AstroEvent

class Spectrum

class CalibrationData

class CalibratedData

class ImageCube

class SkyMap

class SensorData


DataProduct *-- Metadata

DataProduct *-- Provenance

DataProduct *-- Payload


Payload <|-- RawData

RawData <|-- TOD
RawData <|-- IQData
RawData <|-- CalibrationData

Payload <|-- Spectrum
Payload <|-- CalibratedData
Payload <|-- ImageCube
Payload <|-- SkyMap
Payload <|-- SensorData
Payload <|-- AstroEvent
}


  package "Workflow" {

  class Workflow <<AggregateRoot>>

  class Pipeline
  class Step

  Workflow *-- Pipeline
  Pipeline *-- Step

  }


  package "Execution" {

  class Task

  class Scheduler

  class Worker

  Step --> Task : generates

  Scheduler --> Task

  Worker --> Task

  }

package "Shared" {
  class Context {

+science:ScienceContext

+execution:ExecutionContext

}


class ScienceContext {

+observation_id:UUID

+session_id:UUID

+target_id:UUID

+telescope_id:UUID

}


class ExecutionContext {

+workflow_id:UUID

+task_id:UUID

+worker_id:UUID

+correlation_id:UUID

}


Context *-- ScienceContext
Context *-- ExecutionContext



}




@endum
```
