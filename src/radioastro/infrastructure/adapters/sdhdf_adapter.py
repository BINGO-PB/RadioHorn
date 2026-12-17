"""Adaptador SDHDF: leitura e gravação incremental de observações.

O modelo de dados é o do :mod:`bingo_sdhdf` (SDHDF v4.0, variante BINGO). O
Minihorn não mantém um segundo formato: o antigo ``Beam_0/Band_0/...`` foi
substituído pelos caminhos canônicos ``beam_0/band_0/astronomy_data/*``.

Gravação
--------
``SdhdfRecorder`` segue o contrato do ``rfstream.Recorder``: abre uma vez,
grava cada bloco na chegada (nunca bufferiza a sessão inteira), recusa
sobrescrever sem ``overwrite`` e pode retomar um arquivo interrompido com
``resume``. A diferença é que o payload é o espectro integrado em SDHDF, não o
CU8 cru.

Leitura
-------
``SdhdfProvider`` devolve ``xarray.DataArray`` com dimensões ``(time,
frequency)``; o waterfall é exposto como ``dask.array`` para o Datashader não
carregar um arquivo de 24 h na memória.
"""

from __future__ import annotations

import logging
import socket
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import dask.array as da
import h5py
import numpy as np
import xarray as xr
from bingo_sdhdf import factory
from bingo_sdhdf.application.create import BandShape
from bingo_sdhdf.domain.data_model import DatasetNode, LazyDataset, SdhdfDocument

from radioastro import __version__ as MINIHORN_VERSION

BAND = "beam_0/band_0"
BAND_PARAMETERS_PATH = "beam_0/metadata/band_parameters"
DATA_PATH = f"{BAND}/astronomy_data/data"
TIME_PATH = f"{BAND}/astronomy_data/time"
FREQUENCY_PATH = f"{BAND}/astronomy_data/frequency"
HEADER_PATH = "metadata/primary_header"
HISTORY_PATH = "metadata/history"

PROCESS_NAME = "minihorn.acquire"

logger = logging.getLogger("radioastro.sdhdf")
"""Log da gravação SDHDF.

O Console filtra por origem, e a gravação não acontece no ``bingo_sdhdf`` (que
só fornece o ``factory``): sem este logger a aba mostrava rfstream e nada do
arquivo que estava sendo escrito.
"""

_ROWS_LOG_INTERVAL = 60
"""A cada quantas integrações o progresso da gravação entra no log."""


def _decode(value: Any) -> Any:
    """Decode numpy/HDF5 byte strings into ``str`` (recursively for scalars)."""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace").rstrip("\x00")
    if isinstance(value, np.bytes_):
        return value.tobytes().decode("utf-8", errors="replace").rstrip("\x00")
    return value


def _int_ou(valor: Any, padrao: int) -> int:
    """Contagem inteira tolerante a ``None``/``"N/A"``/texto do cabeçalho."""
    try:
        return int(valor)
    except (TypeError, ValueError):
        return int(padrao)


def _row_dict(data: Any, row: int = 0) -> dict[str, Any]:
    """Return one structured-array row as a plain ``dict``."""
    if data is None:
        return {}
    array = np.asarray(data)
    if array.dtype.names is None or array.size == 0:
        return {}
    return {name: _decode(array[name][row]) for name in array.dtype.names}


def _node_data(document: SdhdfDocument, path: str) -> Any:
    """Load a node's payload, materializing a ``LazyDataset`` if needed."""
    node = document.find(path)
    if not isinstance(node, DatasetNode):
        raise TypeError(f"{path} não é um dataset")
    data = node.data
    return data.load() if isinstance(data, LazyDataset) else data


