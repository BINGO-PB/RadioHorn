<!-- /home/lbarosi/CODE/Minihorn/content/02_main/03_Coding/01_Design/01_contracts_v1.md -->
# Contratos v1 (Schemas Congelados)

Status: **draft para congelamento**  
Escopo: `observation_planning`, `acquisition_control`, `spectral_data`, `pointing_and_coords`, `realtime_view`  
Compatível com: `00_intro.md`

## Objetivo

Definir os **schemas mínimos e estáveis** para permitir trabalho paralelo seguro entre frontend, backend e dados.

Critério de “congelado”: campo, tipo e semântica não mudam sem bump de versão de contrato.

## Regras de versionamento de contrato

- Todo payload de comando/evento/query deve carregar `contract_version`.
- Formato inicial: `"1.0.0"`.
- Mudanças compatíveis (adição opcional): `1.0.x`.
- Mudanças incompatíveis (remoção/renomeação/tipo): `2.0.0`.

## Tipos base (congelados)

### Enum `AcquisitionMode`

- `"SKY"`
- `"CALIBRATION"`

### Schema `Ack`

- `ok: bool`
- `message: str`
- `timestamp_utc: str` (ISO-8601 UTC)
- `contract_version: str`

### Schema `DomainError`

- `error_code: str` (ex.: `DEVICE_UNAVAILABLE`, `INVALID_CONFIG`)
- `message: str`
- `details: dict[str, object]`
- `timestamp_utc: str`
- `contract_version: str`

### Schema `HealthReport`

- `ok: bool`
- `device_connected: bool`
- `driver: str` (ex.: `rtl-sdr`, `uhd`)
- `sample_rates_hz: list[float]`
- `gains_db: list[float]`
- `timestamp_utc: str`
- `contract_version: str`

### Schema `SpectrometerConfig`

- `center_freq_hz: float` (obrigatório)
- `sample_rate_hz: float` (obrigatório)
- `gain_db: float` (obrigatório)
- `fft_size: int` (obrigatório)
- `integration_count: int` (obrigatório)
- `device_args: str | None`
- `antenna: str | None`
- `output_path: str`
- `contract_version: str`

Validações mínimas:
- `center_freq_hz > 0`
- `sample_rate_hz > 0`
- `fft_size` potência de 2
- `integration_count >= 1`

## Contrato A — `SpectrometerControlPort`

### `test_spectrometer()`

Resposta de sucesso: `HealthReport`  
Resposta de erro: `DomainError`

### `configure_spectrometer(config: SpectrometerConfig)`

Resposta de sucesso: `Ack`  
Resposta de erro: `DomainError`

### `start_acquisition(mode: AcquisitionMode)`

Resposta de sucesso:
- `run_id: str`
- `started_at_utc: str`
- `mode: AcquisitionMode`
- `contract_version: str`

### `stop_acquisition(run_id: str)`

Resposta de sucesso: `Ack`

### `set_mode(mode: AcquisitionMode)`

Resposta de sucesso: `Ack`

## Contrato B — `AcquisitionStreamPort`

### Evento `SpectrumFrameEvent` (congelado)

- `event_type: "SpectrumFrameEvent"`
- `contract_version: str`
- `run_id: str`
- `sequence: int` (monótono por `run_id`)
- `timestamp_utc: str`
- `mode: AcquisitionMode`
- `freq_axis_hz: list[float]`
- `power: list[float]`
- `sample_rate_hz: float`
- `pointing_alt_deg: float | None`
- `pointing_az_deg: float | None`
- `metadata_checksum: str` (sha256)

Invariantes:
- `len(freq_axis_hz) == len(power)`
- `sequence >= 0`
- `timestamp_utc` sempre UTC

## Contrato C — `SpectralRepositoryPort`

### `append_frame(frame: SpectrumFrame)`

`SpectrumFrame`:
- `run_id: str`
- `timestamp_utc: str`
- `mode: AcquisitionMode`
- `freq_axis_hz: list[float]`
- `power: list[float]`
- `pointing_alt_deg: float | None`
- `pointing_az_deg: float | None`
- `contract_version: str`

Retorno: `None` (lança `DomainError` em falha)

### `append_chunk(chunk: WaterfallChunk)`

`WaterfallChunk`:
- `run_id: str`
- `start_sequence: int`
- `end_sequence: int`
- `frames: list[SpectrumFrame]`
- `contract_version: str`

