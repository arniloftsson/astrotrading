import unittest
from datetime import date, datetime, timedelta, timezone

from astrotrading.angles import signed_delta
from astrotrading.constants import ANGLES, ASPECT_TARGETS, NEW_YORK
from astrotrading.format import format_clock, format_event
from astrotrading.search import (
    events_for_date,
    moon_events_for_week,
    new_york_day_bounds,
    new_york_week_bounds,
)
from astrotrading.sky import SkyCalculator

FIXTURE = date(2026, 12, 30)
SLOW_PLANETS = (
    "Sun",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
    "Pluto",
)
LINE = (
    r"^(?:\d{1,2}:\d{2}(?:[+-]\d{2}:\d{2})?) "
    r"[A-Z][a-z]+, \d{1,2}´\d{2} [A-Z][a-z]+, "
    r"(?:Conjunction|Sextile|Square|Trine|Opposition), "
    r"(?:Ascendant|MC) \d{1,2}´\d{2} [A-Z][a-z]+\.$"
)


class DayBoundsTests(unittest.TestCase):
    def test_ordinary_day_is_24_hours(self) -> None:
        start, end = new_york_day_bounds(FIXTURE)
        self.assertEqual(end - start, timedelta(hours=24))

    def test_spring_forward_is_23_hours(self) -> None:
        start, end = new_york_day_bounds(date(2026, 3, 8))
        self.assertEqual(end.timestamp() - start.timestamp(), 23 * 3600)

    def test_fall_back_is_25_hours(self) -> None:
        start, end = new_york_day_bounds(date(2026, 11, 1))
        self.assertEqual(end.timestamp() - start.timestamp(), 25 * 3600)


class SkyTests(unittest.TestCase):
    def test_fallback_hours_are_different_instants(self) -> None:
        calculator = SkyCalculator()
        first = calculator.at(datetime(2026, 11, 1, 5, 30, tzinfo=timezone.utc))
        second = calculator.at(datetime(2026, 11, 1, 6, 30, tzinfo=timezone.utc))
        gap = abs(second.longitudes["Ascendant"] - first.longitudes["Ascendant"])
        self.assertGreater(min(gap, 360.0 - gap), 10.0)


class FixtureDayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.events = events_for_date(FIXTURE)

    def test_jupiter_has_eight_hits_on_each_angle(self) -> None:
        for angle in ANGLES:
            hits = [event for event in self.events if event.planet == "Jupiter" and event.angle == angle]
            self.assertEqual(len(hits), 8, angle)
            self.assertEqual(sum(event.aspect == "Conjunction" for event in hits), 1)
            self.assertEqual(sum(event.aspect == "Opposition" for event in hits), 1)
            self.assertEqual(sum(event.aspect == "Sextile" for event in hits), 2)
            self.assertEqual(sum(event.aspect == "Square" for event in hits), 2)
            self.assertEqual(sum(event.aspect == "Trine" for event in hits), 2)

    def test_each_planet_stays_near_one_pass(self) -> None:
        # A civil day is about one sidereal turn. Fast planets, including
        # Mercury and the Moon, can finish with 7, 8, or 9 hits.
        for planet in (*SLOW_PLANETS, "Moon"):
            for angle in ANGLES:
                count = sum(
                    event.planet == planet and event.angle == angle for event in self.events
                )
                self.assertIn(count, (7, 8, 9), f"{angle} {planet}")

    def test_first_line_of_the_fixture_day(self) -> None:
        self.assertEqual(
            format_event(self.events[0]),
            "0:03 Saturn, 8\u00b416 Aries, Opposition, Ascendant 8\u00b416 Libra.",
        )

    def test_lines_match_the_format_and_stay_inside_the_day(self) -> None:
        import re

        pattern = re.compile(LINE)
        start, end = new_york_day_bounds(FIXTURE)
        previous = None
        for event in self.events:
            self.assertRegex(format_event(event), pattern)
            self.assertEqual(event.moment.date(), FIXTURE)
            self.assertGreaterEqual(event.moment, start)
            self.assertLess(event.moment, end)
            if previous is not None:
                self.assertGreaterEqual(event_minute(event), event_minute(previous))
            previous = event

    def test_stored_longitudes_are_the_exact_aspect(self) -> None:
        for event in self.events:
            separation = (event.angle_longitude - event.planet_longitude) % 360.0
            self.assertLess(_distance_to_aspect(separation, event.aspect), 1e-6)

    def test_kerykeion_brackets_the_reported_instant(self) -> None:
        calculator = SkyCalculator()
        sample = self.events[::17]
        for event in sample:
            root = event.moment.astimezone(timezone.utc)
            second = root.replace(microsecond=0)
            targets = [degrees for degrees, name in ASPECT_TARGETS if name == event.aspect]
            bracketed = False
            for target in targets:
                before = _delta(calculator, second, event, target)
                after = _delta(calculator, second + timedelta(seconds=1), event, target)
                if before < 0.0 <= after or abs(before) < 1e-8:
                    bracketed = True
                    self.assertLess(abs(before), 0.02)
            self.assertTrue(bracketed, format_event(event))
            self.assertEqual(format_clock(event.moment), format_clock(second.astimezone(NEW_YORK)))


