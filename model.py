"""Angles are clockwise from noon. All input instants must be aware."""

from datetime import datetime, timezone, timedelta, date
from math import acos, atan, pi, degrees, radians, atan2, cos, sin, tan, sqrt
from functools import lru_cache
from zoneinfo import ZoneInfo
from dataclasses import dataclass
import ephem
from places import HOME

PRAGUE = ZoneInfo("Europe/Prague")
CET = timezone(timedelta(hours=1))
LAT = radians(50.087)
TILT = radians(23.44)
EQ = 227.0
OFFSET = EQ * tan(TILT)
RADIUS = EQ / cos(TILT)
OUTER = RADIUS + OFFSET
INNER = RADIUS - OFFSET


# PyEphem parses pre-reform tuples as Julian. Use its continuous day count
# in both directions so our Gregorian storage never passes through that switch.
EPHEM_ZERO = datetime(1899, 12, 31, 12)


def ephem_day(utc):
    return (utc - EPHEM_ZERO).total_seconds() / 86400


@lru_cache(maxsize=1601)
def seasons(year):
    """Four astronomical instants in UTC, independent of observer and gears.

    Even at the limits of the dial, the Julian year boundary is in January,
    well away from any of these events.
    """
    start = ephem_day(datetime(year, 1, 1))
    return tuple(
        EPHEM_ZERO.replace(tzinfo=timezone.utc) + timedelta(days=float(event(start)))
        for event in (
            ephem.next_vernal_equinox,
            ephem.next_summer_solstice,
            ephem.next_autumnal_equinox,
            ephem.next_winter_solstice,
        )
    )


def observer(place=HOME):
    o = ephem.Observer()
    o.lat, o.lon, o.elevation = radians(place.lat), radians(place.lon), place.elevation
    o.pressure = 0
    o.horizon = "-0:34"
    return o


def hour(t):
    return t.hour + t.minute / 60 + (t.second + t.microsecond / 1e6) / 3600


def horizon_crossings(o, start, end, body):
    """Bracket upper-limb crossings, including a single event at the pole."""

    def height(seconds):
        o.date = ephem_day(start) + seconds / 86400
        body.compute(o)
        return body.alt + body.radius - o.horizon

    duration = (end - start).total_seconds()
    # Include adjacent hours so an extremum close to midnight isn't missed.
    grid = list(range(-3600, int(duration) + 7200, 3600))
    values = [height(x) for x in grid]
    samples = [0, duration]
    for i in range(1, len(grid) - 1):
        a, b, c = values[i - 1 : i + 2]
        if (b - a) * (b - c) <= 0:
            continue
        lo, hi = grid[i - 1], grid[i + 1]
        for _ in range(23):
            l = (2 * lo + hi) / 3
            r = (lo + 2 * hi) / 3
            if (height(l) < height(r)) == (b > a):
                lo = l
            else:
                hi = r
        t = (lo + hi) / 2
        if 0 < t < duration:
            samples.append(t)
    samples.sort()
    for lo, hi in zip(samples, samples[1:]):
        up = height(lo) >= 0
        if up == (height(hi) >= 0):
            continue
        while hi - lo > 0.1:
            mid = (lo + hi) / 2
            if (height(mid) >= 0) == up:
                lo = mid
            else:
                hi = mid
        instant = start + timedelta(seconds=(lo + hi) / 2)
        yield instant.replace(tzinfo=timezone.utc), not up


def high_latitude_events(o, start, end, place):
    rise = setting = None
    for instant, rising in horizon_crossings(o, start, end, ephem.Sun()):
        if rising:
            rise = place.wall(instant)
        else:
            setting = place.wall(instant)
    return rise, setting


@lru_cache(512)
def moon_crossings(day, place):
    # UTC day boundaries keep the search continuous across local clock changes.
    start = datetime.combine(day, datetime.min.time())
    return tuple(
        horizon_crossings(
            observer(place), start, start + timedelta(days=1), ephem.Moon()
        )
    )


def surrounding_crossings(utc, place):
    previous = following = None
    for i in range(33):
        if previous is None:
            events = moon_crossings(utc.date() - timedelta(days=i), place)
            previous = next((e for e in reversed(events) if e[0] <= utc), None)
        if following is None:
            events = moon_crossings(utc.date() + timedelta(days=i), place)
            following = next((e for e in events if e[0] > utc), None)
        if previous and following:
            break
    return previous, following


