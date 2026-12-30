def wrap_degrees(longitude: float) -> float:
    """Return longitude in the half-open range [0, 360)."""
    return longitude % 360.0


def signed_delta(angle: float, planet: float, target: float) -> float:
    """Signed degrees from an exact aspect, in the range (-180, 180].

    Negative while the angle is still short of the target separation,
    positive after the angle has moved past it.
    """
    difference = (angle - planet - target) % 360.0
    if difference > 180.0:
        difference -= 360.0
    return difference


def interpolate_longitude(start: float, end: float, fraction: float) -> float:
    """Interpolate along the short arc from start to end."""
    delta = (end - start) % 360.0
    if delta > 180.0:
        delta -= 360.0
    return wrap_degrees(start + delta * fraction)
