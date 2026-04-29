# RadioHorn

## Descrição

Este repositório tem por objetivos:

1. apresentar os princípios de radioastronomia
2. Abrigar o código para o funcionamento da minicorneta
    1. Frontend: interface acessível via web com funcionalidades para
        - planejar observação
        - controlar o hardware e software para observação
        - visualizar dados offline
        - visualizar dados em real-time
    2. Backend: rodando em máquina local com deploy de payload para raspberry, controla os sistemas de aquisição de dados:
        - controle dos dispositivos (raspberry + computador auxiliar, caso disponível)
        - controle de gnuradio flow para aquisição de dados, com salvamento, streaming e calibração.

## Frontend

1. Conexão com backend fornece posição, data e hora local e altitude e azimute. Na ausência de sensor acelerometro, aceita entrada manual de apontamento.
2. Entradas de datas inicial e final permite planejar experiencia, como em [planning](notebooks/01_Planning.ipynb)
3. Aba "Observação" solicita ao backend informações disponíveis para rodar o sistema, presença do raspberry, conectividade, sensores e lista possibilidades de arquivos gnuradio para serem usados em widget selecionável.
4. É possível determinar tempo para aquisição de dados ou deixar rodando non-stop.
5. Aba "Visualização de Dados" permite selecionar uma origem e um caminho (com IP) onde serão buscados os arquivos hdf5.
6. Caixa de seleção múltipla permite selecionar os arquivos ou utilizar filtros para a seleção (tempo inicial, final, banda de frequencia, modo "SKY" ou "CALIBRATION")
7. Painel com visualização do waterfall obtido, permitindo zoom, pan.
8. Opçoes de manipulação:
    - subtract baseline
    - subtract calibration
    - resample temporal
    - resample de frequencia
9. Modo "Real Time" faz a mesma coisa, mas automaticamente plot os arquivos hdf5 que aparecerem no modo "SKY" e exibe lista dos modos "CALIBRATION" para serem utilizados no substract. Se mais de um arquivo de calibration for selecionado, toma a média deles antes de aplicar a subtraction.
10. Na aba "Real Time", pode consumir o stream de dados do raspberry para visualizar

## Backend

1. Controla a execução de um flow gnuradio em outra thread
2. Carrega configuração dos parâmetros da observação via toml
3. Configura os parametros necessários
4. Permite testar o rtlsdr
5. Recebe os dados do stream ZMQ do raspberry
6. Salva os dados em hdf5
7. Envia os dados hdf5 pra google drive configurado
8. Responde ao frontend

# DDD

## Objetivo desta fase

Fechar contratos de domínio e aplicação para permitir trabalho paralelo com segurança entre times
(frontend, backend, aquisição, dados e visualização), minimizando ambiguidades de integração.

Referência de schemas congelados: [01_contracts_v1.md](01_contracts_v1.md).

## Bounded Contexts (primeira versão)

### 1) `observation_planning`
- Responsável por janelas de observação, modos, alvos e parâmetros de experimento.
- Entidades principais: `ObservationSession`, `ObservationWindow`, `AcquisitionMode`.

### 2) `acquisition_control`
- Responsável por ciclo de vida do espectrômetro e fluxo GNU Radio/UHD/RTL-SDR.
- Entidades principais: `SpectrometerConfig`, `AcquisitionState`, `FlowgraphRun`.

### 3) `spectral_data`
- Responsável por ingestão, persistência e leitura de dados (`HDF5` + metadados).
- Entidades principais: `SpectrumFrame`, `WaterfallChunk`, `CalibrationSet`, `RfiMask`.

### 4) `pointing_and_coords`
- Responsável por apontamento (manual/sensor), transformações astronômicas e trilha do feixe.
- Entidades principais: `PointingSample`, `AltAz`, `GalacticCoord`, `SiteLocation`.

### 5) `realtime_view`
- Responsável por consumo de stream e projeções para UI (waterfall, slices, lightcurve, telemetria).
- Entidades principais: `ViewerState`, `RealtimeBuffer`, `SelectionCursor`.

## Linguagem ubíqua (v1)

- **Observation Session**: sessão completa de aquisição planejada.
- **Mode**: `SKY` ou `CALIBRATION`.
- **Frame**: um espectro em um timestamp.
- **Chunk**: lote de frames para escrita/stream.
- **Pointing**: amostra instantânea de alt/az (e derivados galácticos).
- **Calibration Set**: conjunto hot/cold ou referência usada para correção.

## Contratos prioritários (contract-first)

### Contrato A — `SpectrometerControlPort` (aplicação)
Define comandos síncronos para controle do instrumento.