def potencia_para_db(bloco: np.ndarray) -> np.ndarray:
    """Converte um bloco de potência linear (a unidade do SDHDF) em dB.

    O rfstream entrega potência linear e é assim que o arquivo é gravado; todo
    o resto do Minihorn (calibração, baseline, estatísticas do console) trabalha
    em dB. Canais não positivos ou não finitos viram ``NaN`` em vez de ``-inf``.

    A saída é ``float32`` como o arquivo: um espectrômetro de 4096 canais com
    horas de integrações já é grande o bastante para que o ``float64``
    intermediário dobrasse o pico de memória (valores em dB com 7 dígitos
    significativos são mais que suficientes).
    """
    valores = np.asarray(bloco, dtype=np.float32)
    with np.errstate(divide="ignore", invalid="ignore"):
        resultado = np.log10(valores).astype(np.float32, copy=False)
    resultado *= np.float32(10.0)
    resultado[~np.isfinite(valores) | (valores <= 0)] = np.nan
    return resultado


def _blocos_from_history(document: SdhdfDocument) -> list[dict[str, Any]]:
    """Blocos de aquisição por modo: (modo, primeira linha, linha final).

    O recorder grava ``modo=X`` ao abrir e ``integrations=N`` (acumulado) ao
    fechar; com isso é possível separar, no mesmo arquivo, o trecho de
    calibração (HOT/COLD) do trecho de astronomy (SKY).
    """
    try:
        rows = _node_data(document, HISTORY_PATH)
    except (KeyError, TypeError):
        return []
    array = np.asarray(rows)
    names = array.dtype.names or ()
    column = next((n for n in names if n.upper() == "PROCESS_ARGUMENTS"), None)
    if column is None:
        return []

    modo: str | None = None
    anterior = 0
    blocos: list[dict[str, Any]] = []
    for value in array[column]:
        for chunk in str(_decode(value) or "").split():
            if chunk.startswith("modo="):
                modo = chunk.split("=", 1)[1].upper()
            elif chunk.startswith("integrations="):
                try:
                    total = int(chunk.split("=", 1)[1])
                except ValueError:
                    continue
                if modo and total > anterior:
                    blocos.append({"modo": modo, "inicio": anterior, "fim": total})
                anterior = max(anterior, total)
    return blocos


def _modos_from_history(document: SdhdfDocument) -> list[str]:
    """Modos de observação registrados no histórico (ordem de aquisição)."""
    try:
        rows = _node_data(document, HISTORY_PATH)
    except (KeyError, TypeError):
        return []
    array = np.asarray(rows)
    names = array.dtype.names or ()
    column = next((n for n in names if n.upper() == "PROCESS_ARGUMENTS"), None)
    if column is None:
        return []
    modos: list[str] = []
    for value in array[column]:
        texto = str(_decode(value) or "")
        for chunk in texto.split():
            if chunk.startswith("modo="):
                modo = chunk.split("=", 1)[1].upper()
                if modo and modo != "NONE" and modo not in modos:
                    modos.append(modo)
    return modos


def _fonte_from_history(document: SdhdfDocument) -> str:
    """Extrai a fonte RF gravada em ``metadata/history`` (arguments=fonte=...)."""
    try:
        rows = _node_data(document, HISTORY_PATH)
    except (KeyError, TypeError):
        return "N/A"
    array = np.asarray(rows)
    names = array.dtype.names or ()
    column = next((n for n in names if n.upper() == "PROCESS_ARGUMENTS"), None)
    if column is None:
        return "N/A"
    for value in array[column]:
        text = _decode(value) or ""
        for chunk in str(text).split():
            if chunk.startswith("fonte="):
                return chunk.split("=", 1)[1] or "N/A"
    return "N/A"


def _header(document: SdhdfDocument) -> dict[str, Any]:
    """Metadata mapped to the keys the GUI already consumes."""
    header = _row_dict(_node_data(document, HEADER_PATH))
    band = _row_dict(_node_data(document, BAND_PARAMETERS_PATH))
    return {
        "operador": header.get("OBSERVER", "Não informado"),
        "antena": header.get("INSTRUMENT", header.get("RECEIVER", "Não informada")),
        "frequencia_central_mhz": band.get("CENTRE_FREQUENCY", "N/A"),
        "modo_observacao": header.get("CALIBRATION_MODE", "N/A"),
        "tempo_integracao_sec": band.get("REQUESTED_INTEGRATION_TIME", "N/A"),
        "utc_start": header.get("UTC_START"),
        "utc_end": header.get("UTC_END"),
        "status": header.get("OBSERVATION_STATUS"),
        "integracoes": band.get("NUMBER_OF_INTEGRATIONS"),
        "canais": band.get("NUMBER_OF_CHANNELS"),
        # Eixo 1 de ``astronomy_data/data``: um produto por polarização. O
        # padrão do esquema é 2, mas gravações antigas (e o nosso recorder)
        # trazem 1 — quem lê precisa saber quantos são para escolher.
        "produtos": _int_ou(band.get("NUMBER_OF_POLARISATIONS"), 1),
        "bins": _int_ou(band.get("NUMBER_OF_BINS"), 1),
        "fonte": _fonte_from_history(document),
        "modos": _modos_from_history(document),
        "blocos": _blocos_from_history(document),
        "raw": {**header, **band},
    }