class WeekBoundsTests(unittest.TestCase):
    def test_week_runs_monday_to_monday(self) -> None:
        start, end = new_york_week_bounds(date(2026, 12, 30))
        self.assertEqual(start.date(), date(2026, 12, 28))
        self.assertEqual(end.date(), date(2027, 1, 4))
        self.assertEqual(start.hour, 0)
        self.assertEqual(end.hour, 0)


class FixtureWeekTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.events = moon_events_for_week(FIXTURE)

    def test_week_lists_moon_aspects_inside_the_week(self) -> None:
        start, end = new_york_week_bounds(FIXTURE)
        self.assertTrue(self.events)
        partners = {event.planet for event in self.events}
        self.assertNotIn("Moon", partners)
        self.assertTrue(partners <= {"Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"})
        for event in self.events:
            self.assertEqual(event.angle, "Moon")
            self.assertGreaterEqual(event.moment, start)
            self.assertLess(event.moment, end)
            separation = (event.angle_longitude - event.planet_longitude) % 360.0
            self.assertLess(_distance_to_aspect(separation, event.aspect), 1e-6)


class DaylightSavingTests(unittest.TestCase):
    def test_spring_forward_day_has_no_skipped_hour(self) -> None:
        events = events_for_date(date(2026, 3, 8))
        self.assertTrue(events)
        for event in events:
            self.assertEqual(event.moment.date(), date(2026, 3, 8))
            self.assertNotEqual(event.moment.hour, 2)

    def test_fall_back_repeated_hour_uses_offsets(self) -> None:
        events = events_for_date(date(2026, 11, 1))
        self.assertTrue(events)
        repeated = [event for event in events if event.moment.hour == 1]
        for event in events:
            self.assertEqual(event.moment.date(), date(2026, 11, 1))
            clock = format_clock(event.moment)
            if event.moment.hour == 1:
                self.assertTrue(clock.endswith("-04:00") or clock.endswith("-05:00"), clock)
            else:
                self.assertEqual(clock.count(":"), 1, clock)
        self.assertEqual(len(repeated), sum(event.moment.hour == 1 for event in events))


def event_minute(event) -> float:
    return event.moment.replace(second=0, microsecond=0).timestamp()


def _distance_to_aspect(separation: float, aspect: str) -> float:
    targets = [degrees for degrees, name in ASPECT_TARGETS if name == aspect]
    return min(abs(signed_delta(separation, 0.0, target)) for target in targets)


def _delta(calculator: SkyCalculator, moment: datetime, event, target: float) -> float:
    sky = calculator.at(moment)
    return signed_delta(sky.longitudes[event.angle], sky.longitudes[event.planet], target)


if __name__ == "__main__":
    unittest.main()
