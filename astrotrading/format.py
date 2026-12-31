from datetime import datetime, timezone

from astrotrading.clock import chart_instant
from astrotrading.constants import ASPECT_ORDER, ASPECT_TARGETS, NEW_YORK, PLANET_INDEX, PLANETS, SIGN_NAMES
from astrotrading.search import Event

_PRIME = "\u00b4"


def _rounded_arcminutes(longitude: float) -> int:
    """Round ecliptic longitude to the nearest arcminute, from 0 up to 360°."""
    arcminutes = int((longitude % 360.0) * 60.0 + 0.5)
    if arcminutes >= 360 * 60:
        return 0
    return arcminutes


def format_longitude(longitude: float) -> str:
    """Format ecliptic longitude as degrees, arcminutes, and sign name."""
    arcminutes = _rounded_arcminutes(longitude)
    sign_index = arcminutes // (30 * 60)
    within = arcminutes % (30 * 60)
    degrees = within // 60
    minutes = within % 60
    return f"{degrees}{_PRIME}{minutes:02d} {SIGN_NAMES[sign_index]}"


def absolute_decimal(longitude: float) -> float:
    """Absolute longitude from the rounded degree and minute.

    2°30' Gemini is 62.50.
    """
    return _rounded_arcminutes(longitude) / 60.0


def format_absolute_decimal(longitude: float) -> str:
    """Convert the rounded degree and minute to absolute decimal degrees.

    2°30' Gemini is 62.50. The hundredths are the arcminutes, not a second rounding.
    """
    return f"{absolute_decimal(longitude):.2f}"


def reduced_price(price: float) -> float:
    """Bring a price over 10000 down by dividing by 10 until it is not over 10000.

    36000 becomes 3600.
    """
    if price <= 0:
        raise ValueError("Price must be greater than zero.")
    while price > 10000:
        price /= 10.0
    return price


def price_scale(price: float) -> float:
    """Factor that restores a reduced price to the entered price.

    A price over 10000 is divided by 10 for each reduction, so the matching
    output factor is 10 for each of those divisions. 36000 uses 10.
    """
    reduced_price(price)
    scale = 1.0
    working = price
    while working > 10000:
        working /= 10.0
        scale *= 10.0
    return scale


def output_price_level(level: float, price: float) -> float:
    """Scale a calculated price point back up before it is shown or copied."""
    return level * price_scale(price)


def reduced_week_price(price: float) -> float:
    """Reduce a week price. Above 10000 divide by 100, else above 1000 divide by 10.

    36000 becomes 360. 3600 becomes 360.
    """
    if price <= 0:
        raise ValueError("Price must be greater than zero.")
    if price > 10000:
        return price / 100.0
    if price > 1000:
        return price / 10.0
    return price


def week_price_scale(price: float) -> float:
    """Factor that restores a reduced week price to the entered price."""
    reduced_week_price(price)
    if price > 10000:
        return 100.0
    if price > 1000:
        return 10.0
    return 1.0


def output_week_price_level(level: float, price: float) -> float:
    """Scale a calculated week price point back up before it is shown or copied."""
    return level * week_price_scale(price)


