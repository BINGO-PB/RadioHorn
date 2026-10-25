"""Adaptador para o provedor Skyfield."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from skyfield.api import Loader, load

from radioastro.domain.shared.paths import get_skyfield_dir
from radioastro.domain.shared.value_objects.observatory import Observatory
from radioastro.domain.shared.value_objects.time_range import TimeRange

logger = logging.getLogger(__name__)

DEFAULT_EPHEMERIS = "de421.bsp"


def resolve_ephemeris(path: str | Path | None = None) -> Path:
    """Resolve o arquivo de efemérides usado pelo Skyfield.

    Ordem de precedência:

    1. ``path`` explícito (ou ``MINIHORN_SKYFIELD_EPHEMERIS``);
    2. ``<data/skyfield>/de421.bsp`` (``MINIHORN_SKYFIELD_DIR`` sobrepõe);
    3. download via Skyfield para ``data/skyfield``, quando ainda não existe.
    """
    explicit = path or os.environ.get("MINIHORN_SKYFIELD_EPHEMERIS")
    if explicit:
        candidate = Path(explicit).expanduser().resolve()
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"efeméride não encontrada: {candidate}")

    target = get_skyfield_dir() / DEFAULT_EPHEMERIS
    if not target.is_file():
        logger.info("Baixando %s para %s", DEFAULT_EPHEMERIS, target.parent)
        loader = Loader(str(target.parent), verbose=False)
        loader(DEFAULT_EPHEMERIS)
    return target


class SkyfieldProvider:
    def __init__(self, ephemeris: str | Path | None = None):
        self.ts = load.timescale()
        self.ephemeris_path = resolve_ephemeris(ephemeris)
        self.planets = load(str(self.ephemeris_path))

    def calculate_track(
        self, target: str, observatory: Observatory, time_range: TimeRange
    ) -> list[dict]:
        """Calcula trajetória do alvo no céu ao longo do tempo."""

        location = observatory.to_skyfield()
        times = time_range.to_skyfield()

        # Resolve o alvo
        if target == "Sun":
            body = self.planets["sun"]
        elif target == "Moon":
            body = self.planets["moon"]
        elif target == "Galactic Center":
            from skyfield.api import Star

            body = Star(ra_hours=17.7611, dec_degrees=-28.9362)
        else:
            # Custom RA/Dec — formato "ra:266.40, dec:-28.93"
            parts = dict(p.strip().split(":") for p in target.split(","))
            from skyfield.api import Star

            body = Star(
                ra_hours=float(parts["ra"]) / 15, dec_degrees=float(parts["dec"])
            )

        observer = location + self.planets["earth"]  # posição do observador

        track = []
        for t in times:
            astrometric = observer.at(t).observe(body)
            apparent = astrometric.apparent()
            alt, az, _ = apparent.altaz()
            ra, dec, _ = apparent.radec(epoch="date")

            # Separação do Sol — não calcula quando o alvo é o próprio Sol
            if target == "Sun":
                sun_sep = None
            else:
                sun_astr = observer.at(t).observe(self.planets["sun"])
                sun_sep = astrometric.separation_from(sun_astr).degrees

            track.append(
                {
                    "timestamp": t.utc_iso(),
                    "altitude_deg": float(alt.degrees),
                    "azimuth_deg": float(az.degrees),
                    "ra_deg": float(ra.hours) * 15.0,
                    "dec_deg": float(dec.degrees),
                    "sun_separation_deg": float(sun_sep)
                    if sun_sep is not None
                    else None,
                    "is_observable": bool(alt.degrees >= 20.0),
                }
            )

        return track
