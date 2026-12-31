import unittest
from datetime import datetime, timezone

from astrotrading.constants import NEW_YORK
from astrotrading.format import (
    format_absolute_decimal,
    format_clock,
    format_copied_price_levels,
    format_copied_times,
    format_copied_week_times,
    format_event,
    format_longitude,
    format_price_aspect_line,
    format_utc_minute,
    format_week_event,
    nearest_price_level,
    output_price_level,
    output_week_price_level,
    price_aspect_rows,
    reduced_price,
    reduced_week_price,
)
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

    def test_copied_time_is_the_utc_minute(self) -> None:
        evening = datetime(2026, 12, 30, 21, 35, 42, tzinfo=NEW_YORK)
        self.assertEqual(format_utc_minute(evening), "2026-12-31 02:35")
        afternoon = datetime(2026, 12, 30, 14, 35, tzinfo=NEW_YORK)
        self.assertEqual(format_utc_minute(afternoon), "2026-12-30 19:35")

    def test_copied_times_keep_list_order(self) -> None:
        events = [
            Event(
                moment=datetime(2026, 12, 30, 9, 45, tzinfo=NEW_YORK),
                planet="Uranus",
                planet_longitude=63.0,
                aspect="Square",
                angle="Ascendant",
                angle_longitude=153.0,
            ),
            Event(
                moment=datetime(2026, 12, 30, 21, 35, tzinfo=NEW_YORK),
                planet="Mars",
                planet_longitude=160.0,
                aspect="Trine",
                angle="MC",
                angle_longitude=40.0,
            ),
        ]
        self.assertEqual(
            format_copied_times(events),
            "2026-12-30 14:45, Uranus 3\u00b400 Gemini Square Ascendant\n"
            "2026-12-31 02:35, Mars 10\u00b400 Virgo Trine MC",
        )

    def test_week_line_and_copy_name_the_moon(self) -> None:
        event = Event(
            moment=datetime(2026, 12, 30, 9, 45, tzinfo=NEW_YORK),
            planet="Uranus",
            planet_longitude=150 + 3 + 5 / 60,
            aspect="Square",
            angle="Moon",
            angle_longitude=60 + 3 + 5 / 60,
        )
        self.assertEqual(
            format_week_event(event),
            "2026-12-30 9:45 Uranus, 3\u00b405 Virgo, Square, Moon 3\u00b405 Gemini.",
        )
        self.assertEqual(
            format_copied_week_times([event]),
            "2026-12-30 14:45, Uranus 3\u00b405 Virgo Square Moon",
        )

    def test_week_price_reduction_and_span(self) -> None:
        self.assertEqual(reduced_week_price(36000), 360)
        self.assertEqual(reduced_week_price(3600), 360)
        self.assertEqual(reduced_week_price(10000), 1000)
        self.assertEqual(reduced_week_price(1000), 1000)
        self.assertEqual(output_week_price_level(362.0, 36000), 36200.0)
        self.assertEqual(output_week_price_level(362.0, 3600), 3620.0)
        rows = price_aspect_rows(
            {"Uranus": 62.0},
            36000,
            span=30.0,
            reduce=reduced_week_price,
        )
        self.assertTrue(rows)
        self.assertTrue(all(abs(level - 360.0) <= 30.0 for level, _planet, _position, _aspect in rows))
        copied = format_copied_price_levels(
            {"Uranus": 62.0},
            36000,
            span=30.0,
            reduce=reduced_week_price,
            scale=output_week_price_level,
        )
        self.assertTrue(copied)
        for line in copied.splitlines():
            level = float(line.split(",", 1)[0])
            self.assertLessEqual(abs(level - 36000.0), 3000.0)

    def test_price_over_10000_is_divided_by_10(self) -> None:
        self.assertEqual(reduced_price(36000), 3600)
        self.assertEqual(reduced_price(10000), 10000)
        self.assertEqual(reduced_price(360000), 3600)

    def test_nearest_uranus_price_level(self) -> None:
        self.assertEqual(nearest_price_level(62.0, 36000), 3662.0)
        self.assertEqual(nearest_price_level(62.0, 3900), 4022.0)
        self.assertEqual(nearest_price_level(62.5, 36000), 3662.5)

    def test_uranus_price_aspects_near_3600(self) -> None:
        rows = price_aspect_rows({"Uranus": 62.0}, 36000)
        found = {(level, aspect) for level, planet, position, aspect in rows}
        self.assertIn((3662.0, "Conjunction"), found)
        self.assertIn((3722.0, "Sextile"), found)
        self.assertIn((3752.0, "Square"), found)
        self.assertTrue(all(abs(level - 3600.0) <= 180.0 for level, _aspect in found))
        self.assertNotIn((4022.0, "Conjunction"), found)
        self.assertEqual(
            format_price_aspect_line(3482.0, "Uranus", 62.5, "Trine"),
            "3482,  Uranus 2\u00b430 Gemini Trine",
        )
        self.assertEqual(output_price_level(3662.0, 36000), 36620.0)
        self.assertEqual(output_price_level(3662.0, 3600), 3662.0)
        copied = format_copied_price_levels({"Uranus": 62.0}, 36000)
        self.assertIn("37220,  Uranus 2\u00b400 Gemini Sextile", copied.splitlines())

    def test_absolute_decimal_converts_degree_and_minute(self) -> None:
        self.assertEqual(format_absolute_decimal(62.0), "62.00")
        self.assertEqual(format_absolute_decimal(62.5), "62.50")
        self.assertEqual(format_absolute_decimal(0.0), "0.00")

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
