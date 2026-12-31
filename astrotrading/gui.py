from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QByteArray, QDate, QObject, QRectF, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from astrotrading.backtest import BAR_GROUPS, BAR_LABELS, append_row, csv_path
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
    format_longitude,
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


class DataForm(QWidget):
    """Backtest form filled from the selected aspect line."""

    def __init__(self) -> None:
        super().__init__()
        self._event: Event | None = None
        layout = QVBoxLayout(self)
        self._prompt = QLabel("Select a line to fill the data form.")
        self._prompt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._prompt)

        self._body = QWidget()
        form = QFormLayout(self._body)
        self._datetime = QLabel("")
        self._planet = QLabel("")
        self._planet_position = QLabel("")
        self._aspect = QLabel("")
        self._angle = QLabel("")
        self._angle_position = QLabel("")
        for label in (
            self._datetime,
            self._planet,
            self._planet_position,
            self._aspect,
            self._angle,
            self._angle_position,
        ):
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("Date/time", self._datetime)
        self._direction = _choice(("Buy", "Sell"))
        form.addRow("Buy/sell", self._direction)
        self._trade_type = _choice(("Protrend", "Correction", "Reversal"))
        form.addRow("Type of trade", self._trade_type)
        self._bars: dict[str, dict[str, QCheckBox]] = {}
        for group in BAR_GROUPS:
            box = QGroupBox(group.capitalize())
            row = QHBoxLayout(box)
            self._bars[group] = {}
            for label in BAR_LABELS:
                check = QCheckBox(label)
                self._bars[group][label] = check
                row.addWidget(check)
            row.addStretch()
            form.addRow(box)
        form.addRow("Planet", self._planet)
        form.addRow("Planet position", self._planet_position)
        form.addRow("Aspect", self._aspect)
        form.addRow("Moving point", self._angle)
        form.addRow("Moving point position", self._angle_position)
        self._chart_5m = _choice(("Trend", "Range", "Shifting"))
        form.addRow("5 min chart state", self._chart_5m)
        self._chart_1m = _choice(("Trend", "Range", "Shifting"))
        form.addRow("1 min chart state", self._chart_1m)
        self._notes = QPlainTextEdit()
        self._notes.setPlaceholderText("Notes")
        form.addRow("Notes", self._notes)
        self._save = QPushButton("Save")
        form.addRow(self._save)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._body)
        layout.addWidget(scroll, stretch=1)
        self.clear()

    def clear(self) -> None:
        self._event = None
        self._prompt.show()
        self._body.hide()
        self._reset_inputs()

    def show_event_data(self, event: Event) -> None:
        self._event = event
        local = event.moment.astimezone(NEW_YORK)
        self._datetime.setText(f"{local.date().isoformat()} {format_clock(event.moment)}")
        self._planet.setText(event.planet)
        self._planet_position.setText(format_longitude(event.planet_longitude))
        self._aspect.setText(event.aspect)
        self._angle.setText(event.angle)
        self._angle_position.setText(format_longitude(event.angle_longitude))
        self._reset_inputs()
        self._prompt.hide()
        self._body.show()

    def row(self) -> dict[str, str] | None:
        if self._event is None:
            return None
        direction = self._direction.currentText()
        trade_type = self._trade_type.currentText()
        chart_5m = self._chart_5m.currentText()
        chart_1m = self._chart_1m.currentText()
        if not direction or not trade_type or not chart_5m or not chart_1m:
            return None
        values = {
            "datetime": self._datetime.text(),
            "direction": direction,
            "trade_type": trade_type,
            "planet": self._planet.text(),
            "planet_position": self._planet_position.text(),
            "aspect": self._aspect.text(),
            "angle": self._angle.text(),
            "angle_position": self._angle_position.text(),
            "chart_5m": chart_5m,
            "chart_1m": chart_1m,
            "notes": self._notes.toPlainText(),
        }
        for group in BAR_GROUPS:
            for label in BAR_LABELS:
                values[f"{group}_{label}"] = "1" if self._bars[group][label].isChecked() else "0"
        return values

    def _reset_inputs(self) -> None:
        self._direction.setCurrentIndex(0)
        self._trade_type.setCurrentIndex(0)
        self._chart_5m.setCurrentIndex(0)
        self._chart_1m.setCurrentIndex(0)
        self._notes.clear()
        for group in BAR_GROUPS:
            for check in self._bars[group].values():
                check.setChecked(False)