### `read_by_time_range(start_utc: str, end_utc: str, mode: AcquisitionMode | None)`

Retorno:
- `dataset_ref: str` (ponte para objeto em memória/processo)
- `frame_count: int`
- `contract_version: str`

### `read_calibration(session_id: str)`

Retorno `CalibrationSet`:
- `session_id: str`
- `hot_ref: list[float] | None`
- `cold_ref: list[float] | None`
- `created_at_utc: str`
- `contract_version: str`

### `store_rfi_mask(run_id: str, mask: RfiMask)`

`RfiMask`:
- `method: "MAD"`
- `threshold_sigma: float`
- `flagged_channels: list[int]`
- `timestamp_utc: str`
- `contract_version: str`

## Contrato D — `PointingProviderPort`

### Schema `PointingSample`

- `timestamp_utc: str`
- `alt_deg: float`
- `az_deg: float`
- `gal_l_deg: float | None`
- `gal_b_deg: float | None`
- `source: "sensor" | "manual"`
- `contract_version: str`

### Operações

- `get_current_pointing() -> PointingSample`
- `get_pointing_series(start_utc: str, end_utc: str) -> list[PointingSample]`
- `set_manual_pointing(alt_deg: float, az_deg: float) -> Ack`

## Contrato E — `ViewerQueryPort`

### `get_waterfall_view(query)`

`WaterfallQuery`:
- `run_id: str`
- `start_utc: str | None`
- `end_utc: str | None`
- `resample_time: str | None` (ex.: `"1s"`, `"5s"`)
- `resample_freq_hz: float | None`
- `subtract_baseline: bool`
- `subtract_calibration: bool`
- `contract_version: str`

`WaterfallViewModel`:
- `time_axis_utc: list[str]`
- `freq_axis_hz: list[float]`
- `power_2d: list[list[float]]`
- `meta: dict[str, object]`
- `contract_version: str`

### `get_spectrum_slice(query)`

`SpectrumSliceQuery`:
- `run_id: str`
- `timestamp_utc: str`
- `smoothing_sigma: float | None`
- `subtract_baseline: bool`
- `contract_version: str`

`SpectrumViewModel`:
- `freq_axis_hz: list[float]`
- `power: list[float]`
- `rfi_flagged_idx: list[int]`
- `contract_version: str`

### `get_lightcurve(query)`

`LightcurveQuery`:
- `run_id: str`
- `freq_hz: float`
- `start_utc: str | None`
- `end_utc: str | None`
- `contract_version: str`

`LightcurveViewModel`:
- `time_axis_utc: list[str]`
- `power: list[float]`
- `contract_version: str`

### `get_galactic_track(query)`

`GalacticTrackQuery`:
- `run_id: str`
- `start_utc: str | None`
- `end_utc: str | None`
- `contract_version: str`

`GalacticTrackViewModel`:
- `l_deg: list[float]`
- `b_deg: list[float]`
- `time_axis_utc: list[str]`
- `current_idx: int`
- `contract_version: str`

## Exemplos mínimos de payload

### Exemplo: `start_acquisition`

```json
{
  "mode": "SKY",
  "contract_version": "1.0.0"
}
```

### Exemplo: `SpectrumFrameEvent`

```json
{
  "event_type": "SpectrumFrameEvent",
  "contract_version": "1.0.0",
  "run_id": "run_2026_04_29_0001",
  "sequence": 42,
  "timestamp_utc": "2026-04-29T18:12:22Z",
  "mode": "SKY",
  "freq_axis_hz": [1419000000.0, 1419004882.8],
  "power": [12.3, 12.7],
  "sample_rate_hz": 20000000.0,
  "pointing_alt_deg": 51.2,
  "pointing_az_deg": 122.1,
  "metadata_checksum": "3f9e4f..."
}
```

## Itens abertos (não congelados ainda)

- `dataset_ref` do repositório: string vs objeto serializável para API HTTP.
- Representação de `power_2d` para cargas grandes (JSON vs binário/Arrow).
- Política de compressão/compactação para stream realtime.
- Catálogo final de `error_code`.

## Próximo passo recomendado

Criar pacote de schemas em `src/radiohorn/contracts/` com validação Pydantic e testes de contrato (`tests/contracts/`), mantendo este documento como fonte semântica do domínio.
