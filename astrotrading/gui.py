from datetime import date, datetime

from PySide6.QtCore import QByteArray, QDate, QObject, QRectF, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QDateEdit,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from astrotrading.chart import natal_chart_svg
from astrotrading.constants import NEW_YORK, PLANETS
from astrotrading.errors import CalculationError
from astrotrading.format import (
    absolute_decimal,
    format_absolute_decimal,
    format_clock,
    format_copied_price_levels,
    format_copied_times,
    format_copied_week_times,
    format_event,
    format_week_event,
    nearest_price_level,
    output_price_level,
    output_week_price_level,
    reduced_price,
    reduced_week_price,
)
from astrotrading.search import Event, events_for_date, moon_events_for_week, new_york_week_bounds
from astrotrading.sky import SkyCalculator

PROMPT = "Select a line to show the chart."


class ChartView(QWidget):
    """Scales the natal wheel to the right pane."""

    def __init__(self) -> None:
        super().__init__()
        self._renderer: QSvgRenderer | None = None

    def set_svg(self, svg: str | None) -> None:
        if svg is None:
            self._renderer = None
        else:
            self._renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("white"))
        if self._renderer is None or not self._renderer.isValid():
            painter.setPen(QColor("#333333"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, PROMPT)
            return
        target = self.rect().adjusted(8, 8, -8, -8)
        source = self._renderer.defaultSize()
        if source.width() <= 0 or source.height() <= 0 or target.width() <= 0 or target.height() <= 0:
            return
        scaled = source.scaled(target.size(), Qt.AspectRatioMode.KeepAspectRatio)
        x = target.x() + (target.width() - scaled.width()) / 2
        y = target.y() + (target.height() - scaled.height()) / 2
        self._renderer.render(painter, QRectF(x, y, scaled.width(), scaled.height()))


class PeriodWorker(QObject):
    finished = Signal(int, object, object)

    def __init__(self, generation: int, day: date, loader) -> None:
        super().__init__()
        self._generation = generation
        self._day = day
        self._loader = loader

    def run(self) -> None:
        try:
            events = self._loader(self._day)
        except CalculationError as exc:
            self.finished.emit(self._generation, None, str(exc))
        except Exception as exc:  # noqa: BLE001
            self.finished.emit(self._generation, None, str(exc))
        else:
            self.finished.emit(self._generation, events, None)


class PeriodPane(QWidget):
    """One Day or Week tab: list, chart, price field, and planet positions."""

    priceEdited = Signal(object)

    def __init__(self, mode: str, day: date, sky: SkyCalculator) -> None:
        super().__init__()
        self._mode = mode
        self._sky = sky
        self._generation = 0
        self._threads: list[QThread] = []
        self._events: list[Event] = []
        self._listed_day: date | None = None
        self._requested_day = day
        self._loaded_week: date | None = None
        self._price_value: float | None = None
        self._planet_degrees: dict[str, float] = {}
        self._build(day)

    def _build(self, day: date) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(6, 6, 6, 6)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Day"))
        self._date = QDateEdit()
        self._date.setCalendarPopup(True)
        self._date.setDisplayFormat("yyyy-MM-dd")
        self._date.setDate(_qdate(day))
        self._date.dateChanged.connect(self._on_date_changed)
        controls.addWidget(self._date)
        self._copy = QPushButton("Copy data")
        self._copy.clicked.connect(self._copy_times)
        controls.addWidget(self._copy)
        controls.addStretch()
        left_layout.addLayout(controls)

        self._list = QListWidget()
        self._list.setFont(QFont("Segoe UI", 11))
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._list.currentRowChanged.connect(self._on_row_changed)
        left_layout.addWidget(self._list, stretch=1)

        price_row = QHBoxLayout()
        price_row.addWidget(QLabel("Price"))
        self._price = QLineEdit()
        self._price.setPlaceholderText("36000")
        self._price.editingFinished.connect(self._on_price_edited)
        price_row.addWidget(self._price)
        left_layout.addLayout(price_row)

        self._positions = QLabel("")
        self._positions.setFont(QFont("Segoe UI", 11))
        self._positions.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._positions.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._positions.setMinimumHeight(310)
        left_layout.addWidget(self._positions)
        splitter.addWidget(left)

        self._chart = ChartView()
        splitter.addWidget(self._chart)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        splitter.setChildrenCollapsible(False)
        self._splitter = splitter
        layout.addWidget(splitter, stretch=1)

    def fit_panes(self) -> None:
        width = self._splitter.width()
        if width <= 0:
            return
        right = round(width * 2 / 3)
        self._splitter.setSizes([width - right, right])

    def set_price_text(self, text: str) -> None:
        if self._price.text() == text:
            return
        self._price.blockSignals(True)
        self._price.setText(text)
        self._price.blockSignals(False)

    def apply_price(self, price: float | None) -> None:
        self._price_value = price
        self.refresh_positions()

    def refresh_positions(self) -> None:
        now = datetime.now(NEW_YORK)
        try:
            sky = self._sky.at(now)
        except CalculationError as exc:
            self._positions.setText(str(exc))
            return
        lines = [f"Now {format_clock(now)} New York"]
        if self._price_value is not None:
            lines.append(f"Price {self._price_value:.2f}")
        lines.append("")
        self._planet_degrees = {
            planet: absolute_decimal(sky.longitudes[planet]) for planet in PLANETS
        }
        for planet in PLANETS:
            longitude = sky.longitudes[planet]
            line = f"{planet:<10} {format_absolute_decimal(longitude)}"
            if self._price_value is not None:
                line += f"  {self._shown_level(absolute_decimal(longitude)):.2f}"
            lines.append(line)
        self._positions.setText("\n".join(lines))

    def load(self, day: date) -> None:
        if self._mode == "week":
            week_start = new_york_week_bounds(day)[0].date()
            if self._loaded_week == week_start and self._listed_day is not None:
                self._listed_day = day
                self._requested_day = day
                return
        self._generation += 1
        self._requested_day = day
        self._clear_chart()
        self._list.blockSignals(True)
        self._list.clear()
        self._list.blockSignals(False)
        self._list.setEnabled(False)
        label = day.isoformat() if self._mode == "day" else f"week of {new_york_week_bounds(day)[0].date().isoformat()}"
        self._set_status(f"Calculating {label}…")

        thread = QThread(self)
        loader = events_for_date if self._mode == "day" else moon_events_for_week
        worker = PeriodWorker(self._generation, day, loader)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_loaded)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(lambda: self._threads.remove(thread) if thread in self._threads else None)
        self._threads.append(thread)
        thread._worker = worker  # type: ignore[attr-defined]
        thread.start()

    def _shown_level(self, degree: float) -> float:
        if self._mode == "week":
            level = nearest_price_level(degree, self._price_value, reduce=reduced_week_price)
            return output_week_price_level(level, self._price_value)
        level = nearest_price_level(degree, self._price_value)
        return output_price_level(level, self._price_value)

    def _format_line(self, event: Event) -> str:
        if self._mode == "week":
            return format_week_event(event)
        return format_event(event)

    def _on_price_edited(self) -> None:
        self.priceEdited.emit(self)

    def _copy_times(self) -> None:
        events = [
            self._list.item(row).data(Qt.ItemDataRole.UserRole)
            for row in range(self._list.count())
        ]
        if self._mode == "week":
            text = format_copied_week_times(events)
        else:
            text = format_copied_times(events)
        copied = f"Copied {len(events)} UTC times"
        if self._price_value is not None and self._planet_degrees:
            if self._mode == "week":
                levels = format_copied_price_levels(
                    self._planet_degrees,
                    self._price_value,
                    span=30.0,
                    reduce=reduced_week_price,
                    scale=output_week_price_level,
                )
            else:
                levels = format_copied_price_levels(self._planet_degrees, self._price_value)
            if levels:
                text = f"{text}\n{levels}" if text else levels
                copied += " and price levels"
        QApplication.clipboard().setText(text)
        self._set_status(copied)

    def _on_date_changed(self, chosen) -> None:
        self.load(date(chosen.year(), chosen.month(), chosen.day()))
        window = self.window()
        if isinstance(window, MainWindow):
            window.sync_title()

    def _on_loaded(self, generation: int, events: object, error: object) -> None:
        if generation != self._generation:
            return
        self._list.setEnabled(True)
        if error is not None:
            self._restore_listed_day()
            self._set_status(str(error))
            self._fill_list(self._events)
            return
        self._listed_day = self._requested_day
        if self._mode == "week":
            self._loaded_week = new_york_week_bounds(self._requested_day)[0].date()
        self._events = list(events) if isinstance(events, list) else []
        self._fill_list(self._events)
        self._set_status("")

    def _restore_listed_day(self) -> None:
        if self._listed_day is None:
            return
        self._requested_day = self._listed_day
        self._date.blockSignals(True)
        self._date.setDate(_qdate(self._listed_day))
        self._date.blockSignals(False)
        window = self.window()
        if isinstance(window, MainWindow):
            window.sync_title()

    def _fill_list(self, events: list[Event]) -> None:
        self._list.blockSignals(True)
        self._list.clear()
        for event in events:
            item = QListWidgetItem(self._format_line(event))
            item.setData(Qt.ItemDataRole.UserRole, event)
            self._list.addItem(item)
        self._list.clearSelection()
        self._list.setCurrentRow(-1)
        self._list.blockSignals(False)
        self._clear_chart()

    def _clear_chart(self) -> None:
        self._chart.set_svg(None)

    def _on_row_changed(self, row: int) -> None:
        if row < 0:
            self._clear_chart()
            return
        item = self._list.item(row)
        event = item.data(Qt.ItemDataRole.UserRole)
        try:
            svg = natal_chart_svg(event.moment)
        except CalculationError as exc:
            self._set_status(str(exc))
            self._chart.set_svg(None)
            return
        self._chart.set_svg(svg)

    def _set_status(self, message: str) -> None:
        window = self.window()
        if isinstance(window, QMainWindow):
            window.statusBar().showMessage(message)


