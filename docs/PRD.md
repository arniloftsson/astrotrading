# AstroTrading — New York angle and Moon aspect lists

Status: day and week windows done; backtest data form done
Date: 2026-12-31

## Purpose

AstroTrading lists exact major aspects for New York on two timeframes.

The day list covers one New York civil day. It records every moment when the Ascendant or the MC makes an exact major aspect to a planet from the Sun through Pluto. The Ascendant and the MC each travel the whole zodiac during a day.

The week list covers one New York week. It records every moment when the Moon makes an exact major aspect to another planet, from the Sun and from Mercury through Pluto, as the Moon moves.

The program does not place trades or read market prices. It produces the timed lists, a window for reading each list together with the chart of a chosen moment, and a form for recording a backtest row for that moment.

## Surfaces

The command line and the day tab use the same day calculation and the same day line text.

- The command line prints the day list for one day.
- The window has two tabs, Day and Week. Each tab shows its list in a left pane. The right pane has two tabs, Chart and Data. Clicking a line draws the horoscope for that moment on the Chart tab. The Data tab shows a form for that line and saves the filled row to a CSV file.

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

Retrograde motion does not add or remove a line and is not printed. Aspects of the Ascendant to the MC, planet-to-planet aspects, nodes, Chiron, Lilith, and minor aspects are out of the day list. Moon aspects to the other planets belong to the week list.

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

The window is one desktop window titled `AstroTrading` and the displayed date. It has two tabs, Day and Week. Day is the tab that opens first. Each tab has the same pane layout.

- The left pane is one third of the width. It holds the date control, the list, the Price field, and the current absolute planet positions.
- The right pane is two thirds of the width. It has two tabs, Chart and Data. Chart holds the wheel. Data holds the backtest form. Chart is the tab that opens first.
- A date control shows the chosen day. The user can choose another calendar day. An impossible date cannot be chosen. On the Day tab that day is the day listed. On the Week tab the list is the week that contains that day.

The Price field is shared. Changing the price on one tab changes it on the other tab, and both tabs recompute their price levels from the new price.

On the Day tab, the left pane is a scrolling list, one event per row. The text of each row is exactly the command-line line for that event, including the final period, the sort order, and the fall-back offsets. The rows are the same lines the command line would print for that day, in the same order.

A Copy data button on the Day tab copies the aspects of the listed day. Each line is the UTC minute containing that aspect, then the planet, its sign and degree, the aspect, and the angle, in the form `2026-12-30 14:35, Uranus 3´05 Gemini Square Ascendant`. The lines follow the list order. An evening New York time can fall on the next UTC date. When a price is set, the copied text then adds the planet price points and aspects within 180 of that price.

Below the list, the left pane shows the absolute longitude of the Sun through Pluto for the chosen date. The position is the same degree and minute used elsewhere, converted to a decimal. Uranus at 2° Gemini is `62.00`. Uranus at 2°30' Gemini is `62.50`. When the chosen date is today in New York, the positions follow the current New York time and the panel refreshes while the window is open. When another date is chosen, the positions use that date at the current New York clock time. They do not follow the selected line. Changing the date updates the absolute degrees and the price levels.

A Price field under the list sets a market price. A price over 10000 is divided by 10 until it is not over 10000, so 36000 becomes 3600. Each planet's absolute degree is a price offset inside every circle of 360. Uranus at 62° meets the prices 3662, 4022, 4382, and so on. When the price is set, the pane adds the nearest of those levels for each planet. The nearest level uses the same decimal absolute degree shown beside it. If the entered price is over 10000, each price point is multiplied by 10 before it is shown or copied, once for each division used to reduce the price. Uranus at 3662 is shown as 36620 when the entered price is 36000.

Each planet price point is a conjunction, and the same circle carries that planet's other major aspects. Uranus at 3662 has a sextile at 3722 and a square at 3752. The calculation covers the Sun through Pluto, and only levels within 180 of the working price. Copy data writes those levels after the UTC times, one line each, in the form `3482,  Uranus 2´30 Gemini Trine`. When the entered price is over 10000, the copied level is multiplied by 10 in the same way. The position is the planet's sign and degree. The lines are ordered by level.

### Week tab

The Week tab duplicates the Day tab. The date control, list, chart, Copy data button, planet positions, and Price field work the same way, with the differences below.

The week is the New York civil week that contains the chosen day. It starts on Monday at local midnight and ends at the next Monday at local midnight. Choosing any day in that week shows the same week. A week that contains a daylight-saving change uses the actual local hours of those days.

The list is every exact major aspect the Moon makes to another planet during that week. The other planets are the Sun, Mercury, Venus, Mars, Jupiter, Saturn, Uranus, Neptune, and Pluto. The Moon is not listed against itself. The aspects and both directions are the same as the day list. An event exists when the absolute difference between the Moon and the other planet is exactly one of those separations. The solver places each instant within one second of exactness.

A week line uses the day line format, with the date in front because the list covers several days, and with the Moon in the place of the Ascendant or the MC:

```
2026-12-30 9:45 Uranus, 3´05 Virgo, Square, Moon 3´05 Gemini.
```

The first placement is the other planet. The last placement is the Moon. Lines are sorted by time. When two events fall in the same minute, the other planets follow the order Sun, Mercury, Venus, Mars, Jupiter, Saturn, Uranus, Neptune, Pluto, then aspects in the order Conjunction, Sextile, Square, Trine, Opposition. A fall-back hour keeps the same offset form as the day list.

Copy data on the Week tab uses the day copy form, with the Moon as the moving point:

```
2026-12-30 14:35, Uranus 3´05 Virgo Square Moon
```

The time is the UTC minute containing the aspect. When a price is set, the copied text then adds the week price levels.

