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
    format_event,
    nearest_price_level,
    output_price_level,
    reduced_price,
)
from astrotrading.search import Event, events_for_date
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


class DayWorker(QObject):
    finished = Signal(int, object, object)

    def __init__(self, generation: int, day: date) -> None:
        super().__init__()
        self._generation = generation
        self._day = day

    def run(self) -> None:
        try:
            events = events_for_date(self._day)
        except CalculationError as exc:
            self.finished.emit(self._generation, None, str(exc))
        except Exception as exc:  # noqa: BLE001
            self.finished.emit(self._generation, None, str(exc))
        else:
            self.finished.emit(self._generation, events, None)


class MainWindow(QMainWindow):
    def __init__(self, day: date) -> None:
        super().__init__()
        self._generation = 0
        self._threads: list[QThread] = []
        self._events: list[Event] = []
        self._listed_day: date | None = None
        self._requested_day = day
        self._build(day)
        self._load(day)

    def _build(self, day: date) -> None:
        self.resize(1560, 920)
        root = QWidget()
        layout = QVBoxLayout(root)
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
        self._price.editingFinished.connect(self._on_price_set)
        price_row.addWidget(self._price)
        left_layout.addLayout(price_row)
        self._price_value: float | None = None
        self._planet_degrees: dict[str, float] = {}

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

        self.setCentralWidget(root)
        self._set_title(day)
        self.statusBar().showMessage("")
        self._sky = SkyCalculator()
        self._refresh_positions()
        self._position_timer = QTimer(self)
        self._position_timer.setInterval(30_000)
        self._position_timer.timeout.connect(self._refresh_positions)
        self._position_timer.start()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._fit_panes()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit_panes()

    def _copy_times(self) -> None:
        events = [
            self._list.item(row).data(Qt.ItemDataRole.UserRole)
            for row in range(self._list.count())
        ]
        text = format_copied_times(events)
        copied = f"Copied {len(events)} UTC times"
        if self._price_value is not None and self._planet_degrees:
            levels = format_copied_price_levels(self._planet_degrees, self._price_value)
            if levels:
                text = f"{text}\n{levels}" if text else levels
                copied += " and price levels"
        QApplication.clipboard().setText(text)
        self.statusBar().showMessage(copied)

    def _refresh_positions(self) -> None:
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
                level = nearest_price_level(absolute_decimal(longitude), self._price_value)
                line += f"  {output_price_level(level, self._price_value):.2f}"
            lines.append(line)
        self._positions.setText("\n".join(lines))

    def _on_price_set(self) -> None:
        text = self._price.text().strip().replace(",", "")
        if not text:
            self._price_value = None
            self._refresh_positions()
            return
        try:
            price = float(text)
            reduced_price(price)
            self._price_value = price
        except ValueError:
            self.statusBar().showMessage("Expected a price greater than zero.")
            return
        self._refresh_positions()

    def _fit_panes(self) -> None:
        width = self._splitter.width()
        if width <= 0:
            return
        right = round(width * 2 / 3)
        self._splitter.setSizes([width - right, right])

    def _set_title(self, day: date) -> None:
        self.setWindowTitle(f"AstroTrading {day.isoformat()}")

    def _on_date_changed(self, chosen) -> None:
        self._load(date(chosen.year(), chosen.month(), chosen.day()))

    def _load(self, day: date) -> None:
        self._generation += 1
        self._requested_day = day
        self._set_title(day)
        self._clear_chart()
        self._list.blockSignals(True)
        self._list.clear()
        self._list.blockSignals(False)
        self._list.setEnabled(False)
        self.statusBar().showMessage(f"Calculating {day.isoformat()}…")

        thread = QThread(self)
        worker = DayWorker(self._generation, day)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_loaded)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(lambda: self._threads.remove(thread) if thread in self._threads else None)
        self._threads.append(thread)
        # Keep the worker alive until the thread finishes.
        thread._worker = worker  # type: ignore[attr-defined]
        thread.start()

    def _on_loaded(self, generation: int, events: object, error: object) -> None:
        if generation != self._generation:
            return
        self._list.setEnabled(True)
        if error is not None:
            self._restore_listed_day()
            self.statusBar().showMessage(str(error))
            self._fill_list(self._events)
            return
        self._listed_day = self._requested_day
        self._events = list(events) if isinstance(events, list) else []
        self._fill_list(self._events)
        self.statusBar().showMessage("")

    def _restore_listed_day(self) -> None:
        if self._listed_day is None:
            return
        self._requested_day = self._listed_day
        self._set_title(self._listed_day)
        self._date.blockSignals(True)
        self._date.setDate(_qdate(self._listed_day))
        self._date.blockSignals(False)

    def _fill_list(self, events: list[Event]) -> None:
        self._list.blockSignals(True)
        self._list.clear()
        for event in events:
            item = QListWidgetItem(format_event(event))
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
            self.statusBar().showMessage(str(exc))
            self._chart.set_svg(None)
            return
        self._chart.set_svg(svg)


def _qdate(day: date) -> QDate:
    return QDate(day.year, day.month, day.day)


def run_gui(day: date) -> int:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(day)
    window.show()
    return app.exec()
