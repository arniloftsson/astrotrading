from datetime import datetime, timezone

from kerykeion import AstrologicalSubjectFactory, ChartDataFactory, ChartDrawer, KerykeionException

from astrotrading.clock import chart_instant
from astrotrading.constants import LATITUDE, LONGITUDE, NEW_YORK, PLANETS, POINT_ATTRIBUTES
from astrotrading.errors import CalculationError
from astrotrading.format import format_exact_clock, format_longitude

CHART_POINTS = (
    *PLANETS,
    "Ascendant",
    "Medium_Coeli",
    "Descendant",
    "Imum_Coeli",
)

HOUSE_FIELDS = (
    ("1", "first_house"),
    ("2", "second_house"),
    ("3", "third_house"),
    ("4", "fourth_house"),
    ("5", "fifth_house"),
    ("6", "sixth_house"),
    ("7", "seventh_house"),
    ("8", "eighth_house"),
    ("9", "ninth_house"),
    ("10", "tenth_house"),
    ("11", "eleventh_house"),
    ("12", "twelfth_house"),
)


def natal_chart_svg(moment: datetime) -> str:
    """Kerykeion natal wheel for New York at this instant."""
    subject = _subject(moment)
    try:
        chart_data = ChartDataFactory.create_natal_chart_data(
            subject,
            active_points=list(CHART_POINTS),
        )
        return ChartDrawer(
            chart_data,
            chart_language="EN",
            theme="classic",
        ).generate_wheel_only_svg_string(remove_css_variables=True)
    except (KerykeionException, ValueError, OSError) as exc:
        raise CalculationError(f"Could not draw the chart: {exc}") from exc


def natal_chart_details(moment: datetime) -> str:
    """Heading and chart text shown beside the wheel."""
    subject = _subject(moment)
    instant = chart_instant(moment)
    lines = [
        "New York",
        f"{instant.date().isoformat()}  {format_exact_clock(moment)}",
        "40.7128° N, 74.0060° W",
        "Tropical, Placidus",
        "",
    ]
    for name in PLANETS:
        point = getattr(subject, POINT_ATTRIBUTES[name])
        retro = " R" if point.retrograde else ""
        lines.append(f"{name:<10} {format_longitude(point.abs_pos)}{retro}")
    lines.append("")
    lines.append(f"{'Ascendant':<10} {format_longitude(subject.ascendant.abs_pos)}")
    lines.append(f"{'MC':<10} {format_longitude(subject.medium_coeli.abs_pos)}")
    lines.append("")
    for number, field in HOUSE_FIELDS:
        cusp = getattr(subject, field)
        lines.append(f"{'House ' + number:<10} {format_longitude(cusp.abs_pos)}")
    return "\n".join(lines)


def _subject(moment: datetime):
    instant = chart_instant(moment).astimezone(timezone.utc)
    try:
        return AstrologicalSubjectFactory.from_iso_utc_time(
            "New York",
            instant.strftime("%Y-%m-%dT%H:%M:%SZ"),
            city="New York",
            nation="US",
            lng=LONGITUDE,
            lat=LATITUDE,
            tz_str=str(NEW_YORK),
            online=False,
            houses_system_identifier="P",
            active_points=list(CHART_POINTS),
            calculate_lunar_phase=False,
            suppress_geonames_warning=True,
        )
    except (KerykeionException, ValueError, OSError) as exc:
        raise CalculationError(f"Could not draw the chart: {exc}") from exc
