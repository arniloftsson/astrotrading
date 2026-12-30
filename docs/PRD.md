# AstroTrading — New York angle aspect list

Status: v1 command line done; v2 graphical window drafted
Date: 2026-12-30

## Purpose

AstroTrading lists every moment in a New York civil day when the Ascendant or the MC makes an exact major aspect to a planet from the Sun through Pluto.

The Ascendant and the MC each travel the whole zodiac during a day. The program does not place trades or read prices. It produces the timed list that later trading rules can sit on, and a window for reading that list together with the chart of a chosen moment.

## Surfaces

The command line and the window use the same calculation and the same line text.

- The command line prints the list for one day.
- The window shows that list in a left pane. Clicking a line draws the horoscope for that moment in the right pane.

## Command-line outcome

The user runs one command and reads a chronological list for a single New York day. With no arguments the day is today in `America/New_York`. With one date argument the day is that civil date.

A line is useful when a person can see, at a glance, the clock time, which planet, where that planet sits, which aspect, and whether the moving point is the Ascendant or the MC, with both placements written to the arcminute.

## Example

```
9:45 Uranus, 3´05 Gemini, Square, Ascendant 3´05 Virgo.
```

Field order, fixed:

1. Local time, 24-hour, `H:MM` or `HH:MM` only as needed so the hour has no leading zero (`9:45`, `0:05`, `15:02`).
2. Planet name.
3. Planet placement: degrees, the character `´`, zero-padded arcminutes, full sign name.
4. Aspect name.
5. `Ascendant` or `MC`, then that point's placement in the same degree format.
6. A final period.

One event per line. No header, no blank lines, no colors. Lines are sorted by time. When two events fall in the same minute, Ascendant comes before MC, then planets in the order Sun, Moon, Mercury, Venus, Mars, Jupiter, Saturn, Uranus, Neptune, Pluto, then aspects in the order Conjunction, Sextile, Square, Trine, Opposition.

## Calculation

Location is fixed:

| Item | Value |
| --- | --- |
| Place | New York City |
| Latitude | 40.7128° N |
| Longitude | 74.0060° W |
| Time zone | `America/New_York` |
| Zodiac | Tropical |
| Coordinates | Apparent geocentric ecliptic longitude |
| Lookup | Offline. No GeoNames account and no network call |

The Ascendant is the eastern horizon on the ecliptic. The MC is the midheaven (`medium_coeli`), the ecliptic point on the local meridian. These two points do not change between the usual quadrant house systems.

Planets, in output order: Sun, Moon, Mercury, Venus, Mars, Jupiter, Saturn, Uranus, Neptune, Pluto.

Aspects, measured on ecliptic longitude, both directions:

| Name | Angular separation |
| --- | --- |
| Conjunction | 0° |
| Sextile | 60° |
| Square | 90° |
| Trine | 120° |
| Opposition | 180° |

An event exists when the absolute difference between the angle and the planet is exactly one of those separations. Sextile, square, and trine each occur twice per full turn of the angle (for example 90° and 270° are both squares). Each of those hits is its own line.

The printed minute is the New York clock minute that contains the instant of exactness. Positions on that line are the longitudes at that instant, each rounded to the nearest arcminute. Degree numbers are not zero-padded (`3´05`, not `03´05`). Sign names are the full English names: Aries, Taurus, Gemini, Cancer, Leo, Virgo, Libra, Scorpio, Sagittarius, Capricorn, Aquarius, Pisces.

The solver must place each instant within one second of exactness, so the reported minute is stable. An instant that falls exactly on a minute boundary belongs to the minute that is starting (`9:46:00` prints as `9:46`).

The day is the New York civil date from local midnight inclusive to the next local midnight exclusive. `America/New_York` daylight-saving transitions are part of that day: a spring-forward date has 23 hours, a fall-back date has 25. On the fall-back night the repeated hour is printed in order, first occurrence then second. Those repeated times get an explicit offset so the two hours cannot be confused (`1:30-04:00` and `1:30-05:00`). Every other line stays in the plain `H:MM` form.