- `test_spectrometer() -> HealthReport`
- `configure_spectrometer(config: SpectrometerConfig) -> Ack`
- `start_acquisition(mode: AcquisitionMode) -> RunId`
- `stop_acquisition(run_id: RunId) -> Ack`
- `set_mode(mode: AcquisitionMode) -> Ack`

### Contrato B — `AcquisitionStreamPort` (evento/stream)
Define envelope único para stream realtime e batch.

- Evento `SpectrumFrameEvent`
    - `run_id`, `timestamp_utc`, `mode`, `freq_axis_hz`, `power`, `sample_rate_hz`
    - `pointing_alt_deg`, `pointing_az_deg`
    - `metadata_checksum`, `sequence`

### Contrato C — `SpectralRepositoryPort` (persistência)
Define escrita/leitura sem acoplamento direto ao driver de armazenamento.

- `append_frame(frame: SpectrumFrame) -> None`
- `append_chunk(chunk: WaterfallChunk) -> None`
- `read_by_time_range(start, end, mode) -> xarray.Dataset`
- `read_calibration(session_id) -> CalibrationSet`
- `store_rfi_mask(run_id, mask: RfiMask) -> None`

### Contrato D — `PointingProviderPort` (coordenação)
Fonte única para apontamento, com fallback manual.

- `get_current_pointing() -> PointingSample`
- `get_pointing_series(start, end) -> list[PointingSample]`
- `set_manual_pointing(alt_deg, az_deg) -> Ack`

### Contrato E — `ViewerQueryPort` (read-model para frontend)
Modelo de leitura estável para evitar dependência interna da UI.

- `get_waterfall_view(query) -> WaterfallViewModel`
- `get_spectrum_slice(query) -> SpectrumViewModel`
- `get_lightcurve(query) -> LightcurveViewModel`
- `get_galactic_track(query) -> GalacticTrackViewModel`

## Anti-corruption e infraestrutura

- Adaptadores externos (GNU Radio, ZMQ, HDF5, sensores) ficam em `infrastructure`.
- Domínio não conhece `h5py`, `zmq` ou detalhes de driver.
- Conversão para formatos externos ocorre em `adapters` (entrada/saída).

## Plano inicial de implementação (seguro para paralelismo)

### Sprint 1 — Fechamento dos contratos
1. Publicar schemas tipados (Pydantic/SQLModel) de todos os contratos A–E.
2. Versionar contrato (`contract_version`) em eventos e metadados HDF5.
3. Definir erros de domínio padronizados (`DomainError`, `ValidationError`, `DeviceUnavailable`).

### Sprint 2 — Stubs e testes de contrato
1. Implementar stubs dos ports (fake/in-memory).
2. Criar testes de contrato por porta (consumer-driven quando possível).
3. Validar compatibilidade entre backend e frontend com dados sintéticos.

### Sprint 3 — Adaptadores reais
1. Conectar `SpectrometerControlPort` ao runner GNU Radio.
2. Conectar `SpectralRepositoryPort` ao HDF5Writer/HDF5Reader.
3. Conectar `PointingProviderPort` a sensor + fallback manual.

## Definition of Done para “contrato fechado”

- Schema tipado e documentado.
- Teste de contrato passando.
- Exemplo mínimo de payload aceito/rejeitado.
- Versionamento explícito.
- Semântica de erro definida e coberta por teste.

## Riscos conhecidos e mitigação

- **Risco:** código legado com contratos divergentes.
    - **Mitigação:** camada anti-corruption + adapters de compatibilidade temporária.
- **Risco:** UI acoplada ao formato interno.
    - **Mitigação:** `ViewerQueryPort` como read-model canônico.
- **Risco:** evolução de metadados quebrar leitura histórica.
    - **Mitigação:** `contract_version` + migrações de schema.


### TECHSTACK

- Persistencia de dados com POsGreSQL via SQLMODEL
- Modelagem com SQLModel e Pydantic
- Formato de dados com HDF5 em modelo semelhante ao SDHDF da CSIRO
- GNURADIO controla rtlsdr e envia stream ZMQ
- Dados 

## Convencoes
- Use nomes em `snake_case` para modulos, funcoes e arquivos.
- Arquivos com primeira linha indicando caminho
- Documentação de modulo com docstric no nível de modulo, informando caminho do arquivo, breve descrição, copyright BINGO Collaboration, last modified
- codigo com classe e funções públicas documentadas e com anotação de tipos primitivos
- comentários inline onde justificável e, principalmente, em qualquer função privada não trivial (curto)
multidimensionais e metadatos com XARRAY + DASK
- Visualização com Holoviews + Panel

