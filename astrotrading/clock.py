from datetime import datetime, timedelta, timezone

from astrotrading.constants import NEW_YORK
from astrotrading.errors import CalculationError
from astrotrading.search import new_york_day_bounds


def chart_instant(moment: datetime) -> datetime:
    """Nearest whole second, kept inside the event's New York civil day.

    Kerykeion charts are cast to the second. The stored event time can fall
    between two seconds, so the drawing uses the nearer one.
    """
    if moment.tzinfo is None:
        raise CalculationError("A chart time must have a timezone.")
    local = moment.astimezone(NEW_YORK)
    start, end = new_york_day_bounds(local.date())
    utc = local.astimezone(timezone.utc)
    rounded = datetime.fromtimestamp(round(utc.timestamp()), tz=timezone.utc)
    start_utc = start.astimezone(timezone.utc)
    end_utc = end.astimezone(timezone.utc)
    if rounded < start_utc:
        rounded = start_utc
    if rounded >= end_utc:
        rounded = end_utc - timedelta(seconds=1)
    return rounded.astimezone(NEW_YORK)