Retrograde motion does not add or remove a line and is not printed. Aspects of the Ascendant to the MC, planet-to-planet aspects, nodes, Chiron, Lilith, and minor aspects are out of this list.

Kerykeion's chart aspect search uses orbs of several degrees. Those orbs describe a window, not the minute of exactness, and its mundane aspectarian covers bodies from the Moon through Pluto, not the Ascendant or the MC. This program uses Kerykeion for positions and finds the exact angle-to-planet instants itself.

On an ordinary day each angle meets each slow planet eight times (two sextiles, two squares, two trines, one conjunction, one opposition). The Moon and Mercury move far enough in a day that their count can be seven, eight, or nine. The acceptance test is "every exact hit inside the civil day," not a fixed total.

## Command line

```
python -m astrotrading
python -m astrotrading 2026-12-30
python -m astrotrading --help
```

- No arguments: today in `America/New_York`.
- One argument: a civil date `YYYY-MM-DD`.
- `--help` or `-h`: usage text, then exit 0.
- Anything else, including a second argument or a date that is not a real calendar day: a short message on stderr and exit code 2.
- A calculation failure: a short message on stderr and exit code 1.
- Success: the list on stdout and exit code 0. If a day somehow has no hits, stdout is empty and the exit code is still 0.

There are no flags for city, orb, planet set, or aspect set.

## Window

```
python -m astrotrading --gui
python -m astrotrading --gui 2026-12-30
```

`--gui` opens the window and does not print the list. With no date, the window opens on today in `America/New_York`, even when the computer's own time zone is not New York. With a date, the window opens on that civil date. An invalid date is refused the same way as the command line: a short message and exit code 2, and no window.

### Layout

The window is one desktop window titled `AstroTrading` and the displayed date.

- The left pane is one third of the width. It holds the date control, the list, the Price field, and the current absolute planet positions.
- The right pane is two thirds of the width. It holds the wheel.
- A date control shows the day currently listed. The user can choose another calendar day. An impossible date cannot be chosen.

The left pane is a scrolling list, one event per row. The text of each row is exactly the command-line line for that event, including the final period, the sort order, and the fall-back offsets. The rows are the same lines the command line would print for that day, in the same order.

A Copy data button copies the aspects of the listed day. Each line is the UTC minute containing that aspect, then the planet, its sign and degree, the aspect, and the angle, in the form `2026-12-30 14:35, Uranus 3´05 Gemini Square Ascendant`. The lines follow the list order. An evening New York time can fall on the next UTC date. When a price is set, the copied text then adds the planet price points and aspects within 180 of that price.

Below the list, the left pane shows the absolute longitude of the Sun through Pluto for the current time in New York. The position is the same degree and minute used elsewhere, converted to a decimal. Uranus at 2° Gemini is `62.00`. Uranus at 2°30' Gemini is `62.50`. These positions follow the current New York time. They do not follow the day chosen in the date control, and they do not follow the selected line. The panel refreshes while the window is open.

A Price field under the list sets a market price. A price over 10000 is divided by 10 until it is not over 10000, so 36000 becomes 3600. Each planet's absolute degree is a price offset inside every circle of 360. Uranus at 62° meets the prices 3662, 4022, 4382, and so on. When the price is set, the pane adds the nearest of those levels for each planet. The nearest level uses the same decimal absolute degree shown beside it. If the entered price is over 10000, each price point is multiplied by 10 before it is shown or copied, once for each division used to reduce the price. Uranus at 3662 is shown as 36620 when the entered price is 36000.

Each planet price point is a conjunction, and the same circle carries that planet's other major aspects. Uranus at 3662 has a sextile at 3722 and a square at 3752. The calculation covers the Sun through Pluto, and only levels within 180 of the working price. Copy data writes those levels after the UTC times, one line each, in the form `3482,  Uranus 2´30 Gemini Trine`. When the entered price is over 10000, the copied level is multiplied by 10 in the same way. The position is the planet's sign and degree. The lines are ordered by level.

