from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from astrotrading.angles import interpolate_longitude, signed_delta, wrap_degrees
from astrotrading.constants import (
    ANGLE_ORDER,
    ANGLES,
    ASPECT_ORDER,
    ASPECT_TARGETS,
    MOON_PARTNERS,
    NEW_YORK,
    PLANET_INDEX,
    PLANETS,
    SAMPLE_MINUTES,
)
from astrotrading.errors import CalculationError
from astrotrading.sky import Sky, SkyCalculator


@dataclass(frozen=True)
class Event:
    """One exact aspect between a New York angle and a planet."""

    moment: datetime
    planet: str
    planet_longitude: float
    aspect: str
    angle: str
    angle_longitude: float


def new_york_day_bounds(day: date) -> tuple[datetime, datetime]:
    """Local midnight inclusive, next local midnight exclusive."""
    start = datetime(day.year, day.month, day.day, tzinfo=NEW_YORK)
    next_day = day + timedelta(days=1)
    end = datetime(next_day.year, next_day.month, next_day.day, tzinfo=NEW_YORK)
    return start, end


def new_york_week_bounds(day: date) -> tuple[datetime, datetime]:
    """Monday local midnight inclusive, next Monday local midnight exclusive."""
    monday = day - timedelta(days=day.weekday())
    start = datetime(monday.year, monday.month, monday.day, tzinfo=NEW_YORK)
    next_monday = monday + timedelta(days=7)
    end = datetime(next_monday.year, next_monday.month, next_monday.day, tzinfo=NEW_YORK)
    return start, end


def events_for_date(day: date, calculator: SkyCalculator | None = None) -> list[Event]:
    """Exact Ascendant and MC aspects during the New York civil day."""
    calculator = calculator or SkyCalculator()
    start, end = new_york_day_bounds(day)
    samples = _sample_skies(start, end, calculator)
    _require_steady_motion(samples)

    events: list[Event] = []
    for angle in ANGLES:
        for planet in PLANETS:
            for target, aspect in ASPECT_TARGETS:
                events.extend(
                    _aspect_events(
                        samples,
                        angle=angle,
                        planet=planet,
                        target=target,
                        aspect=aspect,
                        calculator=calculator,
                        end=end,
                    )
                )
    events.sort(key=event_sort_key)
    return events


def moon_events_for_week(day: date, calculator: SkyCalculator | None = None) -> list[Event]:
    """Exact Moon aspects to the other planets during the New York week."""
    calculator = calculator or SkyCalculator()
    start, end = new_york_week_bounds(day)
    samples = _sample_skies(start, end, calculator)
    _require_steady_motion(samples, movers=("Moon",), partners=MOON_PARTNERS)

    events: list[Event] = []
    for planet in MOON_PARTNERS:
        for target, aspect in ASPECT_TARGETS:
            events.extend(
                _aspect_events(
                    samples,
                    angle="Moon",
                    planet=planet,
                    target=target,
                    aspect=aspect,
                    calculator=calculator,
                    end=end,
                )
            )
    events.sort(key=moon_event_sort_key)
    return events


def event_sort_key(event: Event) -> tuple[float, int, int, int]:
    """Chronological by clock minute, then angle, planet, and aspect."""
    minute = event.moment.replace(second=0, microsecond=0)
    return (
        minute.timestamp(),
        ANGLE_ORDER[event.angle],
        PLANET_INDEX[event.planet],
        ASPECT_ORDER[event.aspect],
    )


def moon_event_sort_key(event: Event) -> tuple[float, int, int]:
    """Chronological by clock minute, then the other planet, then aspect."""
    minute = event.moment.replace(second=0, microsecond=0)
    return (
        minute.timestamp(),
        PLANET_INDEX[event.planet],
        ASPECT_ORDER[event.aspect],
    )


def _sample_skies(start: datetime, end: datetime, calculator: SkyCalculator) -> list[Sky]:
    step = timedelta(minutes=SAMPLE_MINUTES)
    moment = start.astimezone(timezone.utc)
    end_utc = end.astimezone(timezone.utc)
    skies = []
    while moment < end_utc:
        skies.append(calculator.at(moment))
        moment += step
    skies.append(calculator.at(end_utc))
    return skies


def _require_steady_motion(
    samples: list[Sky],
    movers: tuple[str, ...] = ANGLES,
    partners: tuple[str, ...] = PLANETS,
) -> None:
    """Relative motion must stay forward and smaller than a half-turn.

    The crossing search treats each 10-minute step as containing at most one
    root. A backward or oversized step would hide a hit.
    """
    for earlier, later in zip(samples, samples[1:]):
        for mover in movers:
            for planet in partners:
                start = wrap_degrees(earlier.longitudes[mover] - earlier.longitudes[planet])
                stop = wrap_degrees(later.longitudes[mover] - later.longitudes[planet])
                step = wrap_degrees(stop - start)
                if step == 0.0 or step > 180.0:
                    raise CalculationError(
                        f"{mover} relative to {planet} jumped {step:.3f}° "
                        f"between {earlier.moment.isoformat()} and {later.moment.isoformat()}."
                    )