Week price levels use the same planet degrees, the same 360 circle, and the same copied level form as the day tab. The reduction is different. If the entered price is above 10000, divide it by 100. Otherwise, if the entered price is above 1000, divide it by 10. A price of 10000 or less is not divided by 100, and a price of 1000 or less is not divided by 10. So 36000 becomes 360, and 3600 becomes 360. After the levels are calculated, multiply them by the same factor: by 100 if the price was divided by 100, and by 10 if the price was divided by 10. Only levels within 30 of the working price are kept. The nearest level shown beside each planet uses that same reduction and the same multiply.

Clicking a week line draws the same New York natal wheel as the Day tab, for that event's exact instant.

### Opening and changing the day

When the window opens, the left pane fills with the list for the starting day. The right pane shows `Select a line to show the chart.` until a row is clicked.

Changing the date replaces the list with that day's events. The previous selection is cleared, and the right pane returns to `Select a line to show the chart.` A day with no hits shows an empty left pane. On the Week tab, changing the date loads the week that contains the new day. Each tab keeps its own list, selection, and chart.

Calculating a day or a week takes a few seconds. While it runs, the window stays usable and shows that the period is being calculated. A second date choice replaces the calculation in progress. Only the latest chosen period is shown. A calculation failure shows a short message in the window and leaves the previous list in place, or an empty list if none had loaded.

### Clicking a line

Clicking a row selects it and draws the horoscope for that event in the right pane. The selected row stays highlighted. Clicking another row replaces the chart.

The chart is the New York natal chart for the exact instant of that event, the same instant whose minute is printed on the line. It is not the chart for the start of that minute. On a fall-back night, the chart uses the instant of the occurrence that was clicked, including its UTC offset.

The drawing is Kerykeion's natal chart:

- Same place, time zone, tropical zodiac, and apparent geocentric positions as the list.
- Placidus houses, so the drawn Ascendant and MC are the points the list uses.
- Bodies shown: Sun through Pluto. Nodes, Chiron, Lilith, and other extra points are omitted.
- English labels.
- The wheel fills the height of the right pane and scales with that pane when the window is resized.

The chart is the sky at that moment. Planet-to-planet aspect lines on the wheel may appear as part of Kerykeion's natal drawing. The aspect named on the selected line is identified by the highlighted row.

### Data tab

The right pane has a Chart tab and a Data tab. Clicking a line on the left still selects that event. If Chart is showing, the wheel is drawn as above. If Data is showing, the form is filled from that line. Switching to Data with a line already selected fills the form from that line. With no line selected, the Data tab asks for a line to be selected.

The form collects one backtest row:

- Date and time of the event, filled from the line. The time is the New York time printed on the line, including a fall-back offset when the line has one.
- Direction: Buy or Sell.
- Type of trade: Protrend, Correction, or Reversal.
- Tradable bars, as checkboxes in two groups, Standard and Aggressive. Each group has `-1`, `0`, `+1`, `+2+`, and `X`. Any number of boxes in a group may be checked. The CSV writes `1` for a checked box and `0` for an unchecked box.
- The astrological data from the line, filled in and not edited: planet, planet sign and degree, aspect, and the moving point with its sign and degree. On the Day tab the moving point is the Ascendant or the MC. On the Week tab the moving point is the Moon.
- 5 minute chart state: Trend, Range, or Shifting.
- 1 minute chart state: Trend, Range, or Shifting.
- Notes, as free text.

A Save button adds the row to a CSV file. The Day tab writes `./data/day.csv`. The Week tab writes `./data/week.csv`. The `data` folder is created if it is missing. A new file starts with a header row. Each save appends one row and does not rewrite earlier rows. The header names the fields above, with one column for each tradable-bar checkbox.

Saving does not change the selected line or the chart. A save with no selected line is refused.

## Runtime

- Python 3.12 or newer. Kerykeion v6 requires it. The project environment is 3.13.
- Dependency: `kerykeion` (v6). Positions and the natal drawing come from its default ephemeris backend.
- The program runs offline after install.
- A single day finishes in a few seconds on a normal machine. A week list is the same kind of search over seven New York civil days.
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
15. The window opens on the Day tab. The Week tab lists every exact Moon aspect to the Sun and to Mercury through Pluto for the Monday–Sunday New York week that contains the chosen day.
16. A week line names the date, the other planet, the aspect, and the Moon, and clicking it draws the natal wheel for that instant.
17. Changing the price on either tab changes the price on the other tab.
18. On the Week tab, 36000 is reduced by dividing by 100, 3600 is reduced by dividing by 10, copied and shown levels are multiplied back by the same factor, and only levels within 30 of the working price are kept.
19. The right pane has Chart and Data tabs. Clicking a line draws the chart on Chart, and fills the Data form from that line when Data is showing.
20. Save appends one row to `./data/day.csv` from the Day tab and to `./data/week.csv` from the Week tab. Checked tradable-bar boxes are written as `1` and unchecked boxes as `0`.

## Out of scope

- Automatic buy and sell rules, market-data downloads, or a trading session filter. The 5 minute and 1 minute chart states are entered on the form.
- A command-line week list. The week list is shown on the Week tab.
- Saving charts, JSON, or reports. The backtest rows are saved as CSV in `./data`.
- Other cities, sidereal zodiacs, topocentric positions, or orbs wider than exact.
- Applying versus separating labels, retrograde markers, and minor aspects.
- Editing the chart, changing the house system, or choosing which bodies the wheel shows.
- A web interface.

## Later

The saved CSV rows are the backtest record for each clicked line. A later version can read those rows and test a market rule. That work starts from this output and does not change the definition of an exact hit.
