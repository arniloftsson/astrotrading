import sys
from datetime import date, datetime

from astrotrading.constants import NEW_YORK
from astrotrading.errors import CalculationError
from astrotrading.format import format_event
from astrotrading.search import events_for_date

USAGE = """\
Usage: python -m astrotrading [YYYY-MM-DD]
       python -m astrotrading --gui [YYYY-MM-DD]

Print every exact major aspect of the New York Ascendant and MC
to the Sun through Pluto for one civil day. With no date, use today
in America/New_York. --gui opens the window instead of printing the list.
"""


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if "-h" in argv or "--help" in argv:
        if argv in (["-h"], ["--help"]):
            print(USAGE, end="")
            return 0
        print(USAGE, end="", file=sys.stderr)
        return 2

    gui = False
    dates: list[str] = []
    for argument in argv:
        if argument == "--gui":
            if gui:
                print(USAGE, end="", file=sys.stderr)
                return 2
            gui = True
        elif argument.startswith("-"):
            print(USAGE, end="", file=sys.stderr)
            return 2
        else:
            dates.append(argument)
    if len(dates) > 1:
        print(USAGE, end="", file=sys.stderr)
        return 2

    try:
        day = new_york_today() if not dates else _parse_date(dates[0])
    except ValueError:
        print("Expected a date as YYYY-MM-DD.", file=sys.stderr)
        return 2

    if gui:
        from astrotrading.gui import run_gui

        return run_gui(day)

    try:
        events = events_for_date(day)
    except CalculationError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    for event in events:
        print(format_event(event))
    return 0


def new_york_today() -> date:
    return datetime.now(NEW_YORK).date()


def _parse_date(value: str) -> date:
    parsed = datetime.strptime(value, "%Y-%m-%d")
    # strptime accepts some unpadded numbers. The command takes only ISO dates.
    if parsed.strftime("%Y-%m-%d") != value:
        raise ValueError(value)
    return parsed.date()
