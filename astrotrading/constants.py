from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
LATITUDE = 40.7128
LONGITUDE = -74.0060

PLANETS = (
    "Sun",
    "Moon",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
    "Pluto",
)

ANGLES = ("Ascendant", "MC")

# Week list: the Moon against every other planet.
MOON_PARTNERS = tuple(planet for planet in PLANETS if planet != "Moon")

# Both directions around the zodiac. Sextile, square, and trine each hit twice.
ASPECT_TARGETS = (
    (0.0, "Conjunction"),
    (60.0, "Sextile"),
    (90.0, "Square"),
    (120.0, "Trine"),
    (180.0, "Opposition"),
    (240.0, "Trine"),
    (270.0, "Square"),
    (300.0, "Sextile"),
)

ASPECT_ORDER = {
    "Conjunction": 0,
    "Sextile": 1,
    "Square": 2,
    "Trine": 3,
    "Opposition": 4,
}

ANGLE_ORDER = {"Ascendant": 0, "MC": 1}
PLANET_INDEX = {name: index for index, name in enumerate(PLANETS)}

SIGN_NAMES = (
    "Aries",
    "Taurus",
    "Gemini",
    "Cancer",
    "Leo",
    "Virgo",
    "Libra",
    "Scorpio",
    "Sagittarius",
    "Capricorn",
    "Aquarius",
    "Pisces",
)

# Kerykeion point names passed to AstrologicalSubjectFactory.
ACTIVE_POINTS = (
    *PLANETS,
    "Ascendant",
    "Medium_Coeli",
)

POINT_ATTRIBUTES = {
    "Sun": "sun",
    "Moon": "moon",
    "Mercury": "mercury",
    "Venus": "venus",
    "Mars": "mars",
    "Jupiter": "jupiter",
    "Saturn": "saturn",
    "Uranus": "uranus",
    "Neptune": "neptune",
    "Pluto": "pluto",
    "Ascendant": "ascendant",
    "MC": "medium_coeli",
}

# Coarse step. The Ascendant at this latitude moves under 5° in 10 minutes,
# far less than a half-turn, so a monotonic crossing cannot hide inside a step.
SAMPLE_MINUTES = 10
