"""Simulação do espectro de HI galáctico para um apontamento Alt/Az.

O caminho é o mesmo de uma observação real: o apontamento é dado em Alt/Az (é o
que o telescópio conhece), converte-se para coordenadas galácticas, recorta-se o
cubo do levantamento em torno do ponto e o resultado é suavizado com o feixe da
antena — modelado como gaussiano com a FWHM informada.
"""

from __future__ import annotations

from datetime import datetime

import astropy.units as u
import numpy as np
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.time import Time

from radioastro.domain.simulation.models import EspectroSimulado, FeixeGaussiano
from radioastro.domain.simulation.ports import CuboHI


def posicao_galactica(
    *,
    alt_deg: float,
    az_deg: float,
    obstime: datetime | Time,
    latitude_deg: float,
    longitude_deg: float,
    elevation_m: float = 0.0,
) -> tuple[float, float]:
    """Converte um apontamento Alt/Az em ``(l, b)`` galácticos no instante dado.

    Instante e sítio importam: o mesmo Alt/Az aponta para pontos diferentes do
    céu conforme a Terra gira — é isso que faz o slider de tempo mudar o
    espectro.
    """
    instante = obstime if isinstance(obstime, Time) else Time(obstime)
    local = EarthLocation(
        lat=float(latitude_deg) * u.deg,
        lon=float(longitude_deg) * u.deg,
        height=float(elevation_m) * u.m,
    )
    altaz = SkyCoord(
        alt=float(alt_deg) * u.deg,
        az=float(az_deg) * u.deg,
        frame=AltAz(obstime=instante, location=local),
    )
    galactica = altaz.transform_to("galactic")
    return float(galactica.l.degree), float(galactica.b.degree)


def simular_espectro_hi(
    cubo: CuboHI,
    *,
    alt_deg: float,
    az_deg: float,
    obstime: datetime | Time,
    latitude_deg: float,
    longitude_deg: float,
    elevation_m: float = 0.0,
    fwhm_deg: float = 12.0,
    origem: str = "",
) -> EspectroSimulado:
    """Espectro de HI que a antena veria apontando para ``(alt, az)``.

    Args:
        cubo: catálogo de HI (levantamento LAB ou cubo sintético de teste).
        alt_deg: elevação do apontamento em graus.
        az_deg: azimute do apontamento em graus (Norte = 0, Leste = 90).
        obstime: instante da observação (UTC ou com fuso).
        latitude_deg: latitude do sítio.
        longitude_deg: longitude do sítio (Leste positivo).
        elevation_m: altitude do sítio em metros.
        fwhm_deg: largura a meia potência do feixe da antena.
        origem: texto livre que acompanha o resultado (ex.: nome do arquivo).

    Returns:
        :class:`EspectroSimulado` com velocidade, frequência e temperatura de
        brilho por canal.
    """
    feixe = FeixeGaussiano(fwhm_deg=fwhm_deg)
    l_deg, b_deg = posicao_galactica(
        alt_deg=alt_deg,
        az_deg=az_deg,
        obstime=obstime,
        latitude_deg=latitude_deg,
        longitude_deg=longitude_deg,
        elevation_m=elevation_m,
    )
    velocidades, temperaturas = cubo.espectro(l_deg=l_deg, b_deg=b_deg, feixe=feixe)
    return EspectroSimulado(
        velocidades_km_s=np.asarray(velocidades, dtype=float),
        temperatura_k=np.asarray(temperaturas, dtype=float),
        l_deg=l_deg,
        b_deg=b_deg,
        feixe=feixe,
        origem=origem,
    )


def espectro_de_repouso(
    *,
    fwhm_deg: float = 12.0,
    temperatura_k: float = 80.0,
    largura_km_s: float = 20.0,
    n_canais: int = 201,
    v_min_km_s: float = -150.0,
    v_max_km_s: float = 150.0,
) -> EspectroSimulado:
    """Espectro gaussiano analítico (usado quando não há catálogo disponível).

    Serve de referência para testes e para a demonstração do console: mostra a
    linha em 1420,4 MHz com a largura típica de um braço da Galáxia.
    """
    velocidades = np.linspace(v_min_km_s, v_max_km_s, n_canais)
    perfil = temperatura_k * np.exp(-0.5 * (velocidades / largura_km_s) ** 2)
    return EspectroSimulado(
        velocidades_km_s=velocidades,
        temperatura_k=perfil,
        l_deg=0.0,
        b_deg=0.0,
        feixe=FeixeGaussiano(fwhm_deg=fwhm_deg),
        origem="espectro sintético (sem catálogo)",
    )
