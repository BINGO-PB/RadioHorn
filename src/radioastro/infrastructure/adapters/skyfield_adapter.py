"""Adaptador para o provedor Skyfield."""
from __future__ import annotations

from skyfield.api import load, wgs84
from skyfield.data import mpc

from radioastro.domain.shared.value_objects.observatory import Observatory
from radioastro.domain.shared.value_objects.time_range import TimeRange


class SkyfieldProvider:

    def __init__(self):
        self.ts      = load.timescale()
        self.planets = load("de421.bsp")

    def calculate_track(
        self,
        target:     str,
        observatory: Observatory,
        time_range:  TimeRange
    ) -> list[dict]:
        """Calcula trajetória do alvo no céu ao longo do tempo."""

        location  = observatory.to_skyfield()
        times     = time_range.to_skyfield()

        # Resolve o alvo
        if target == "Sun":
            body = self.planets["sun"]
        elif target == "Moon":
            body = self.planets["moon"]
        elif target == "Galactic Center":
            from skyfield.api import Star
            import astropy.units as u
            body = Star(ra_hours=17.7611, dec_degrees=-28.9362)
        else:
            # Custom RA/Dec — formato "ra:266.40, dec:-28.93"
            parts = dict(p.strip().split(":") for p in target.split(","))
            from skyfield.api import Star
            body = Star(
                ra_hours   = float(parts["ra"]) / 15,
                dec_degrees= float(parts["dec"])
            )

        observer = location + self.planets["earth"]  # posição do observador

        track = []
        for t in times:
            astrometric = observer.at(t).observe(body)
            alt, az, _  = astrometric.apparent().altaz()

            # Separação do Sol — não calcula quando o alvo é o próprio Sol
            if target == "Sun":
                sun_sep = None
            else:
                sun_astr = observer.at(t).observe(self.planets["sun"])
                sun_sep  = astrometric.separation_from(sun_astr).degrees

            track.append({
                "timestamp":          t.utc_iso(),
<<<<<<< HEAD
                "altitude_deg":       alt.degrees,
                "azimuth_deg":        az.degrees,
                "sun_separation_deg": sun_sep,
                "is_observable":      alt.degrees >= 20.0
=======
                "altitude_deg":       float(alt.degrees),
                "azimuth_deg":        float(az.degrees),
                "sun_separation_deg": float(sun_sep) if sun_sep is not None else None,
                "is_observable":      bool(alt.degrees >= 20.0)
>>>>>>> feat/frontend-planning
            })

        return track