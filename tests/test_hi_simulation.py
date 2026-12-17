"""Simulação de HI: feixe gaussiano, conversão Alt/Az → galáctico e catálogo.

Os testes usam um catálogo HEALPix sintético (escrito no próprio teste), para
não depender do download de 140 MB do levantamento LAB.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits

from radioastro.application.hi_simulation import (
    espectro_de_repouso,
    posicao_galactica,
    simular_espectro_hi,
)
from radioastro.domain.simulation import EspectroSimulado, FeixeGaussiano
from radioastro.domain.simulation.models import (
    TRIPLETO_HI_MHZ,
    frequencia_para_velocidade,
    velocidade_para_frequencia,
)

SITE = {"latitude_deg": -7.1881850, "longitude_deg": -34.8040565, "elevation_m": 10.0}
INSTANTE = datetime(2026, 10, 29, 18, 0, tzinfo=UTC)


# -- feixe -----------------------------------------------------------------


def test_feixe_gaussiano_tem_meia_potencia_na_metade_da_fwhm():
    """A resposta do feixe vale 0,5 exatamente em FWHM/2."""
    feixe = FeixeGaussiano(fwhm_deg=12.0)

    assert feixe.resposta(np.array([feixe.fwhm_deg / 2.0]))[0] == pytest.approx(0.5, abs=1e-9)
    assert feixe.resposta(np.array([0.0]))[0] == pytest.approx(1.0)
    assert feixe.raio_util_deg == pytest.approx(3.0 * feixe.sigma_deg)


def test_feixe_recusa_fwhm_invalida():
    with pytest.raises(ValueError):
        FeixeGaussiano(fwhm_deg=0.0)


# -- unidades --------------------------------------------------------------


def test_conversoes_de_velocidade_e_frequencia():
    """Velocidade positiva (afastamento) desloca a linha para baixo em frequência."""
    frequencias = velocidade_para_frequencia(np.array([0.0, 100.0]))
    assert frequencias[0] == pytest.approx(TRIPLETO_HI_MHZ)
    assert frequencias[1] < TRIPLETO_HI_MHZ

    voltando = frequencia_para_velocidade(frequencias)
    assert voltando == pytest.approx([0.0, 100.0])


# -- apontamento -----------------------------------------------------------


def test_apontamento_no_zenite_tem_latitude_galactica_do_sitio():
    """No zênite, a declinação é a latitude do sítio: |b| ≤ |lat| + 63°."""
    l_deg, b_deg = posicao_galactica(alt_deg=90.0, az_deg=0.0, obstime=INSTANTE, **SITE)

    assert 0.0 <= l_deg < 360.0
    assert -90.0 <= b_deg <= 90.0
    # o zênite nunca fica a menos de 7° do plano galáctico por acaso em Recife
    assert abs(b_deg) <= abs(SITE["latitude_deg"]) + 63.5


def test_o_mesmo_alt_az_muda_de_posicao_com_o_tempo():
    """Duas horas depois o céu girou: o mesmo apontamento vê outro ponto."""
    agora = posicao_galactica(alt_deg=45.0, az_deg=90.0, obstime=INSTANTE, **SITE)
    depois = posicao_galactica(alt_deg=45.0, az_deg=90.0, obstime=INSTANTE.replace(hour=20), **SITE)

    assert agora != depois


# -- catálogo sintético ----------------------------------------------------


def _escrever_catalogo_healpix(pasta: Path, *, nside: int = 32) -> None:
    """Grava fatias HEALPix com um brilho conhecido em ``(l=0, b=0)``.

    O mapa tem uma gaussiana de 20° centrada no centro galáctico e amplitude
    proporcional à velocidade: canais em 0 km/s são os mais brilhantes.
    """
    import astropy.units as u
    from astropy_healpix import HEALPix

    pasta.mkdir(parents=True, exist_ok=True)
    hp = HEALPix(nside=nside, order="ring", frame="galactic")
    lon, lat = hp.healpix_to_lonlat(np.arange(hp.npix))
    separacao = np.sqrt(
        ((lon.to_value(u.deg) + 180.0) % 360.0 - 180.0) ** 2 + lat.to_value(u.deg) ** 2
    )
    blob = 40.0 * np.exp(-0.5 * (separacao / 8.0) ** 2)

    for velocidade in (-100.0, 0.0, 100.0):
        amplitude = {(-100.0): 0.25, 0.0: 1.0, 100.0: 0.5}[velocidade]
        mapa = (blob * amplitude + 1.0).astype(np.float32)
        # mesma estrutura do LAMBDA: tabela 3072 x 1024 lida como mapa achatado
        colunas = 1024
        linhas = int(np.ceil(mapa.size / colunas))
        tabela = np.zeros((linhas, colunas), dtype=np.float32)
        tabela.ravel()[: mapa.size] = mapa
        col1 = fits.Column(name="TEMPERATURE", format=f"{colunas}E", array=tabela)
        col2 = fits.Column(name="simulation", format=f"{colunas}E", array=tabela)
        hdu = fits.BinTableHDU.from_columns([col1, col2])
        hdu.header["NSIDE"] = nside
        hdu.header["ORDERING"] = "RING"
        hdu.header["PIXTYPE"] = "HEALPIX"
        sinal = "+" if velocidade >= 0 else "-"
        fits.HDUList([fits.PrimaryHDU(), hdu]).writeto(
            pasta / f"LAB_cut{sinal}{abs(velocidade):.0f}.fits", overwrite=True
        )

    (pasta / "README").write_text("catálogo sintético de teste", encoding="utf-8")


@pytest.fixture
def catalogo(tmp_path: Path):
    """Catálogo HEALPix sintético numa pasta temporária."""
    from radioastro.infrastructure.adapters.lab_hi_adapter import LabHealpixCube

    pasta = tmp_path / "lab"
    _escrever_catalogo_healpix(pasta)
    cubo = LabHealpixCube(pasta)
    yield cubo
    cubo._cubos.clear()


def test_catalogo_le_as_fatias_por_velocidade(catalogo):
    """As velocidades vêm do nome dos arquivos, em ordem."""
    velocidades, _ = catalogo.espectro(l_deg=0.0, b_deg=0.0, feixe=FeixeGaussiano(fwhm_deg=12.0))

    assert velocidades.tolist() == [-100.0, 0.0, 100.0]


def test_espectro_no_centro_galactico_tem_o_perfil_do_catalogo(catalogo):
    """O canal de 0 km/s é o mais brilhante; +100 km/s vem antes de -100."""
    velocidades, temperatura = catalogo.espectro(
        l_deg=0.0, b_deg=0.0, feixe=FeixeGaussiano(fwhm_deg=12.0)
    )

    zero = int(np.flatnonzero(velocidades == 0.0)[0])
    mais = int(np.flatnonzero(velocidades == 100.0)[0])
    menos = int(np.flatnonzero(velocidades == -100.0)[0])
    assert np.nanargmax(temperatura) == zero
    assert temperatura[zero] > temperatura[mais] > temperatura[menos]


def test_longe_do_blob_o_espectro_cai_para_o_piso(catalogo):
    """A 180° do centro o brilho é só o piso do catálogo (1 K)."""
    _, temperatura = catalogo.espectro(l_deg=180.0, b_deg=0.0, feixe=FeixeGaussiano(fwhm_deg=12.0))

    assert np.nanmax(temperatura) == pytest.approx(1.0, abs=0.05)


def test_feixe_maior_media_mais_area(catalogo):
    """Um feixe largo dilui o blob: o pico cai em relação ao feixe estreito."""
    _, estreito = catalogo.espectro(l_deg=6.0, b_deg=0.0, feixe=FeixeGaussiano(fwhm_deg=2.0))
    _, largo = catalogo.espectro(l_deg=6.0, b_deg=0.0, feixe=FeixeGaussiano(fwhm_deg=20.0))

    assert np.nanmax(estreito) > np.nanmax(largo)


def test_simulacao_completa_devolve_espectro_e_posicao(catalogo):
    """Do Alt/Az ao espectro, com a posição galáctica registrada."""
    espectro = simular_espectro_hi(
        catalogo,
        alt_deg=45.0,
        az_deg=180.0,
        obstime=INSTANTE,
        fwhm_deg=12.0,
        origem="teste",
        **SITE,
    )

    assert isinstance(espectro, EspectroSimulado)
    assert espectro.velocidades_km_s.size == 3
    assert espectro.frequencias_mhz[1] == pytest.approx(TRIPLETO_HI_MHZ)
    assert 0.0 <= espectro.l_deg < 360.0
    assert espectro.origem == "teste"
    payload = espectro.como_dicionario()
    assert payload["pico_k"] == pytest.approx(espectro.pico_k)


def test_espectro_de_repouso_serve_de_referencia():
    """Sem catálogo, o espectro analítico mostra a linha em 1420,4 MHz."""
    espectro = espectro_de_repouso(temperatura_k=80.0)

    assert espectro.pico_k == pytest.approx(80.0, abs=1e-6)
    assert espectro.velocidade_do_pico_km_s == pytest.approx(0.0, abs=5.0)
    assert np.isclose(espectro.frequencias_mhz, TRIPLETO_HI_MHZ, atol=1.0).any()


def test_catalogo_ausente_avisa_com_caminho(tmp_path):
    """Pasta sem as fatias não pode passar por catálogo válido."""
    from radioastro.infrastructure.adapters.lab_hi_adapter import LabHealpixCube

    with pytest.raises(FileNotFoundError):
        LabHealpixCube(tmp_path / "nao_existe")