@lru_cache(128)
def new_moons(day):
    midnight = ephem_day(datetime.combine(day, datetime.min.time()))
    return float(ephem.previous_new_moon(midnight)), float(
        ephem.next_new_moon(midnight)
    )


MOON_PHASES = (
    "New moon",
    "Waxing crescent",
    "First quarter",
    "Waxing gibbous",
    "Full moon",
    "Waning gibbous",
    "Last quarter",
    "Waning crescent",
)


@dataclass(frozen=True)
class MoonInfo:
    phase: str
    percent: float
    waxing: bool
    age: float
    rise: datetime | None
    setting: datetime | None


def moon_info(instant, place=HOME):
    utc = instant.astimezone(timezone.utc)
    day = ephem_day(utc.replace(tzinfo=None))
    moon, sun = ephem.Moon(day), ephem.Sun(day)
    angle = (
        degrees(
            ephem.Ecliptic(moon, epoch=day).lon - ephem.Ecliptic(sun, epoch=day).lon
        )
        % 360
    )
    previous, following = new_moons(utc.date())
    age = day - (following if day >= following else previous)
    events = {e[1]: e[0] for e in surrounding_crossings(utc, place) if e}
    return MoonInfo(
        MOON_PHASES[int((angle + 22.5) // 45) % 8],
        moon.phase,
        angle < 180,
        age,
        events.get(True),
        events.get(False),
    )


@lru_cache(512)
def daylight(day, place=HOME):
    o = observer(place)
    midnight = datetime.combine(day, datetime.min.time(), tzinfo=place.clock)
    start = midnight.astimezone(timezone.utc).replace(tzinfo=None)

    if abs(place.lat) >= 65:
        end = (
            (midnight + timedelta(days=1)).astimezone(timezone.utc).replace(tzinfo=None)
        )
        return high_latitude_events(o, start, end, place)

    def event(method):
        o.date = ephem_day(start)
        try:
            t = (EPHEM_ZERO + timedelta(days=float(method(ephem.Sun())))).replace(
                tzinfo=timezone.utc
            )
        except (ephem.AlwaysUpError, ephem.NeverUpError):
            return None
        local = place.wall(t)
        return local if local.date() == day else None

    return event(o.next_rising), event(o.next_setting)


@lru_cache(128)
def polar_status(day, place):
    o = observer(place)
    o.date = ephem_day(
        datetime.combine(day, datetime.min.time(), tzinfo=place.clock)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )
    sun = ephem.Sun(o)
    return "Polar day" if sun.alt + sun.radius > o.horizon else "Polar night"


@dataclass(frozen=True)
class Twilight:
    start: datetime
    end: datetime
    minutes: tuple[int, int, int]  # civil, nautical, astronomical


@dataclass(frozen=True)
class Night:
    start: datetime
    end: datetime
    minutes: int


def part_of_day(t, place=HOME):
    """Classify an instant without assuming a sunrise or sunset on its dial date."""
    o = observer(place)
    instant = ephem_day(t.astimezone(timezone.utc).replace(tzinfo=None))
    o.date = instant
    sun = ephem.Sun(o)
    if sun.alt + sun.radius >= o.horizon:
        return "Daylight"
    if sun.alt < radians(-18):
        return "Astronomical night"
    if sun.alt >= radians(-6):
        stage = "Civil"
    elif sun.alt >= radians(-12):
        stage = "Nautical"
    else:
        stage = "Astronomical"

    # Use the Sun's direction even across midnight or during polar twilight.
    o.date = instant - ephem.minute
    before = ephem.Sun(o).alt
    o.date = instant + ephem.minute
    return stage + (" dawn" if ephem.Sun(o).alt > before else " dusk")


def twilight(day, place=HOME):
    return light_intervals(day, place)[:2]


@lru_cache(512)
def light_intervals(day, place=HOME):
    """Trace each half of twilight from its bright end towards solar midnight."""
    rise, setting = daylight(day, place)
    if abs(place.lat) == 90 or (
        not rise and not setting and polar_status(day, place) == "Polar day"
    ):
        return None, None, None
    o = observer(place)
    sun = ephem.Sun()

    def height(x):
        o.date = x
        sun.compute(o)
        return sun.alt

    def extremum(estimate, sign):
        # The lowest/highest altitude need not coincide exactly with transit.
        a, b = estimate - 0.125, estimate + 0.125
        for _ in range(28):
            x, y = (2 * a + b) / 3, (a + 2 * b) / 3
            if sign * height(x) < sign * height(y):
                a = x
            else:
                b = y
        mid = (a + b) / 2
        if abs(mid - estimate) < 0.12499:
            return mid

    def utc_day(t):
        return ephem_day(t.astimezone(timezone.utc).replace(tzinfo=None))

    def local(x):
        return place.wall((EPHEM_ZERO + timedelta(days=x)).replace(tzinfo=timezone.utc))

    noon = None
    if not rise and not setting:
        # Polar night can still have a morning and evening twilight.
        o.date = utc_day(datetime.combine(day, datetime.min.time(), tzinfo=place.clock))
        noon = extremum(float(o.next_transit(sun)), 1)
        if noon is None or local(noon).date() != day or height(noon) <= radians(-18):
            return None, None, None

    def crossing(bright, dark, target):
        for _ in range(24):
            mid = (bright + dark) / 2
            if height(mid) > target:
                bright = mid
            else:
                dark = mid
        return (bright + dark) / 2

    def minute(t):
        return t.replace(second=0, microsecond=0).astimezone(timezone.utc)

    night = None

    def half(event, morning):
        nonlocal night
        bright = utc_day(event) if event else noon
        if bright is None:
            return None
        o.date = bright
        transit = o.previous_antitransit if morning else o.next_antitransit
        dark = extremum(float(transit(sun)), -1)
        if dark is None or (dark < bright) != morning or abs(dark - bright) > 0.75:
            return None
        top, bottom = height(bright), height(dark)

        def boundary(depression):
            target = radians(-depression)
            if target >= top:
                return bright
            if target <= bottom:
                return dark
            return crossing(bright, dark, target)

        points = [event or local(bright)] + [local(boundary(d)) for d in (6, 12, 18)]
        # Match the minute labels used for sunrise/set, counting elapsed time
        # in UTC even if the clocks change during twilight.
        times = [minute(t) for t in points]
        minutes = tuple(
            round(abs((b - a).total_seconds()) / 60) for a, b in zip(times, times[1:])
        )
        if not sum(minutes):
            return None
        start, end = (points[-1], points[0]) if morning else (points[0], points[-1])
        # Follow this dusk through solar midnight, even when both crossings
        # fall on the same dial date or the clocks change overnight.
        threshold = radians(-18)
        if not morning and bottom < threshold < top:
            o.date = dark
            peak = extremum(float(o.next_transit(sun)), 1)
            if peak is not None and height(peak) > threshold:
                dawn = local(crossing(peak, dark, threshold))
                elapsed = round((minute(dawn) - minute(end)).total_seconds() / 60)
                if elapsed > 0:
                    night = Night(end, dawn, elapsed)
        return Twilight(start, end, minutes)

    dawn = half(rise, True)
    dusk = half(setting, False)
    return dawn, dusk, night


def index(day):
    return (
        date(2001, day.month, min(day.day, 28) if day.month == 2 else day.day)
        - date(2001, 1, 1)
    ).days


def ra(longitude):
    a = radians(longitude)
    return degrees(atan2(sin(a) * cos(TILT), cos(a)))


def distance(angle, offset=OFFSET):
    # Intersection of a radial arm with the eccentric ecliptic.
    b = -offset * sin(radians(angle))
    return b + sqrt(EQ**2 + b**2)


@dataclass(frozen=True)
class State:
    time: datetime
    hand: float
    zodiac: float
    sun: float
    moon: float
    phase: float
    rise: datetime | None
    setting: datetime | None
    offset: float = OFFSET
    planets: tuple[tuple[str, float], ...] = ()


def dial_times(s, place):
    """Read the three extra scales in hours, using the displayed model."""
    old = None
    if s.setting is not None:
        old = (hour(s.time) - hour(s.setting)) % 24
    star = s.zodiac / 15

    # Invert the projection used by the unequal-hour curves in dials.backdrop.
    # Both declination and dial latitude reflect in the southern projection.
    r = distance(s.sun - s.zodiac, s.offset)
    dec = 2 * atan(r / EQ) - pi / 2
    lat = radians(place.dial_latitude)
    babylonian = None
    if pi / 2 - abs(lat) > 0.005 and abs(lat) + abs(dec) < pi / 2:
        half = degrees(acos(max(-1, min(1, -tan(lat) * tan(dec)))))
        angle = (s.sun + 180) % 360 - 180
        if -half <= angle < half:
            babylonian = 6 * (1 + angle / half)
    return old, star, babylonian


PLANETS = (
    ephem.Mercury,
    ephem.Venus,
    ephem.Mars,
    ephem.Jupiter,
    ephem.Saturn,
    ephem.Uranus,
    ephem.Neptune,
)


def planet_longitudes(t):
    """Geocentric ecliptic longitudes referred to the equinox of date."""
    epoch = ephem.Date(ephem_day(t.astimezone(timezone.utc).replace(tzinfo=None)))
    return tuple(
        (body.__name__, degrees(ephem.Ecliptic(body(epoch), epoch=epoch).lon) % 360)
        for body in PLANETS
    )


def apparent_solar_zone(t, place=HOME):
    """Instantaneous UTC offset for the local sundial reading at t only."""
    utc = t.astimezone(timezone.utc)
    o = observer(place)
    o.date = ephem_day(utc.replace(tzinfo=None))
    # Solar noon is zero hour angle. Choose the date nearest local mean
    # time, even across midnight or on the far side of the date line.
    apparent = 43200 + degrees(ephem.Sun(o).ha) * 240
    utc_seconds = hour(utc) * 3600
    mean_offset = place.lon * 240
    correction = (apparent - utc_seconds - mean_offset + 43200) % 86400 - 43200
    return timezone(timedelta(seconds=mean_offset + correction), "LAT")


def sky(t, place=HOME):
    o = observer(place)
    o.date = ephem_day(t.astimezone(timezone.utc).replace(tzinfo=None))
    sun, moon = ephem.Sun(o), ephem.Moon(o)
    star = degrees(o.sidereal_time())

    def longitude(body):
        return degrees(ephem.Ecliptic(body, epoch=o.date).lon)

    s, m = longitude(sun), longitude(moon)
    return star, star - ra(s), star - ra(m), (m - s) % 360


def analemma(t, place=HOME):
    """Sun positions at the paused UTC time, matching 24-hour cursor steps."""
    utc = t.astimezone(timezone.utc)
    return _annual_sun(utc.replace(month=1, day=1), place)


@lru_cache(8)
def _annual_sun(start, place):
    # Reuse the same curve as the user steps through days of this year.
    offset = -OFFSET if place.southern else OFFSET
    positions = []
    t = start
    while t.year == start.year:
        star, sun, _, _ = sky(t, place)
        positions.append((sun, distance(sun - star, offset)))
        t += timedelta(days=1)
    return tuple(positions)


SKY = "Sky"
MEDIEVAL = "Medieval gears"
MODERN = "Modern gears"
MODELS = (SKY, MEDIEVAL, MODERN)
# Petr Skála, Astroláb orloje a nebeská mechanika, p. 1. The lunar arm
# loses one revolution relative to the hand in this many solar days.
MODERN_SYNODIC_DAYS = 29.53229294
DEFAULT_GEAR_DATE = date(2025, 1, 1)


@lru_cache(32)
def reference(place, gear_date):
    start = datetime.combine(gear_date, datetime.min.time(), tzinfo=place.clock)
    return start.astimezone(timezone.utc), sky(start, place)


def state(
    t,
    gears=False,
    place=HOME,
    gear_date=DEFAULT_GEAR_DATE,
    gear_place=None,
    show_planets=False,
):
    if t.utcoffset() is None:
        raise ValueError("An aware datetime is required")
    t = place.wall(t)
    hand = (hour(t) - 12) * 15
    # Preserve the original boolean calling convention for existing callers.
    mode = MEDIEVAL if gears is True else SKY if gears is False else gears
    if mode not in MODELS:
        raise ValueError("Unknown clock model")
    if mode != SKY:
        start, (z, _, m, p) = reference(gear_place or place, gear_date)
        d = (t.astimezone(timezone.utc) - start).total_seconds() / 86400
        star = z + 360 * d * 366 / 365
        sun = hand
        if mode == MEDIEVAL:
            moon = m + 360 * d * 366 / 379
            phase = p + 360 * d / 29.5
        else:
            turns = d * (1 - 1 / MODERN_SYNODIC_DAYS)
            moon = m + 360 * turns
            # The two-start worm advances the 57-tooth phase wheel twice
            # per turn of the lunar arm, independently of solar alignment.
            phase = p + 360 * turns * 2 / 57
    else:
        star, sun, moon, phase = sky(t, place)
    return State(
        t,
        hand,
        star % 360,
        sun % 360,
        moon % 360,
        phase % 360,
        *daylight(t.date(), place),
        -OFFSET if place.southern else OFFSET,
        planet_longitudes(t) if show_planets else (),
    )
