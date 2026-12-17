"""Leitura do levantamento LAB de HI (FITS) com convolução pelo feixe.

O cubo do levantamento LAB (Kalberla et al. 2005) guarda, para cada pixel do
céu, um espectro de 21 cm em temperatura de brilho. A simulação precisa de um
valor por canal para o **ponto apontado**, já suavizado pela resposta da antena:
o que se faz aqui é converter ``(l, b)`` em pixel, ler só a vizinhança que o
feixe alcança (memmap, sem carregar 1 GB de cubo) e somar os pixels com peso
gaussiano.

O mesmo leitor serve para qualquer cubo FITS com eixos celestes + espectrais
(LAB completo, recortes, cubos de teste): a ordem dos eixos e a unidade
espectral vêm do WCS.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from radioastro.domain.shared.paths import get_data_dir
from radioastro.domain.simulation.models import (
    FeixeGaussiano,
    frequencia_para_velocidade,
)

ARQUIVO_LAB = "lab_hi.fits"
"""Nome do cubo FITS (levantamento completo) dentro de ``data/surveys``."""

PASTA_HEALPIX = "lab_healpix"
"""Pasta com o levantamento LAB em mapas HEALPix (um FITS por velocidade)."""

ARQUIVO_HEALPIX = "lab_healpix.tar.bz2"
"""Arquivo compactado distribuído pelo LAMBDA (NASA)."""

VARIAVEL_AMBIENTE = "MINIHORN_LAB_CUBE"
"""Variável que aponta para o cubo LAB já baixado (sobrepõe o caminho padrão)."""

URL_LAB_HEALPIX = "https://lambda.gsfc.nasa.gov/data/foregrounds/HI/lab_healpix.tar.bz2"
"""Fonte padrão: mapas HEALPix do LAB, empacotados pelo LAMBDA (≈140 MB)."""

_URLS_LAB = (
    # LAMBDA (NASA): pacote HEALPix, menor e com um arquivo por velocidade.
    URL_LAB_HEALPIX,
    # CDS Strasbourg: levantamento LAB (VIII/76). Arquivo único, ~1,2 GB.
    "https://cdsarc.cds.unistra.fr/ftp/VIII/76/labhi.fit",
)

_CAMPOS_DE_VELOCIDADE = ("VELO", "VOPT", "VRAD", "FELO", "FREQ", "FREQ-LSR", "WAVE")


def caminho_do_cubo() -> Path:
    """Caminho do cubo FITS em uso (variável de ambiente ou ``data/surveys``)."""
    env = os.environ.get(VARIAVEL_AMBIENTE)
    return Path(env).expanduser() if env else get_data_dir() / "surveys" / ARQUIVO_LAB


def pasta_healpix() -> Path:
    """Pasta dos mapas HEALPix extraídos (``data/surveys/lab_healpix``)."""
    return get_data_dir() / "surveys" / PASTA_HEALPIX


def cubo_disponivel() -> bool:
    """Diz se há algum catálogo LAB utilizável no disco."""
    caminho = caminho_do_cubo()
    if caminho.is_file() and caminho.stat().st_size > 0:
        return True
    pasta = pasta_healpix()
    return pasta.is_dir() and any(pasta.rglob("*.fits"))


def baixar_cubo_lab(
    destino: str | Path | None = None,
    *,
    url: str | None = None,
    timeout: float = 120.0,
    forcar: bool = False,
) -> Path:
    """Baixa o levantamento LAB (mapas HEALPix) e extrai em ``data/surveys``.

    A fonte padrão é o pacote do LAMBDA (≈140 MB, um FITS por velocidade) — bem
    menor que o cubo FITS completo do CDS. O download vai para um ``.parcial`` e
    só é renomeado no fim, para um arquivo interrompido não passar por válido.

    Args:
        destino: pasta de dados (padrão ``data/surveys``).
        url: endereço alternativo (ex.: o cubo FITS do CDS).
        timeout: tempo máximo de espera por resposta do servidor.
        forcar: baixa de novo mesmo se o catálogo já estiver presente.

    Returns:
        Pasta com os mapas (ou o próprio arquivo, quando ``url`` é um FITS solto).

    Raises:
        RuntimeError: o endereço não respondeu; a mensagem explica como baixar
            manualmente e apontar ``MINIHORN_LAB_CUBE``.
    """
    import requests

    base = Path(destino).expanduser() if destino else get_data_dir() / "surveys"
    base.mkdir(parents=True, exist_ok=True)
    if cubo_disponivel() and not forcar and url is None:
        return pasta_healpix() if pasta_healpix().is_dir() else caminho_do_cubo()

    endereco = url or URL_LAB_HEALPIX
    alvo = base / Path(endereco).name
    parcial = alvo.with_suffix(alvo.suffix + ".parcial")

    try:
        with requests.get(endereco, stream=True, timeout=timeout) as resposta:
            resposta.raise_for_status()
            with parcial.open("wb") as arquivo:
                for bloco in resposta.iter_content(chunk_size=1 << 20):
                    if bloco:
                        arquivo.write(bloco)
        parcial.replace(alvo)
    except Exception as exc:
        parcial.unlink(missing_ok=True)
        raise RuntimeError(
            "Não foi possível baixar o catálogo LAB "
            f"({endereco}: {exc}). Baixe manualmente e salve em {base} "
            f"(ou aponte {VARIAVEL_AMBIENTE} para o arquivo)."
        ) from exc

    return _extrair_se_preciso(alvo)


def _extrair_se_preciso(arquivo: Path) -> Path:
    """Extrai um ``.tar.bz2`` do LAB e devolve a pasta com os mapas."""
    import tarfile

    if arquivo.suffixes[-2:] != [".tar", ".bz2"]:
        return arquivo
    destino = arquivo.parent / PASTA_HEALPIX
    destino.mkdir(parents=True, exist_ok=True)
    with tarfile.open(arquivo, "r:bz2") as pacote:
        pacote.extractall(destino, filter="data")
    return destino


def _indice_do_eixo(ctypes: list[str], prefixos: tuple[str, ...]) -> int | None:
    """Índice do eixo cujo ``CTYPE`` começa com algum dos prefixos."""
    for indice, ctype in enumerate(ctypes):
        if any(ctype.upper().startswith(prefixo) for prefixo in prefixos):
            return indice
    return None


class LabHICube:
    """Cubo FITS de HI acessado por recortes (memmap) e suavizado pelo feixe."""

    def __init__(self, caminho: str | Path | None = None) -> None:
        from astropy.io import fits
        from astropy.wcs import WCS

        self.caminho = Path(caminho).expanduser() if caminho else caminho_do_cubo()
        if not self.caminho.is_file():
            raise FileNotFoundError(
                f"cubo HI não encontrado em {self.caminho}: baixe o levantamento LAB "
                f"({ARQUIVO_LAB}) para data/surveys ou aponte {VARIAVEL_AMBIENTE}"
            )

        # memmap: só o recorte pedido é lido do disco (o cubo inteiro tem ~1 GB)
        self._hdu = fits.open(self.caminho, memmap=True, lazy_load_hdus=True)
        spectral = None
        for hdu in self._hdu:
            if getattr(hdu, "data", None) is None or hdu.data.ndim < 3:
                continue
            wcs = WCS(hdu.header)
            if _indice_do_eixo(list(wcs.wcs.ctype), _CAMPOS_DE_VELOCIDADE) is not None:
                spectral = (hdu, wcs)
                break
        if spectral is None:
            self._hdu.close()
            raise ValueError(f"{self.caminho}: nenhum cubo com eixo espectral encontrado")

        self._dados_hdu, self._wcs = spectral
        ctypes = [str(ctype).upper() for ctype in self._wcs.wcs.ctype]
        self._eixo_espectral = _indice_do_eixo(ctypes, _CAMPOS_DE_VELOCIDADE)
        assert self._eixo_espectral is not None
        self._eixos_celestes = [i for i in range(self._wcs.naxis) if i != self._eixo_espectral]

        # Dados reordenados para (espectral, y, x): o recorte fica trivial.
        ordem = [self._eixo_espectral, *self._eixos_celestes]
        self._dados = self._dados_hdu.data
        if self._dados.ndim > 3:  # cubos com eixo extra (Stokes): usa o primeiro
            eixo_extra = next(i for i in range(self._dados.ndim) if i not in set(ordem))
            self._dados = np.take(self._dados, 0, axis=eixo_extra)
            ordem = [min(i, self._dados.ndim - 1) for i in ordem]
        self._ordem = tuple(ordem)

        self._wcs_celeste = self._wcs.celestial
        self._escala_deg = self._escala_angular_deg(self._wcs_celeste)
        self._velocidades = self._eixo_de_velocidade()

    # -- eixos -------------------------------------------------------------

    @staticmethod
    def _escala_angular_deg(wcs_celeste) -> float:
        """Tamanho do pixel celeste em graus (média dos dois eixos)."""
        try:
            escalas = np.abs([float(valor) for valor in wcs_celeste.wcs.cdelt[:2]])
            return float(np.mean(escalas)) or 0.1
        except Exception:
            return 0.1

    def _eixo_de_velocidade(self) -> np.ndarray:
        """Velocidades (km/s, convenção de rádio) de cada canal do cubo."""
        n_canais = self._dados.shape[0]
        spectral = self._wcs.spectral
        try:
            valores = []
            for canal in range(n_canais):
                amostra = [0] * self._wcs.naxis
                amostra[self._eixo_espectral] = canal
                referencia = [amostra[i] if i >= 0 else 0 for i in range(self._wcs.naxis)]
                valores.append(0)
            # ``all_pix2world`` espera uma coordenada por eixo; monta as outras
            # com o valor de referência e lê só a espectral.
            outras = [0.0 if i != self._eixo_espectral else 0.0 for i in range(self._wcs.naxis)]
            pixels = np.zeros((n_canais, self._wcs.naxis))
            pixels[:, self._eixo_espectral] = np.arange(n_canais)
            espectrais = spectral.all_pix2world(pixels[:, self._eixo_espectral], 0)
        except Exception:
            espectrais = None

        if espectrais is not None:
            valor, unidade = espectrais
            unidade_txt = str(getattr(spectral.wcs, "cunit", [""])[0] or "").lower()
            valores = np.asarray(valor, dtype=float)
            ctype = str(self._wcs.wcs.ctype[self._eixo_espectral]).upper()
            if unidade_txt in {"hz", "mhz", "ghz"} or ctype.startswith(("FREQ", "FELO")):
                fator = {"hz": 1e-6, "mhz": 1.0, "ghz": 1e3}.get(unidade_txt, 1e-6)
                return frequencia_para_velocidade(valores * fator)
            if unidade_txt in {"m/s", "m s-1", "m.s-1"}:
                return valores * 1e-3
            return valores

        # Fallback linear: CRVAL + (i - CRPIX) * CDELT
        crval = float(self._wcs.wcs.crval[self._eixo_espectral])
        crpix = float(self._wcs.wcs.crpix[self._eixo_espectral])
        cdelt = float(self._wcs.wcs.cdelt[self._eixo_espectral])
        return crval + (np.arange(n_canais) - (crpix - 1.0)) * cdelt

    @property
    def resolucao_deg(self) -> float:
        """Tamanho do pixel celeste em graus."""
        return self._escala_deg

    @property
    def n_canais(self) -> int:
        return int(self._dados.shape[0])

    # -- espectro ----------------------------------------------------------

    def _pixel_central(self, l_deg: float, b_deg: float) -> tuple[int, int] | None:
        """Converte ``(l, b)`` galácticos no pixel ``(x, y)`` do cubo."""
        import astropy.units as u
        from astropy.coordinates import SkyCoord

        alvo = SkyCoord(l=l_deg * u.deg, b=b_deg * u.deg, frame="galactic")
        ctype = " ".join(str(c) for c in self._wcs_celeste.wcs.ctype).upper()
        if "GLON" in ctype or "GLAT" in ctype:
            mundo = alvo
        else:
            mundo = alvo.transform_to("icrs")
        try:
            x, y = self._wcs_celeste.all_world2pix(
                mundo.spherical.lon.deg, mundo.spherical.lat.deg, 0
            )
        except Exception:
            return None
        if not (np.isfinite(x) and np.isfinite(y)):
            return None
        return int(round(float(x))), int(round(float(y)))

    def espectro(
        self,
        *,
        l_deg: float,
        b_deg: float,
        feixe: FeixeGaussiano,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Espectro em ``(l, b)`` já suavizado pelo feixe gaussiano."""
        centro = self._pixel_central(l_deg, b_deg)
        n_y, n_x = self._dados.shape[1], self._dados.shape[2]
        if centro is None:
            return self._velocidades, np.full(self.n_canais, np.nan)

        # Recorte do tamanho do feixe, com pelo menos 3 pixels de lado.
        raio_px = max(1, int(np.ceil(feixe.raio_util_deg / max(self._escala_deg, 1e-6))))
        x0 = max(0, centro[0] - raio_px)
        x1 = min(n_x, centro[0] + raio_px + 1)
        y0 = max(0, centro[1] - raio_px)
        y1 = min(n_y, centro[1] + raio_px + 1)
        if x1 <= x0 or y1 <= y0:
            return self._velocidades, np.full(self.n_canais, np.nan)

        bloco = np.asarray(
            np.moveaxis(self._dados, self._ordem, range(self._dados.ndim))[:, y0:y1, x0:x1],
            dtype=float,
        )

        # Pesos: gaussiana do feixe em coordenadas angulares de pixel.
        ys = (np.arange(y0, y1) - centro[1]) * self._escala_deg
        xs = (np.arange(x0, x1) - centro[0]) * self._escala_deg
        separacao = np.hypot(ys[:, None], xs[None, :])
        pesos = feixe.resposta(separacao)

        validos = np.isfinite(bloco)
        pesos_px = pesos[None, :, :] * validos
        soma = np.nansum(np.where(validos, bloco, 0.0) * pesos[None, :, :], axis=(1, 2))
        normalizacao = pesos_px.sum(axis=(1, 2))
        with np.errstate(invalid="ignore", divide="ignore"):
            espectro = np.where(normalizacao > 0, soma / normalizacao, np.nan)
        return self._velocidades, np.asarray(espectro, dtype=float)

    def close(self) -> None:
        try:
            self._hdu.close()
        except Exception:
            pass

    def __enter__(self) -> LabHICube:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


