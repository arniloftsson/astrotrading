import unittest
from datetime import date, datetime
from io import StringIO
from unittest.mock import patch

from astrotrading.cli import main
from astrotrading.constants import NEW_YORK
from astrotrading.errors import CalculationError
from astrotrading.search import Event


class CliTests(unittest.TestCase):
    def test_help(self) -> None:
        stdout = StringIO()
        with patch("sys.stdout", stdout):
            self.assertEqual(main(["--help"]), 0)
        self.assertIn("YYYY-MM-DD", stdout.getvalue())

    def test_extra_argument(self) -> None:
        stderr = StringIO()
        with patch("sys.stderr", stderr):
            self.assertEqual(main(["2026-12-30", "extra"]), 2)
        self.assertIn("Usage:", stderr.getvalue())

    def test_invalid_date(self) -> None:
        stderr = StringIO()
        with patch("sys.stderr", stderr):
            self.assertEqual(main(["2026-02-31"]), 2)
            self.assertEqual(main(["30-12-2026"]), 2)
        self.assertEqual(stderr.getvalue().count("Expected a date as YYYY-MM-DD."), 2)

    def test_no_date_uses_new_york_today(self) -> None:
        event = Event(
            moment=datetime(2026, 12, 30, 9, 45, tzinfo=NEW_YORK),
            planet="Uranus",
            planet_longitude=63 + 5 / 60,
            aspect="Square",
            angle="Ascendant",
            angle_longitude=153 + 5 / 60,
        )
        stdout = StringIO()
        with (
            patch("astrotrading.cli.new_york_today", return_value=date(2026, 12, 30)),
            patch("astrotrading.cli.events_for_date", return_value=[event]) as finder,
            patch("sys.stdout", stdout),
        ):
            self.assertEqual(main([]), 0)
        finder.assert_called_once_with(date(2026, 12, 30))
        self.assertEqual(
            stdout.getvalue(),
            "9:45 Uranus, 3\u00b405 Gemini, Square, Ascendant 3\u00b405 Virgo.\n",
        )

    def test_calculation_failure(self) -> None:
        stderr = StringIO()
        with (
            patch("astrotrading.cli.events_for_date", side_effect=CalculationError("backend down")),
            patch("sys.stderr", stderr),
        ):
            self.assertEqual(main(["2026-12-30"]), 1)
        self.assertEqual(stderr.getvalue(), "backend down\n")


if __name__ == "__main__":
    unittest.main()
