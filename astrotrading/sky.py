import logging
from dataclasses import dataclass
from datetime import datetime, timezone

from kerykeion import AstrologicalSubjectFactory, KerykeionException

from astrotrading.constants import (
    ACTIVE_POINTS,
    ANGLES,
    LATITUDE,
    LONGITUDE,
    NEW_YORK,
    PLANETS,
    POINT_ATTRIBUTES,
)
from astrotrading.errors import CalculationError

logging.getLogger("kerykeion").setLevel(logging.ERROR)

_TRACKED = (*PLANETS, *ANGLES)


@dataclass(frozen=True)
class Sky:
    """Ecliptic longitudes, in degrees, at one UTC instant."""

    moment: datetime
    longitudes: dict[str, float]


class SkyCalculator:
    """New York positions from Kerykeion, cached per UTC second."""

    def __init__(self) -> None:
        self._cache: dict[datetime, Sky] = {}

    def at(self, moment: datetime) -> Sky:
        if moment.tzinfo is None:
            raise CalculationError("A sky time must have a timezone.")
        second = moment.astimezone(timezone.utc).replace(microsecond=0)
        cached = self._cache.get(second)
        if cached is not None:
            return cached
        sky = self._calculate(second)
        self._cache[second] = sky
        return sky

    def _calculate(self, second: datetime) -> Sky:
        try:
            subject = AstrologicalSubjectFactory.from_iso_utc_time(
                "New York",
                second.strftime("%Y-%m-%dT%H:%M:%SZ"),
                lng=LONGITUDE,
                lat=LATITUDE,
                tz_str=str(NEW_YORK),
                online=False,
                active_points=list(ACTIVE_POINTS),
                calculate_lunar_phase=False,
                suppress_geonames_warning=True,
            )
        except (KerykeionException, ValueError, OSError) as exc:
            raise CalculationError(f"Could not calculate positions: {exc}") from exc

        longitudes: dict[str, float] = {}
        for name in _TRACKED:
            point = getattr(subject, POINT_ATTRIBUTES[name], None)
            longitude = getattr(point, "abs_pos", None)
            if longitude is None:
                raise CalculationError(f"Kerykeion did not return a longitude for {name}.")
            longitudes[name] = float(longitude) % 360.0
        return Sky(moment=second, longitudes=longitudes)