class SdhdfProvider:
    """Read SDHDF observations as xarray objects."""

    def metadados(self, filepath: str | Path) -> dict[str, Any]:
        """Return the observation metadata (no waterfall is loaded)."""
        path = Path(filepath).expanduser()
        dados = _header(factory.read_sdhdf(path, lazy=True))
        # A forma do array é a verdade sobre os eixos: arquivos escritos por
        # outras ferramentas podem trazer ``NUMBER_OF_POLARISATIONS`` no
        # cabeçalho diferente do eixo 1 de ``data`` (visto num arquivo com 2
        # produtos e o cabeçalho dizendo 1).
        try:
            with h5py.File(path, "r") as handle:
                if DATA_PATH in handle:
                    forma = handle[DATA_PATH].shape
                    dados["integracoes"] = int(forma[0])
                    dados["produtos"] = int(forma[1])
                    dados["canais"] = int(forma[2])
                    dados["bins"] = int(forma[3])
        except OSError:  # arquivo em gravação/ilegível: fica o cabeçalho
            pass
        return dados

    def carregar_lazy(
        self,
        filepath: str | Path,
        *,
        produto: int = 0,
        binario: int = 0,
    ) -> xr.DataArray:
        """Return the waterfall as a lazy ``(time, frequency)`` DataArray in dB.

        O arquivo guarda potência linear (``astronomy_data/data``); a conversão
        para dB é feita aqui, por bloco e sob demanda, para que o painel, a
        calibração e a baseline recebam sempre a mesma unidade do gráfico ao
        vivo (``SpectrumSnapshot.power_db``).

        Args:
            filepath: arquivo SDHDF.
            produto: índice no eixo 1 de ``data`` (um produto por polarização).
                Arquivos com um único produto (o caso do nosso recorder) usam 0.
            binario: índice no eixo 3 (bins de fase); ``0`` no caso comum.

        Raises:
            ValueError: o arquivo não tem o conjunto de dados pedido, com a
                quantidade disponível na mensagem (o painel mostra isso ao
                usuário em vez de exibir um gráfico silenciosamente vazio).
        """
        path = Path(filepath).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")

        document = factory.read_sdhdf(path, lazy=True)
        attrs = self.metadados(path)

        handle = h5py.File(path, "r")
        if DATA_PATH not in handle:
            handle.close()
            raise KeyError(f"{path}: dataset SDHDF ausente em {DATA_PATH}")

        raw = handle[DATA_PATH]
        n_rows, n_products, n_channels, n_bins = raw.shape
        produto = int(produto)
        binario = int(binario)
        if not 0 <= produto < n_products:
            handle.close()
            raise ValueError(
                f"{path.name}: não há conjunto de dados {produto + 1} "
                f"(o arquivo tem {n_products}: escolha entre 0 e {n_products - 1})."
            )
        if not 0 <= binario < n_bins:
            handle.close()
            raise ValueError(f"{path.name}: não há binário {binario + 1} (o arquivo tem {n_bins}).")

        chunks = (max(1, min(256, n_rows)), 1, n_channels, 1)
        lazy = da.from_array(raw, chunks=chunks, lock=True)[:, produto, :, binario]
        # dB por bloco: mantém a leitura preguiçosa e a decimação do painel
        # (a média de canais no acúmulo continua sendo feita em dB, como antes).
        lazy = lazy.map_blocks(potencia_para_db, dtype=float)

        times = handle[TIME_PATH][:] if TIME_PATH in handle else np.arange(n_rows, dtype=float)
        if FREQUENCY_PATH in handle:
            freq_raw = handle[FREQUENCY_PATH][:]
            frequencies_mhz = np.asarray(
                freq_raw[-1] if freq_raw.ndim == 2 and freq_raw.shape[0] else freq_raw
            ).ravel()
        else:
            frequencies_mhz = np.zeros(n_channels, dtype=float)

        return xr.DataArray(
            data=lazy,
            dims=("time", "frequency"),
            coords={
                "time": np.asarray(times, dtype=float),
                "frequency": np.asarray(frequencies_mhz, dtype=float),
            },
            name="power_db",
            attrs={
                **attrs,
                "path": str(path),
                "sdhdf_version": document.version,
                "center_frequency": float(attrs.get("frequencia_central_mhz") or 0.0),
                "sample_rate": float(attrs["raw"].get("CHANNEL_WIDTH") or 0.0) * n_channels * 1e3,
                "unit": "dB",
                "stored_unit": "linear power",
                "produtos": int(n_products),
                "produto": produto,
                "bins": int(n_bins),
            },
        )

    def carregar(
        self,
        filepath: str | Path,
        *,
        produto: int = 0,
        binario: int = 0,
    ) -> xr.DataArray:
        """Return the waterfall eagerly (whole array in memory)."""
        return self.carregar_lazy(filepath, produto=produto, binario=binario).compute()

    def validar(self, filepath: str | Path) -> list[str]:
        """Return the SDHDF validation errors (empty when the file is valid)."""
        report = factory.validate_sdhdf(filepath)
        return [] if report.ok else [issue.message for issue in report.errors]

    def listar_arquivos(self, directory: str | Path) -> list[Path]:
        """List ``*.hdf``/``*.h5`` files, newest first."""
        root = Path(directory).expanduser()
        if not root.is_dir():
            return []
        files = [*root.glob("*.hdf"), *root.glob("*.h5")]
        return sorted(files, key=lambda item: item.stat().st_mtime, reverse=True)