NSIDE_ORIGINAL = 512
"""Resolução dos mapas HEALPix do LAMBDA (pixel de ~0,11°)."""

_NSIDE_MAXIMO_PRATICO = 256
"""Teto do cubo degradado em memória (256 → 73 MB para as 93 velocidades)."""


def nside_para_feixe(feixe: FeixeGaussiano) -> int:
    """NSIDE suficiente para amostrar o feixe (pixel ≤ FWHM/4, 16…256)."""
    alvo_deg = max(float(feixe.fwhm_deg) / 4.0, 1e-3)
    for nside in (16, 32, 64, 128, 256):
        if 58.6 / nside <= alvo_deg:
            return nside
    return _NSIDE_MAXIMO_PRATICO


class LabHealpixCube:
    """Levantamento LAB em mapas HEALPix (um FITS por velocidade, do LAMBDA).

    Cada arquivo ``LAB_cut±NNN.fits`` traz um mapa RING de nside 512 guardado
    como tabela (3072 linhas × 2 colunas de 1024 valores). Ler as 93 fatias a
    cada apontamento custaria ~1,2 GB de disco: aqui o cubo é **degradado** para
    um nside compatível com o feixe (a média de blocos de pixels é inofensiva
    para um feixe de graus) e guardado em ``data/surveys/cache``. Depois disso o
    espectro sai da memória em milissegundos.
    """

    def __init__(self, pasta: str | Path | None = None) -> None:
        self.pasta = Path(pasta).expanduser() if pasta else pasta_healpix()
        if not self.pasta.is_dir():
            raise FileNotFoundError(
                f"mapas HEALPix do LAB não encontrados em {self.pasta}: "
                "rode o download (radioastro-lab) ou salve o pacote do LAMBDA"
            )
        arquivos = self._arquivos()
        if not arquivos:
            raise ValueError(f"{self.pasta}: nenhum LAB_cut*.fits encontrado")
        self._fatias = arquivos
        self._cubos: dict[int, tuple[np.ndarray, np.ndarray, int]] = {}

    def _arquivos(self) -> list[tuple[float, Path]]:
        """``(velocidade_km_s, caminho)`` das fatias, ordenado por velocidade."""
        import re

        fatias: list[tuple[float, Path]] = []
        for caminho in sorted(self.pasta.rglob("LAB_cut*.fits")):
            casamento = re.search(r"cut([+-]?\d+)", caminho.name)
            if casamento:
                fatias.append((float(casamento.group(1)), caminho))
        return sorted(fatias)

    @staticmethod
    def _ler_mapa(caminho: Path) -> tuple[np.ndarray, int]:
        """``(mapa RING achatado, nside)`` da coluna ``TEMPERATURE``."""
        from astropy.io import fits

        with fits.open(caminho, memmap=True, lazy_load_hdus=True) as hdu:
            for extensao in hdu:
                if getattr(extensao, "data", None) is None:
                    continue
                nomes = list(getattr(extensao.columns, "names", None) or ())
                coluna = next((n for n in nomes if n.upper().startswith("TEMPERATURE")), nomes[0])
                valores = np.asarray(extensao.data[coluna], dtype=np.float32)
                nside = int(extensao.header.get("NSIDE") or 0)
                break
            else:
                raise ValueError(f"{caminho.name}: nenhuma extensão com dados")
        mapa = valores.ravel()
        if nside <= 0:  # sem NSIDE no cabeçalho: deduz do número de pixels
            nside = int(round(np.sqrt(mapa.size / 12.0)))
        return mapa, nside

    @staticmethod
    def _ordem_nested(nside_origem: int) -> np.ndarray:
        """Índice NESTED de cada pixel RING (precisa ser calculado uma vez)."""
        from astropy_healpix import HEALPix

        return HEALPix(nside=nside_origem, order="ring").ring_to_nested(
            np.arange(12 * nside_origem * nside_origem)
        )

    @staticmethod
    def _degradar(
        mapa: np.ndarray,
        nside_alvo: int,
        nside_origem: int,
        ordem_nested: np.ndarray,
    ) -> np.ndarray:
        """Média de blocos RING → NESTED → NSIDE menor → RING."""
        from astropy_healpix import HEALPix

        if nside_alvo >= nside_origem:
            return mapa
        fator = (nside_origem // nside_alvo) ** 2
        grosso = ordem_nested // fator
        n_pixels = 12 * nside_alvo * nside_alvo
        soma = np.bincount(grosso, weights=mapa, minlength=n_pixels)
        contagem = np.bincount(grosso, minlength=n_pixels)
        with np.errstate(invalid="ignore", divide="ignore"):
            media = np.where(contagem > 0, soma / np.maximum(contagem, 1), np.nan)
        # de volta para RING, que é a ordenação usada nas buscas por cone
        return media[HEALPix(nside=nside_alvo, order="nested").nested_to_ring(np.arange(n_pixels))]

    def _cubo(self, nside: int) -> tuple[np.ndarray, np.ndarray, int]:
        """``(velocidades, mapas, nside_efetivo)`` com cache em disco."""
        if nside in self._cubos:
            return self._cubos[nside]

        pasta_cache = self.pasta.parent / "cache"
        arquivo_cache = pasta_cache / f"lab_nside{nside}.npz"
        if arquivo_cache.is_file():
            with np.load(arquivo_cache) as dados:
                # ``nside`` só existe em caches gerados por versões novas; num
                # cache antigo, vale o nside pedido (era o único usado).
                efetivo = int(dados["nside"]) if "nside" in dados.files else int(nside)
                cubo = (
                    np.asarray(dados["velocidades"]),
                    np.asarray(dados["mapas"]),
                    efetivo,
                )
            self._cubos[nside] = cubo
            return cubo

        velocidades: list[float] = []
        mapas: list[np.ndarray] = []
        ordens: dict[int, np.ndarray] = {}
        nside_efetivo = nside
        for velocidade, caminho in self._fatias:
            mapa, nside_origem = self._ler_mapa(caminho)
            nside_efetivo = min(nside, nside_origem)
            if nside_origem not in ordens:
                ordens[nside_origem] = self._ordem_nested(nside_origem)
            mapas.append(self._degradar(mapa, nside_efetivo, nside_origem, ordens[nside_origem]))
            velocidades.append(velocidade)

        cubo = (np.asarray(velocidades, dtype=float), np.vstack(mapas), nside_efetivo)
        self._cubos[nside] = cubo
        try:
            pasta_cache.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(
                arquivo_cache,
                velocidades=cubo[0],
                mapas=cubo[1].astype(np.float32),
                nside=nside_efetivo,
            )
        except OSError:  # sem permissão de escrita: segue só em memória
            pass
        return cubo

    @property
    def resolucao_deg(self) -> float:
        """Tamanho do pixel na resolução original (nside 512)."""
        return 58.6 / NSIDE_ORIGINAL

    def espectro(
        self,
        *,
        l_deg: float,
        b_deg: float,
        feixe: FeixeGaussiano,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Espectro do LAB em ``(l, b)``, com média ponderada pelo feixe."""
        import astropy.units as u
        from astropy.coordinates import SkyCoord
        from astropy_healpix import HEALPix

        nside = nside_para_feixe(feixe)
        velocidades, mapas, nside_efetivo = self._cubo(nside)
        hp = HEALPix(nside=nside_efetivo, order="ring", frame="galactic")
        alvo = SkyCoord(l=l_deg * u.deg, b=b_deg * u.deg, frame="galactic")
        ipix = hp.cone_search_lonlat(
            l_deg * u.deg, b_deg * u.deg, radius=feixe.raio_util_deg * u.deg
        )
        if ipix.size == 0:
            return velocidades, np.full(velocidades.size, np.nan)

        lon, lat = hp.healpix_to_lonlat(ipix)
        separacao = alvo.separation(SkyCoord(lon, lat, frame="galactic")).deg
        pesos = feixe.resposta(separacao)

        bloco = mapas[:, ipix]
        validos = np.isfinite(bloco)
        soma = np.nansum(np.where(validos, bloco, 0.0) * pesos[None, :], axis=1)
        peso_total = (validos * pesos[None, :]).sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            espectro = np.where(peso_total > 0, soma / peso_total, np.nan)
        return velocidades, np.asarray(espectro, dtype=float)


def abrir_cubo_lab(caminho: str | Path | None = None) -> LabHICube | LabHealpixCube:
    """Abre o catálogo LAB disponível: mapas HEALPix (padrão) ou cubo FITS.

    Raises:
        FileNotFoundError: nada foi baixado ainda.
    """
    if caminho is not None:
        alvo = Path(caminho).expanduser()
        return LabHealpixCube(alvo) if alvo.is_dir() else LabHICube(alvo)
    pasta = pasta_healpix()
    if pasta.is_dir() and any(pasta.rglob("LAB_cut*.fits")):
        return LabHealpixCube(pasta)
    return LabHICube(caminho_do_cubo())


def main() -> None:  # pragma: no cover - utilitário de linha de comando
    """Baixa/valida o catálogo LAB (script ``radioastro-lab``).

    Exemplos::

        radioastro-lab            # baixa se precisar e informa o caminho
        radioastro-lab --forcar   # baixa de novo (≈140 MB)
        radioastro-lab --status   # só informa o que está instalado
    """
    import sys

    if "--status" in sys.argv:
        if cubo_disponivel():
            print(f"Catálogo LAB instalado: {pasta_healpix()}")
        else:
            print("Catálogo LAB ausente (rode `radioastro-lab`).")
        return

    destino = baixar_cubo_lab(forcar="--forcar" in sys.argv)
    print(f"Catálogo LAB pronto em {destino}")
    print(f"Cache do cubo degradado em {destino.parent / 'cache'}")