### Opening and changing the day

When the window opens, the left pane fills with the list for the starting day. The right pane shows `Select a line to show the chart.` until a row is clicked.

Changing the date replaces the list with that day's events. The previous selection is cleared, and the right pane returns to `Select a line to show the chart.` A day with no hits shows an empty left pane.

Calculating a day takes a few seconds. While it runs, the window stays usable and shows that the day is being calculated. A second date choice replaces the calculation in progress. Only the latest chosen day is shown. A calculation failure shows a short message in the window and leaves the previous list in place, or an empty list if none had loaded.

### Clicking a line

Clicking a row selects it and draws the horoscope for that event in the right pane. The selected row stays highlighted. Clicking another row replaces the chart.

The chart is the New York natal chart for the exact instant of that event, the same instant whose minute is printed on the line. It is not the chart for the start of that minute. On a fall-back night, the chart uses the instant of the occurrence that was clicked, including its UTC offset.

The drawing is Kerykeion's natal chart:

- Same place, time zone, tropical zodiac, and apparent geocentric positions as the list.
- Placidus houses, so the drawn Ascendant and MC are the points the list uses.
- Bodies shown: Sun through Pluto. Nodes, Chiron, Lilith, and other extra points are omitted.
- English labels.
- The wheel fills the height of the right pane and scales with that pane when the window is resized.

The chart is the sky at that moment. Planet-to-planet aspect lines on the wheel may appear as part of Kerykeion's natal drawing. The angle aspect named on the selected line is identified by the highlighted row.

## Runtime

- Python 3.12 or newer. Kerykeion v6 requires it. The project environment is 3.13.
- Dependency: `kerykeion` (v6). Positions and the natal drawing come from its default ephemeris backend.
- The program runs offline after install.
- A single day finishes in a few seconds on a normal machine.
- The window is a local desktop application. It does not start a web server.

Kerykeion is AGPL-3.0. Shipping or offering this program as a service carries that license's obligations. This version stays a local tool.

## Acceptance

Command line:

1. `python -m astrotrading` prints only events whose New York civil date is today, in the format above.
2. `python -m astrotrading 2026-12-30` prints that date and ignores the wall clock.
3. Every printed minute contains an aspect exact to within one second, and every such exact hit in the civil day is printed once.
4. A known slow-planet check for one fixture date shows eight Ascendant hits and eight MC hits.
5. A spring-forward date and a fall-back date produce 23 and 25 local hours of coverage. The repeated fall-back hour is disambiguated with offsets.
6. Invalid input exits 2 and writes nothing to stdout.
7. Output uses `Ascendant`, full sign names, and the five aspect names Conjunction, Opposition, Square, Trine, Sextile.

Window:

8. `python -m astrotrading --gui` opens on today's New York date. The left pane matches the command-line list for that day, line for line.
9. `python -m astrotrading --gui 2026-12-30` opens on that date, and the left pane matches `python -m astrotrading 2026-12-30`.
10. Before any click, the right pane shows `Select a line to show the chart.`
11. Clicking a row draws the New York natal wheel for that event's exact instant. The right pane is two thirds of the width, and the wheel uses the full height of that pane.
12. Choosing another date reloads the left pane to that day's command-line list, clears the selection, and returns the right pane to the prompt.
13. A spring-forward day and a fall-back day list the same lines as the command line. A fall-back row with an offset draws the chart for that occurrence.
14. `--gui` with an invalid date exits 2 and opens no window.

## Out of scope

- Buy and sell rules, market data, or a trading session filter.
- Saving charts, reports, JSON, or file output.
- Other cities, sidereal zodiacs, topocentric positions, or orbs wider than exact.
- Applying versus separating labels, retrograde markers, and minor aspects.
- Editing the chart, changing the house system, or choosing which bodies the wheel shows.
- A web interface.

## Later

Once this list is trustworthy, a following version can attach a market rule to each line. That work starts from this output and does not change the definition of an exact hit.
