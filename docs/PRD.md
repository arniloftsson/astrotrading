# AstroTrading — New York angle aspect list

Status: draft, v1 scope agreed
Date: 2026-12-30

## Purpose

AstroTrading is a command-line program that lists every moment in a New York civil day when the Ascendant or the MC makes an exact major aspect to a planet from the Sun through Pluto.

The Ascendant and the MC each travel the whole zodiac during a day. This first version does not place trades or read prices. It produces the timed list that later trading rules can sit on.

## User and outcome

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

The Ascendant is the eastern horizon on the ecliptic. The MC is the midheaven (`medium_coeli`), the ecliptic point on the local meridian. Intermediate house cusps are not used. These two points do not change between the usual quadrant house systems, so the list does not depend on a house-system choice.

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

On an ordinary day each angle meets each slow planet eight times (two sextiles, two squares, two trines, one conjunction, one opposition). The Moon moves far enough in a day that its count can be seven or nine. The acceptance test is "every exact hit inside the civil day," not a fixed total.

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

There are no flags for city, orb, planet set, or aspect set in v1.

## Runtime

- Python 3.12 or newer. Kerykeion v6 requires it. The project environment is 3.13.
- Dependency: `kerykeion` (v6). Positions come from its default ephemeris backend.
- The program runs offline after install.
- A single day finishes in a few seconds on a normal machine.

Kerykeion is AGPL-3.0. Shipping or offering this program as a service carries that license's obligations. v1 stays a local command-line tool.

## Acceptance

1. `python -m astrotrading` prints only events whose New York civil date is today, in the format above.
2. `python -m astrotrading 2026-12-30` prints that date and ignores the wall clock.
3. Every printed minute contains an aspect exact to within one second, and every such exact hit in the civil day is printed once.
4. A known slow-planet check for one fixture date shows eight Ascendant hits and eight MC hits.
5. A spring-forward date and a fall-back date produce 23 and 25 local hours of coverage. The repeated fall-back hour is disambiguated with offsets.
6. Invalid input exits 2 and writes nothing to stdout.
7. Output uses `Ascendant`, full sign names, and the five aspect names Conjunction, Opposition, Square, Trine, Sextile.

## Out of scope for v1

- Buy and sell rules, market data, or a trading session filter.
- Charts, reports, JSON, or file output.
- Other cities, sidereal zodiacs, topocentric positions, or orbs wider than exact.
- Applying versus separating labels, retrograde markers, and minor aspects.
- A graphical interface.

## Later

Once this list is trustworthy, a following version can attach a market rule to each line. That work starts from this output and does not change the definition of an exact hit.