class SdhdfRecorder:
    """Append-only SDHDF recorder for integrated spectra.

    The contract mirrors :class:`rfstream.Recorder`: open once, append each
    block as it arrives, refuse to overwrite unless asked, optionally resume an
    interrupted file, and always finish the session with ``UTC_END``.
    """

    def __init__(
        self,
        path: str | Path,
        *,
        channels: int,
        center_frequency_hz: float,
        sample_rate_hz: float,
        gain: float | None = None,
        polarizacoes: int = 1,
        metadata: Mapping[str, Any] | None = None,
        overwrite: bool = False,
        resume: bool = False,
        compression: str | None = "gzip",
    ) -> None:
        if channels <= 0:
            raise ValueError("channels deve ser positivo")
        if polarizacoes <= 0:
            raise ValueError("polarizacoes deve ser positivo")
        if overwrite and resume:
            raise ValueError("overwrite e resume são mutuamente exclusivos")
        self.path = Path(path).expanduser()
        if self.path.suffix not in {".hdf", ".hdf5", ".h5"}:
            self.path = self.path.with_suffix(".hdf")
        self.channels = int(channels)
        self.polarizacoes = int(polarizacoes)
        self.center_frequency_hz = float(center_frequency_hz)
        self.sample_rate_hz = float(sample_rate_hz)
        self.gain = gain
        self.metadata = dict(metadata or {})
        self.overwrite = overwrite
        self.resume = resume
        self.compression = compression
        self._opened = False
        self._rows_written = 0
        self._utc_start: datetime | None = None
        self._epoch: float = 0.0

    # -- lifecycle ---------------------------------------------------------

    def __enter__(self) -> SdhdfRecorder:
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close(status="aborted" if exc_type else "closed")

    def open(self, utc_start: str | None = None) -> Path:
        """Create (or resume) the SDHDF file and record provenance."""
        if self._opened:
            return self.path
        exists = self.path.exists()

        if self.resume:
            if not exists:
                raise FileNotFoundError(f"não há observação para retomar: {self.path}")
            # lazy=False fecha o handle: anexar exige o arquivo livre para escrita
            header = factory.read_sdhdf(self.path, lazy=False)
            self._utc_start = self._parse_utc(_header(header)["utc_start"])
            with h5py.File(self.path, "r") as handle:
                self._rows_written = int(handle[DATA_PATH].shape[0])
        else:
            if exists and not self.overwrite:
                raise FileExistsError(f"observação já existe: {self.path}")
            if exists:
                self.path.unlink()
            self._utc_start = self._parse_utc(utc_start) or datetime.now(UTC)
            factory.init_observation(
                self.path,
                metadata=self._build_metadata(self._utc_start),
                bands=1,
                beams=1,
                include_system=True,
                compression=self.compression,
                band_shape=BandShape(channels=self.channels, polarisations=self.polarizacoes),
            )
            factory.record_software_version(
                self.path,
                process=PROCESS_NAME,
                software="minihorn",
                description="Console científico Minihorn",
                version=MINIHORN_VERSION,
            )
            self._rows_written = 0

        # Registro de proveniência em toda abertura (inclusive anexando a um
        # arquivo existente, o que permite guardar calibração e astronomy no
        # mesmo HDF e ainda saber qual modo gerou cada bloco).
        factory.record_history(
            self.path,
            process=PROCESS_NAME,
            description=("Continuação da aquisição" if self.resume else "Início da aquisição"),
            arguments=(
                f"center={self.center_frequency_hz:.0f}Hz "
                f"sr={self.sample_rate_hz:.0f}Hz "
                f"fonte={self.metadata.get('fonte', 'desconhecida')} "
                f"modo={self.metadata.get('modo_observacao', 'SKY')}"
            ),
            host=socket.gethostname(),
        )

        self._epoch = self._utc_start.timestamp()
        self._opened = True
        logger.info(
            "SDHDF %s: %s · %d canais · %.3f MHz · %.3f MS/s · modo %s%s",
            "retomado" if self.resume else "criado",
            self.path.name,
            self.channels,
            self.center_frequency_hz / 1e6,
            self.sample_rate_hz / 1e6,
            self.metadata.get("modo_observacao", "SKY"),
            f" · {self._rows_written} integrações já no arquivo" if self._rows_written else "",
        )
        return self.path

    def append(
        self,
        power: np.ndarray,
        *,
        timestamps: Sequence[float],
        frequencies_hz: Sequence[float] | np.ndarray,
    ) -> int:
        """Append integrated rows; return total rows.

        ``power`` vem como ``(n, channels)`` (um produto, o caso do console
        atual) ou ``(n, polarisations, channels)`` quando o receptor entrega
        mais de um produto por integração.
        """
        if not self._opened:
            raise RuntimeError("chame open() antes de append()")
        bloco = np.asarray(power, dtype=np.float32)
        if bloco.ndim == 2:
            if self.polarizacoes != 1:
                raise ValueError(
                    f"power deve ter shape (n, {self.polarizacoes}, {self.channels}) "
                    f"para {self.polarizacoes} produtos, recebido {bloco.shape}"
                )
            bloco = bloco[:, np.newaxis, :]
        if bloco.ndim != 3 or bloco.shape[1:] != (self.polarizacoes, self.channels):
            raise ValueError(
                f"power deve ter shape (n, {self.polarizacoes}, {self.channels}), "
                f"recebido {bloco.shape}"
            )
        times = np.asarray(timestamps, dtype=float).ravel()
        if times.size != bloco.shape[0]:
            raise ValueError("um timestamp por integração é obrigatório")

        frequencies_mhz = np.asarray(frequencies_hz, dtype=float).ravel() / 1e6
        if frequencies_mhz.size != self.channels:
            raise ValueError(
                f"frequencies deve ter {self.channels} canais, recebido {frequencies_mhz.size}"
            )
        frequencies_2d = np.tile(frequencies_mhz, (bloco.shape[0], 1))

        factory.append_integrations(
            self.path,
            band=BAND,
            payload=bloco[:, :, :, np.newaxis],
            times_s=times - self._epoch,
            frequencies_mhz=frequencies_2d,
        )
        self._rows_written += bloco.shape[0]
        if self._rows_written % _ROWS_LOG_INTERVAL < bloco.shape[0]:
            # Sem isso o único sinal da gravação era o contador do painel; aqui
            # o Console mostra o arquivo crescendo em tempo real.
            logger.info(
                "SDHDF %s: %d integrações gravadas",
                self.path.name,
                self._rows_written,
            )
        return self._rows_written

    def close(self, *, status: str = "closed") -> None:
        """Stamp ``UTC_END``/status and close the session."""
        if not self._opened:
            return
        utc_end = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
        factory.finish_sdhdf(
            self.path,
            status=status,
            utc_end=utc_end,
            process=PROCESS_NAME,
            description="Fim da aquisição",
        )
        factory.record_history(
            self.path,
            process=PROCESS_NAME,
            description=f"Aquisição encerrada ({status})",
            arguments=f"integrations={self._rows_written}",
        )
        self._opened = False
        logger.info(
            "SDHDF %s: fechado (%s) com %d integrações",
            self.path.name,
            status,
            self._rows_written,
        )

    # -- introspection -----------------------------------------------------

    @property
    def rows_written(self) -> int:
        """Number of integrations appended by this recorder."""
        return self._rows_written

    @property
    def utc_start(self) -> datetime | None:
        """UTC instant used as the zero of the SDHDF time axis."""
        return self._utc_start

    # -- helpers -----------------------------------------------------------

    @staticmethod
    def _parse_utc(value: Any) -> datetime | None:
        if not value or str(value) in {"None", "0"}:
            return None
        text = str(value).replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
        return parsed.replace(tzinfo=parsed.tzinfo or UTC)

    def _build_metadata(self, utc_start: datetime) -> dict[str, Any]:
        band_low = (self.center_frequency_hz - self.sample_rate_hz / 2) / 1e6
        band_high = (self.center_frequency_hz + self.sample_rate_hz / 2) / 1e6
        instrument = str(self.metadata.get("antena", "Minihorn-01"))
        return {
            "project": {
                "PROJECT_NAME": "Minihorn",
                "PROJECT_DESCRIPTION": "Observação HI 21 cm com corneta Minihorn",
                "PROJECT_PI": "BINGO Collaboration",
            },
            "observation": {
                "OBSERVER": str(self.metadata.get("operador", "operador")),
                "OBSERVATION_TYPE": "TRACK",
                "CALIBRATION_MODE": str(self.metadata.get("modo_observacao", "SKY")),
                "INSTRUMENT": instrument,
                "RECEIVER": instrument,
                "TELESCOPE": "Minihorn",
                "PROJECT_ID": "MINIHORN",
                "UTC_START": utc_start.strftime("%Y-%m-%dT%H:%M:%S"),
                "UTC_END": "None",
                "NUMBER_OF_BEAMS": 1,
            },
            "instrument": {
                "NAME": instrument,
                "MODEL": "SDR",
                "FFT_LENGTH": self.channels,
                "CHANNEL_BANDWIDTH": self.sample_rate_hz / self.channels / 1e3,
                "DUMP_TIME": self.metadata.get("tempo_integracao_sec", 1.0),
            },
            "receiver": {
                "RECEIVER_NAME": instrument,
                "NUMBER_OF_FEEDS": 1,
                "NUMBER_OF_POLARISATIONS": 1,
            },
            "telescope": {"TELESCOPE_TYPE": "transit"},
            "band": {
                "LABEL": "HI",
                "CENTRE_FREQUENCY": self.center_frequency_hz / 1e6,
                "LOW_FREQUENCY": band_low,
                "HIGH_FREQUENCY": band_high,
                "NUMBER_OF_CHANNELS": self.channels,
                "NUMBER_OF_POLARISATIONS": 1,
                "POLARISATION_TYPE": "XX",
                "REQUESTED_INTEGRATION_TIME": self.metadata.get("tempo_integracao_sec", 1.0),
                "NUMBER_OF_BINS": 1,
                "CHANNEL_WIDTH": self.sample_rate_hz / self.channels / 1e3,
            },
        }


#: Backwards-compatible name used by the history panel.
HDF5Provider = SdhdfProvider
