import csv
import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QDate
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from astrotrading.chart import natal_chart_details, natal_chart_svg
from astrotrading.constants import NEW_YORK
from astrotrading.errors import CalculationError
from astrotrading.format import (
    format_chart_caption,
    format_event,
    format_exact_clock,
    format_week_event,
    nearest_price_level,
    reduced_week_price,
)
from astrotrading.gui import MainWindow
from astrotrading.search import Event


def _event(hour: int, minute: int, second: int, planet: str) -> Event:
    return Event(
        moment=datetime(2026, 12, 30, hour, minute, second, tzinfo=NEW_YORK),
        planet=planet,
        planet_longitude=63 + 5 / 60,
        aspect="Square",
        angle="Ascendant",
        angle_longitude=153 + 5 / 60,
    )


def _wait(predicate, timeout_ms: int = 4000) -> bool:
    waited = 0
    while waited < timeout_ms:
        QCoreApplication.processEvents()
        if predicate():
            return True
        QTest.qWait(20)
        waited += 20
    return predicate()


class ChartTests(unittest.TestCase):
    def test_caption_includes_the_line_and_the_second(self) -> None:
        event = _event(9, 45, 12, "Uranus")
        self.assertEqual(format_exact_clock(event.moment), "9:45:12")
        self.assertEqual(
            format_chart_caption(event),
            "9:45 Uranus, 3\u00b405 Gemini, Square, Ascendant 3\u00b405 Virgo.\n9:45:12",
        )

    def test_fallback_caption_keeps_the_offset(self) -> None:
        from datetime import timezone

        first = datetime(2026, 11, 1, 5, 30, 12, tzinfo=timezone.utc)
        second = datetime(2026, 11, 1, 6, 30, 12, tzinfo=timezone.utc)
        self.assertEqual(format_exact_clock(first), "1:30:12-04:00")
        self.assertEqual(format_exact_clock(second), "1:30:12-05:00")

    def test_natal_chart_is_new_york_placidus(self) -> None:
        moment = datetime(2026, 12, 30, 0, 3, 12, tzinfo=NEW_YORK)
        svg = natal_chart_svg(moment)
        details = natal_chart_details(moment)
        self.assertIn("New York", details)
        self.assertIn("Placidus", details)
        self.assertIn("Ascendant", details)
        self.assertNotIn("var(", svg)
        self.assertIn("viewBox", svg)


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_list_matches_the_command_line_and_a_click_draws_the_chart(self) -> None:
        events = [_event(0, 3, 12, "Saturn"), _event(0, 4, 8, "Sun")]
        with patch("astrotrading.gui.events_for_date", return_value=events):
            window = MainWindow(date(2026, 12, 30))
            window.show()
            self.assertTrue(_wait(lambda: window._list.count() == 2))
            self.assertEqual(window.windowTitle(), "AstroTrading 2026-12-30")
            self.assertIsNone(window._chart._renderer)
            self.assertEqual(
                [window._list.item(row).text() for row in range(window._list.count())],
                [format_event(event) for event in events],
            )
            splitter_width = window._splitter.width()
            right_width = window._splitter.sizes()[1]
            self.assertAlmostEqual(right_width / splitter_width, 2 / 3, delta=0.03)
            self.assertGreaterEqual(
                window._chart.height(),
                window._right_tabs.height() - window._right_tabs.tabBar().height() - 8,
            )
            self.assertIn("New York", window._positions.text())
            self.assertIn("Uranus", window._positions.text())
            self.assertNotIn("Price ", window._positions.text())
            window._price.setText("36000")
            window._on_price_set()
            positions = window._positions.text()
            self.assertIn("Price 36000.00", positions)
            uranus_line = next(line for line in positions.splitlines() if line.startswith("Uranus"))
            parts = uranus_line.split()
            self.assertEqual(len(parts), 3)
            degree = window._day_pane._planet_degrees["Uranus"]
            self.assertAlmostEqual(
                float(parts[2]),
                nearest_price_level(degree, 36000) * 10,
                places=2,
            )
            window._list.setCurrentRow(0)
            QCoreApplication.processEvents()
            self.assertIsNotNone(window._chart._renderer)
            window._copy.click()
            copied = QApplication.clipboard().text().splitlines()
            self.assertEqual(
                copied[:2],
                [
                    "2026-12-30 05:03, Saturn 3\u00b405 Gemini Square Ascendant",
                    "2026-12-30 05:04, Sun 3\u00b405 Gemini Square Ascendant",
                ],
            )
            self.assertTrue(any(",  Uranus " in line for line in copied[2:]))
            self.assertTrue(all(abs(float(line.split(",", 1)[0]) - 36000.0) <= 1800.0 for line in copied[2:]))
            self.assertTrue(all(" Gemini " in line or "´" in line for line in copied[2:]))
            window.close()

    def test_changing_the_day_reloads_the_list_and_clears_the_chart(self) -> None:
        first = [_event(0, 3, 12, "Saturn")]
        second = [
            Event(
                moment=datetime(2026, 12, 29, 8, 15, 4, tzinfo=NEW_YORK),
                planet="Mars",
                planet_longitude=153 + 5 / 60,
                aspect="Trine",
                angle="MC",
                angle_longitude=33 + 5 / 60,
            )
        ]

        def finder(day: date) -> list[Event]:
            return first if day == date(2026, 12, 30) else second

        with patch("astrotrading.gui.events_for_date", side_effect=finder):
            window = MainWindow(date(2026, 12, 30))
            window.show()
            self.assertTrue(_wait(lambda: window._list.count() == 1))
            window._list.setCurrentRow(0)
            QCoreApplication.processEvents()
            before = window._positions.text()
            window._date.setDate(QDate(2026, 12, 29))
            self.assertTrue(
                _wait(
                    lambda: window._list.count() == 1
                    and window._list.item(0).text() == format_event(second[0])
                )
            )
            self.assertIsNone(window._chart._renderer)
            self.assertEqual(window.windowTitle(), "AstroTrading 2026-12-29")
            self.assertIn("2026-12-29", window._positions.text())
            self.assertNotEqual(before, window._positions.text())
            window.close()

    def test_failed_day_keeps_the_previous_list(self) -> None:
        events = [_event(0, 3, 12, "Saturn")]

        def finder(day: date) -> list[Event]:
            if day == date(2026, 12, 30):
                return events
            raise CalculationError("backend down")

        with patch("astrotrading.gui.events_for_date", side_effect=finder):
            window = MainWindow(date(2026, 12, 30))
            window.show()
            self.assertTrue(_wait(lambda: window._list.count() == 1))
            window._date.setDate(QDate(2026, 12, 29))
            self.assertTrue(_wait(lambda: window.statusBar().currentMessage() == "backend down"))
            self.assertEqual(window._list.count(), 1)
            self.assertEqual(window._list.item(0).text(), format_event(events[0]))
            self.assertEqual(window._date.date(), QDate(2026, 12, 30))
            self.assertIsNone(window._chart._renderer)
            window.close()

    def test_week_tab_lists_moon_aspects_and_shares_the_price(self) -> None:
        day_events = [_event(0, 3, 12, "Saturn")]
        week_events = [
            Event(
                moment=datetime(2026, 12, 30, 9, 45, 12, tzinfo=NEW_YORK),
                planet="Uranus",
                planet_longitude=153 + 5 / 60,
                aspect="Square",
                angle="Moon",
                angle_longitude=63 + 5 / 60,
            )
        ]
        with (
            patch("astrotrading.gui.events_for_date", return_value=day_events),
            patch("astrotrading.gui.moon_events_for_week", return_value=week_events),
        ):
            window = MainWindow(date(2026, 12, 30))
            window.show()
            self.assertTrue(_wait(lambda: window._list.count() == 1))
            self.assertEqual(window._tabs.tabText(0), "Day")
            self.assertEqual(window._tabs.tabText(1), "Week")
            self.assertEqual(window._tabs.currentIndex(), 0)
            window._tabs.setCurrentIndex(1)
            self.assertTrue(_wait(lambda: window._week_pane._list.count() == 1))
            self.assertEqual(
                window._week_pane._list.item(0).text(),
                format_week_event(week_events[0]),
            )
            window._week_pane._price.setText("36000")
            window._on_price_edited(window._week_pane)
            self.assertEqual(window._day_pane._price.text(), "36000")
            self.assertEqual(window._week_pane._price.text(), "36000")
            self.assertIn("Price 36000.00", window._week_pane._positions.text())
            uranus_line = next(
                line
                for line in window._week_pane._positions.text().splitlines()
                if line.startswith("Uranus")
            )
            parts = uranus_line.split()
            degree = window._week_pane._planet_degrees["Uranus"]
            expected = nearest_price_level(
                degree,
                36000,
                reduce=reduced_week_price,
            ) * 100
            self.assertAlmostEqual(float(parts[2]), expected, places=2)
            window._week_pane._list.setCurrentRow(0)
            QCoreApplication.processEvents()
            self.assertIsNotNone(window._week_pane._chart._renderer)
            window._week_pane._copy.click()
            copied = QApplication.clipboard().text().splitlines()
            self.assertEqual(
                copied[0],
                "2026-12-30 14:45, Uranus 3\u00b405 Virgo Square Moon",
            )
            self.assertTrue(copied[1:])
            self.assertTrue(
                all(abs(float(line.split(",", 1)[0]) - 36000.0) <= 3000.0 for line in copied[1:])
            )
            window.close()

    def test_data_tab_saves_the_selected_line(self) -> None:
        day_events = [_event(0, 3, 12, "Saturn")]
        week_events = [
            Event(
                moment=datetime(2026, 12, 30, 9, 45, 12, tzinfo=NEW_YORK),
                planet="Uranus",
                planet_longitude=153 + 5 / 60,
                aspect="Square",
                angle="Moon",
                angle_longitude=63 + 5 / 60,
            )
        ]
        with tempfile.TemporaryDirectory() as folder:
            data_dir = Path(folder)
            with (
                patch("astrotrading.gui.events_for_date", return_value=day_events),
                patch("astrotrading.gui.moon_events_for_week", return_value=week_events),
            ):
                window = MainWindow(date(2026, 12, 30), data_dir=data_dir)
                window.show()
                self.assertTrue(_wait(lambda: window._list.count() == 1))
                window._form._save.click()
                self.assertEqual(window.statusBar().currentMessage(), "Select a line before saving.")
                window._list.setCurrentRow(0)
                window._right_tabs.setCurrentIndex(1)
                QCoreApplication.processEvents()
                self.assertEqual(window._form._planet.text(), "Saturn")
                self.assertEqual(window._form._angle.text(), "Ascendant")
                self.assertIn("2026-12-30", window._form._datetime.text())
                window._form._direction.setCurrentText("Sell")
                window._form._trade_type.setCurrentText("Reversal")
                window._form._bars["standard"]["0"].setChecked(True)
                window._form._bars["aggressive"]["+2+"].setChecked(True)
                window._form._chart_5m.setCurrentText("Range")
                window._form._chart_1m.setCurrentText("Shifting")
                window._form._notes.setPlainText("first note")
                window._form._save.click()
                window._tabs.setCurrentIndex(1)
                self.assertTrue(_wait(lambda: window._week_pane._list.count() == 1))
                window._week_pane._list.setCurrentRow(0)
                window._week_pane._right_tabs.setCurrentIndex(1)
                QCoreApplication.processEvents()
                self.assertEqual(window._week_pane._form._angle.text(), "Moon")
                window._week_pane._form._direction.setCurrentText("Buy")
                window._week_pane._form._trade_type.setCurrentText("Protrend")
                window._week_pane._form._chart_5m.setCurrentText("Trend")
                window._week_pane._form._chart_1m.setCurrentText("Trend")
                window._week_pane._form._save.click()
                window.close()

            with (data_dir / "day.csv").open(encoding="utf-8", newline="") as handle:
                day_rows = list(csv.DictReader(handle))
            with (data_dir / "week.csv").open(encoding="utf-8", newline="") as handle:
                week_rows = list(csv.DictReader(handle))
            self.assertEqual(len(day_rows), 1)
            self.assertEqual(day_rows[0]["direction"], "Sell")
            self.assertEqual(day_rows[0]["trade_type"], "Reversal")
            self.assertEqual(day_rows[0]["standard_0"], "1")
            self.assertEqual(day_rows[0]["standard_-1"], "0")
            self.assertEqual(day_rows[0]["aggressive_+2+"], "1")
            self.assertEqual(day_rows[0]["planet"], "Saturn")
            self.assertEqual(day_rows[0]["notes"], "first note")
            self.assertEqual(len(week_rows), 1)
            self.assertEqual(week_rows[0]["angle"], "Moon")
            self.assertEqual(week_rows[0]["planet"], "Uranus")
            self.assertEqual(week_rows[0]["standard_0"], "0")


if __name__ == "__main__":
    unittest.main()