def _aspect_events(
    samples: list[Sky],
    angle: str,
    planet: str,
    target: float,
    aspect: str,
    calculator: SkyCalculator,
    end: datetime,
) -> list[Event]:
    found: list[Event] = []
    end_utc = end.astimezone(timezone.utc)
    for earlier, later in zip(samples, samples[1:]):
        before = signed_delta(earlier.longitudes[angle], earlier.longitudes[planet], target)
        after = signed_delta(later.longitudes[angle], later.longitudes[planet], target)
        if before == 0.0 and earlier.moment < end_utc:
            found.append(_event_from_sky(earlier, angle, planet, aspect, fraction=0.0, other=earlier))
            continue
        # Upward crossing only. A jump from just under +180 to just over -180
        # is the wrap, not an aspect, and fails the size test.
        if before < 0.0 < after and (after - before) < 180.0:
            event = _refined_event(
                earlier,
                before,
                later,
                after,
                angle=angle,
                planet=planet,
                target=target,
                aspect=aspect,
                calculator=calculator,
                end_utc=end_utc,
            )
            if event is not None:
                found.append(event)
    return found


def _refined_event(
    earlier: Sky,
    before: float,
    later: Sky,
    after: float,
    angle: str,
    planet: str,
    target: float,
    aspect: str,
    calculator: SkyCalculator,
    end_utc: datetime,
) -> Event | None:
    lo, lo_delta, hi, hi_delta = _bisect_second(
        earlier.moment,
        before,
        later.moment,
        after,
        angle=angle,
        planet=planet,
        target=target,
        calculator=calculator,
    )
    if hi_delta == lo_delta:
        fraction = 0.0
    else:
        fraction = lo_delta / (lo_delta - hi_delta)
    fraction = min(max(fraction, 0.0), 1.0)
    span = (hi.moment - lo.moment).total_seconds()
    root = lo.moment + timedelta(seconds=span * fraction)
    if root < lo.moment:
        raise CalculationError(
            f"Could not place the exact {aspect} of {angle} and {planet}."
        )
    if root >= end_utc:
        return None
    return _event_from_sky(lo, angle, planet, aspect, fraction, hi, moment=root)


def _bisect_second(
    lo_time: datetime,
    lo_delta: float,
    hi_time: datetime,
    hi_delta: float,
    angle: str,
    planet: str,
    target: float,
    calculator: SkyCalculator,
) -> tuple[Sky, float, Sky, float]:
    """Shrink the bracket until it is one UTC second wide."""
    lo_sky = calculator.at(lo_time)
    hi_sky = calculator.at(hi_time)
    while int((hi_sky.moment - lo_sky.moment).total_seconds()) > 1:
        mid_offset = int((hi_sky.moment - lo_sky.moment).total_seconds()) // 2
        mid_sky = calculator.at(lo_sky.moment + timedelta(seconds=mid_offset))
        mid_delta = signed_delta(mid_sky.longitudes[angle], mid_sky.longitudes[planet], target)
        if mid_delta < 0.0:
            lo_sky, lo_delta = mid_sky, mid_delta
        else:
            hi_sky, hi_delta = mid_sky, mid_delta
    if lo_delta >= 0.0 or hi_delta < 0.0:
        raise CalculationError(
            f"Could not isolate the exact {aspect_name(target)} of {angle} and {planet}."
        )
    return lo_sky, lo_delta, hi_sky, hi_delta


def aspect_name(target: float) -> str:
    for degrees, name in ASPECT_TARGETS:
        if degrees == target:
            return name
    return f"{target:.0f}°"


def _event_from_sky(
    start: Sky,
    angle: str,
    planet: str,
    aspect: str,
    fraction: float,
    other: Sky,
    moment: datetime | None = None,
) -> Event:
    when = start.moment if moment is None else moment.astimezone(timezone.utc)
    local = when.astimezone(NEW_YORK)
    return Event(
        moment=local,
        planet=planet,
        planet_longitude=interpolate_longitude(
            start.longitudes[planet], other.longitudes[planet], fraction
        ),
        aspect=aspect,
        angle=angle,
        angle_longitude=interpolate_longitude(
            start.longitudes[angle], other.longitudes[angle], fraction
        ),
    )