class MainWindow(QMainWindow):
    def __init__(self, day: date) -> None:
        super().__init__()
        self._price_value: float | None = None
        self._sky = SkyCalculator()
        self._day_pane = PeriodPane("day", day, self._sky)
        self._week_pane = PeriodPane("week", day, self._sky)
        self._day_pane.priceEdited.connect(self._on_price_edited)
        self._week_pane.priceEdited.connect(self._on_price_edited)
        self._build()
        self._day_pane.load(day)
        self._refresh_positions()
        self._position_timer = QTimer(self)
        self._position_timer.setInterval(30_000)
        self._position_timer.timeout.connect(self._refresh_positions)
        self._position_timer.start()

    def _build(self) -> None:
        self.resize(1560, 920)
        self._tabs = QTabWidget()
        self._tabs.addTab(self._day_pane, "Day")
        self._tabs.addTab(self._week_pane, "Week")
        self._tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self._tabs)
        self.sync_title()
        self.statusBar().showMessage("")
        self._bind_day_aliases()

    def _bind_day_aliases(self) -> None:
        """Keep the Day tab reachable under the names the earlier window used."""
        self._date = self._day_pane._date
        self._copy = self._day_pane._copy
        self._list = self._day_pane._list
        self._price = self._day_pane._price
        self._positions = self._day_pane._positions
        self._chart = self._day_pane._chart
        self._splitter = self._day_pane._splitter

    @property
    def _events(self) -> list[Event]:
        return self._day_pane._events

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._fit_panes()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit_panes()

    def sync_title(self) -> None:
        pane = self._tabs.currentWidget()
        day = pane._date.date()
        self.setWindowTitle(f"AstroTrading {day.year():04d}-{day.month():02d}-{day.day():02d}")

    def _on_tab_changed(self, _index: int) -> None:
        pane = self._tabs.currentWidget()
        if pane is self._week_pane and self._week_pane._listed_day is None and self._week_pane._generation == 0:
            chosen = self._week_pane._date.date()
            self._week_pane.load(date(chosen.year(), chosen.month(), chosen.day()))
        self.sync_title()
        self._fit_panes()

    def _on_price_edited(self, pane: PeriodPane) -> None:
        text = pane._price.text().strip()
        self._price_text = text
        for other in (self._day_pane, self._week_pane):
            other.set_price_text(text)
        cleaned = text.replace(",", "")
        if not cleaned:
            self._price_value = None
            self._apply_price()
            return
        try:
            price = float(cleaned)
            reduced_price(price)
            reduced_week_price(price)
            self._price_value = price
        except ValueError:
            self.statusBar().showMessage("Expected a price greater than zero.")
            return
        self._apply_price()

    def _on_price_set(self) -> None:
        self._on_price_edited(self._day_pane)

    def _apply_price(self) -> None:
        self._day_pane.apply_price(self._price_value)
        self._week_pane.apply_price(self._price_value)

    def _refresh_positions(self) -> None:
        self._day_pane.refresh_positions()
        self._week_pane.refresh_positions()

    def _fit_panes(self) -> None:
        self._day_pane.fit_panes()
        self._week_pane.fit_panes()


def _qdate(day: date) -> QDate:
    return QDate(day.year, day.month, day.day)


def run_gui(day: date) -> int:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(day)
    window.show()
    return app.exec()
