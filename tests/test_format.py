import unittest
from datetime import datetime, timezone

from astrotrading.constants import NEW_YORK
from astrotrading.format import format_clock, format_event, format_longitude
from astrotrading.search import Event, event_sort_key


class FormatTests(unittest.TestCase):
    def test_prd_example_line(self) -> None:
        event = Event(
            moment=datetime(2026, 7, 4, 9, 45, tzinfo=NEW_YORK),
            planet="Uranus",
            planet_longitude=60 + 3 + 5 / 60,
            aspect="Square",
            angle="Ascendant",
            angle_longitude=150 + 3 + 5 / 60,
        )
        self.assertEqual(
            format_event(event),
            "9:45 Uranus, 3\u00b405 Gemini, Square, Ascendant 3\u00b405 Virgo.",
        )

    def test_longitude_rounds_to_the_next_sign(self) -> None:
        self.assertEqual(format_longitude(29 + 59.5 / 60), "0\u00b400 Taurus")
        self.assertEqual(format_longitude(359 + 59.6 / 60), "0\u00b400 Aries")

    def test_longitude_keeps_the_arcminute_just_below_a_boundary(self) -> None:
        self.assertEqual(format_longitude(29 + 59.49 / 60), "29\u00b459 Aries")

    def test_clock_has_no_leading_hour_zero(self) -> None:
        self.assertEqual(format_clock(datetime(2026, 1, 15, 0, 5, tzinfo=NEW_YORK)), "0:05")
        self.assertEqual(format_clock(datetime(2026, 1, 15, 15, 2, tzinfo=NEW_YORK)), "15:02")

    def test_fallback_hour_is_disambiguated(self) -> None:
        first = datetime(2026, 11, 1, 5, 30, tzinfo=timezone.utc).astimezone(NEW_YORK)
        second = datetime(2026, 11, 1, 6, 30, tzinfo=timezone.utc).astimezone(NEW_YORK)
        self.assertEqual(format_clock(first), "1:30-04:00")
        self.assertEqual(format_clock(second), "1:30-05:00")

    def test_same_minute_orders_angle_then_planet_then_aspect(self) -> None:
        minute = datetime(2026, 5, 1, 9, 45, tzinfo=NEW_YORK)
        later_second = minute.replace(second=40)
        events = [
            _event(later_second, "MC", "Sun", "Conjunction"),
            _event(minute.replace(second=5), "Ascendant", "Mars", "Trine"),
            _event(minute.replace(second=20), "Ascendant", "Mars", "Sextile"),
            _event(minute.replace(second=10), "Ascendant", "Venus", "Square"),
        ]
        ordered = sorted(events, key=event_sort_key)
        self.assertEqual(
            [(event.angle, event.planet, event.aspect) for event in ordered],
            [
                ("Ascendant", "Venus", "Square"),
                ("Ascendant", "Mars", "Sextile"),
                ("Ascendant", "Mars", "Trine"),
                ("MC", "Sun", "Conjunction"),
            ],
        )


def _event(moment: datetime, angle: str, planet: str, aspect: str) -> Event:
    return Event(
        moment=moment,
        planet=planet,
        planet_longitude=0.0,
        aspect=aspect,
        angle=angle,
        angle_longitude=0.0,
    )


if __name__ == "__main__":
    unittest.main()
