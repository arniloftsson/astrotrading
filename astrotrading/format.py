from datetime import datetime

from astrotrading.clock import chart_instant
from astrotrading.constants import NEW_YORK, SIGN_NAMES
from astrotrading.search import Event

_PRIME = "\u00b4"


def format_longitude(longitude: float) -> str:
    """Format ecliptic longitude as degrees, arcminutes, and sign name."""
    arcminutes = int((longitude % 360.0) * 60.0 + 0.5)
    if arcminutes >= 360 * 60:
        arcminutes = 0
    sign_index = arcminutes // (30 * 60)
    within = arcminutes % (30 * 60)
    degrees = within // 60
    minutes = within % 60
    return f"{degrees}{_PRIME}{minutes:02d} {SIGN_NAMES[sign_index]}"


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


def format_event(event: Event) -> str:
    return (
        f"{format_clock(event.moment)} {event.planet}, "
        f"{format_longitude(event.planet_longitude)}, {event.aspect}, "
        f"{event.angle} {format_longitude(event.angle_longitude)}."
    )


def _is_repeated_hour(local: datetime) -> bool:
    earlier = local.replace(fold=0)
    later = local.replace(fold=1)
    return earlier.utcoffset() != later.utcoffset()