def _choice(options: tuple[str, ...]) -> QComboBox:
    box = QComboBox()
    box.addItem("")
    box.addItems(options)
    return box


class PeriodPane(QWidget):
    """One Day or Week tab: list, chart, price field, and planet positions."""

    priceEdited = Signal(object)

    def __init__(self, mode: str, day: date, sky: SkyCalculator, data_dir: Path) -> None:
        super().__init__()
        self._mode = mode
        self._sky = sky
        self._data_dir = data_dir
        self._generation = 0
        self._threads: list[QThread] = []
        self._events: list[Event] = []
        self._listed_day: date | None = None
        self._requested_day = day
        self._loaded_week: date | None = None
        self._price_value: float | None = None
        self._planet_degrees: dict[str, float] = {}
        self._selected: Event | None = None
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
        self._form = DataForm()
        self._form._save.clicked.connect(self._save_row)
        self._right_tabs = QTabWidget()
        self._right_tabs.addTab(self._chart, "Chart")
        self._right_tabs.addTab(self._form, "Data")
        self._right_tabs.currentChanged.connect(self._on_right_tab_changed)
        splitter.addWidget(self._right_tabs)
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
        moment = _positions_moment(self._chosen_day())
        try:
            sky = self._sky.at(moment)
        except CalculationError as exc:
            self._positions.setText(str(exc))
            return
        if self._chosen_day() == datetime.now(NEW_YORK).date():
            lines = [f"Now {format_clock(moment)} New York"]
        else:
            lines = [f"{self._chosen_day().isoformat()} {format_clock(moment)} New York"]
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
                self.refresh_positions()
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

    def _chosen_day(self) -> date:
        chosen = self._date.date()
        return date(chosen.year(), chosen.month(), chosen.day())

    def _on_date_changed(self, chosen) -> None:
        self.load(date(chosen.year(), chosen.month(), chosen.day()))
        self.refresh_positions()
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
        self.refresh_positions()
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
        self._selected = None
        self._chart.set_svg(None)
        self._form.clear()

    def _on_row_changed(self, row: int) -> None:
        if row < 0:
            self._clear_chart()
            return
        item = self._list.item(row)
        event = item.data(Qt.ItemDataRole.UserRole)
        self._selected = event
        self._form.show_event_data(event)
        try:
            svg = natal_chart_svg(event.moment)
        except CalculationError as exc:
            self._set_status(str(exc))
            self._chart.set_svg(None)
            return
        self._chart.set_svg(svg)

    def _on_right_tab_changed(self, _index: int) -> None:
        if self._selected is not None and self._form._event is not self._selected:
            self._form.show_event_data(self._selected)

    def _save_row(self) -> None:
        row = self._form.row()
        if self._selected is None or row is None:
            if self._selected is None:
                self._set_status("Select a line before saving.")
            else:
                self._set_status("Choose buy/sell, trade type, and both chart states.")
            return
        path = csv_path(self._mode, self._data_dir)
        try:
            append_row(path, row)
        except OSError as exc:
            self._set_status(str(exc))
            return
        self._set_status(f"Saved {path.as_posix()}")

    def _set_status(self, message: str) -> None:
        window = self.window()
        if isinstance(window, QMainWindow):
            window.statusBar().showMessage(message)


class MainWindow(QMainWindow):
    def __init__(self, day: date, data_dir: Path | None = None) -> None:
        super().__init__()
        self._price_value: float | None = None
        self._sky = SkyCalculator()
        folder = Path("data") if data_dir is None else data_dir
        self._day_pane = PeriodPane("day", day, self._sky, folder)
        self._week_pane = PeriodPane("week", day, self._sky, folder)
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
        self._right_tabs = self._day_pane._right_tabs
        self._form = self._day_pane._form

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


def _positions_moment(day: date) -> datetime:
    """Current New York clock time, moved onto the chosen date."""
    now = datetime.now(NEW_YORK)
    if day == now.date():
        return now
    moment = datetime(day.year, day.month, day.day, now.hour, now.minute, now.second, tzinfo=NEW_YORK)
    if moment.hour != now.hour or moment.minute != now.minute:
        return datetime(day.year, day.month, day.day, 12, 0, tzinfo=NEW_YORK)
    return moment


def _qdate(day: date) -> QDate:
    return QDate(day.year, day.month, day.day)


def run_gui(day: date) -> int:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(day)
    window.show()
    return app.exec()
