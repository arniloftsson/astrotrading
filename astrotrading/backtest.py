import csv
from pathlib import Path

BAR_LABELS = ("-1", "0", "+1", "+2+", "X")
BAR_GROUPS = ("standard", "aggressive")

FIELDNAMES = (
    "datetime",
    "direction",
    "trade_type",
    *(f"standard_{label}" for label in BAR_LABELS),
    *(f"aggressive_{label}" for label in BAR_LABELS),
    "planet",
    "planet_position",
    "aspect",
    "angle",
    "angle_position",
    "chart_5m",
    "chart_1m",
    "notes",
)


def csv_path(mode: str, data_dir: Path) -> Path:
    """Day rows go to day.csv. Week rows go to week.csv."""
    name = "week.csv" if mode == "week" else "day.csv"
    return data_dir / name


def append_row(path: Path, row: dict[str, str]) -> None:
    """Append one backtest row, writing the header when the file is new."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        if new_file:
            writer.writeheader()
        writer.writerow({name: row.get(name, "") for name in FIELDNAMES})