def price_levels_near(
    absolute_degree: float,
    price: float,
    span: float = 180.0,
    reduce=reduced_price,
) -> list[float]:
    """Prices for one ecliptic degree within ``span`` of the working price.

    Uranus at 62° meets 3662. A sextile from that point is 122°, which meets 3722.
    """
    working = reduce(price)
    degree = absolute_degree % 360.0
    low = working - span
    high = working + span
    turn = int((low - degree) // 360.0)
    levels: list[float] = []
    while True:
        level = degree + 360.0 * turn
        if level > high + 1e-9:
            break
        if level >= low - 1e-9:
            levels.append(level)
        turn += 1
    return levels


def price_aspect_rows(
    positions: dict[str, float],
    price: float,
    span: float = 180.0,
    reduce=reduced_price,
) -> list[tuple[float, str, float, str]]:
    """Planet price points and major aspects within ``span`` of the working price.

    Each row is level, planet, planet position, and aspect. The planet's own
    price is the conjunction. Uranus at 62° and price 3600 gives 3662
    Conjunction, 3722 Sextile, and 3752 Square.
    """
    rows: list[tuple[float, str, float, str]] = []
    for planet in PLANETS:
        if planet not in positions:
            continue
        position = positions[planet]
        for offset, aspect in ASPECT_TARGETS:
            aspect_degree = (position + offset) % 360.0
            for level in price_levels_near(aspect_degree, price, span=span, reduce=reduce):
                rows.append((level, planet, position, aspect))
    rows.sort(key=lambda row: (row[0], PLANET_INDEX[row[1]], ASPECT_ORDER[row[3]]))
    return rows


def _format_price_level(level: float) -> str:
    """Whole levels stay whole. Arcminutes keep two decimals."""
    rounded = round(level, 2)
    if abs(rounded - round(rounded)) < 1e-9:
        return str(int(round(rounded)))
    return f"{rounded:.2f}"


def format_price_aspect_line(level: float, planet: str, position: float, aspect: str) -> str:
    """One copied price level: ``3482,  Uranus 2´30 Gemini Trine``."""
    return f"{_format_price_level(level)},  {planet} {format_longitude(position)} {aspect}"


def format_copied_price_levels(
    positions: dict[str, float],
    price: float,
    span: float = 180.0,
    reduce=reduced_price,
    scale=output_price_level,
) -> str:
    """Copied price points and aspects, one line each, ordered by level."""
    return "\n".join(
        format_price_aspect_line(scale(level, price), planet, position, aspect)
        for level, planet, position, aspect in price_aspect_rows(
            positions, price, span=span, reduce=reduce
        )
    )


def nearest_price_level(absolute_degree: float, price: float, reduce=reduced_price) -> float:
    """Nearest price on this planet's circle.

    The absolute degree is the offset inside every 360. Uranus at 62° meets
    3662, 4022, 4382, and the nearest of those to the price is returned.
    """
    working = reduce(price)
    turns = round((working - absolute_degree) / 360.0)
    candidates = (
        absolute_degree + 360.0 * (turns - 1),
        absolute_degree + 360.0 * turns,
        absolute_degree + 360.0 * (turns + 1),
    )
    return min(candidates, key=lambda level: (abs(level - working), level))


def format_clock(moment: datetime) -> str:
    """24-hour New York time. Repeated fall-back hours include the UTC offset."""
    local = moment.astimezone(NEW_YORK)
    clock = f"{local.hour}:{local.minute:02d}"
    if _is_repeated_hour(local):
        offset = local.strftime("%z")
        clock += f"{offset[:3]}:{offset[3:]}"
    return clock


def format_exact_clock(moment: datetime) -> str:
    """New York time to the second, with an offset in a repeated fall-back hour."""
    local = chart_instant(moment)
    clock = f"{local.hour}:{local.minute:02d}:{local.second:02d}"
    if _is_repeated_hour(local):
        offset = local.strftime("%z")
        clock += f"{offset[:3]}:{offset[3:]}"
    return clock


def format_chart_caption(event: Event) -> str:
    """Selected line, then the exact second drawn on the chart."""
    return f"{format_event(event)}\n{format_exact_clock(event.moment)}"


def format_utc_minute(moment: datetime) -> str:
    """UTC date and minute containing this instant, as YYYY-MM-DD HH:MM."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")


def format_copied_times(events: list[Event]) -> str:
    """One copied aspect per line, in list order.

    ``2026-12-30 14:45, Uranus 3´05 Gemini Square Ascendant``
    """
    return "\n".join(
        (
            f"{format_utc_minute(event.moment)}, {event.planet} "
            f"{format_longitude(event.planet_longitude)} {event.aspect} {event.angle}"
        )
        for event in events
    )


def format_event(event: Event) -> str:
    return (
        f"{format_clock(event.moment)} {event.planet}, "
        f"{format_longitude(event.planet_longitude)}, {event.aspect}, "
        f"{event.angle} {format_longitude(event.angle_longitude)}."
    )


def format_week_event(event: Event) -> str:
    """Week line: date, other planet, aspect, and the Moon."""
    local = event.moment.astimezone(NEW_YORK)
    return f"{local.date().isoformat()} {format_event(event)}"


def format_copied_week_times(events: list[Event]) -> str:
    """One copied Moon aspect per line, in list order.

    ``2026-12-30 14:35, Uranus 3´05 Virgo Square Moon``
    """
    return "\n".join(
        (
            f"{format_utc_minute(event.moment)}, {event.planet} "
            f"{format_longitude(event.planet_longitude)} {event.aspect} Moon"
        )
        for event in events
    )


def _is_repeated_hour(local: datetime) -> bool:
    earlier = local.replace(fold=0)
    later = local.replace(fold=1)
    return earlier.utcoffset() != later.utcoffset()
