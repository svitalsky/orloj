"""Angles are clockwise from noon. All input instants must be aware."""

from datetime import datetime, timezone, timedelta, date
from math import degrees, radians, atan2, cos, sin, tan, sqrt
from functools import lru_cache
from zoneinfo import ZoneInfo
from dataclasses import dataclass
import ephem

PRAGUE = ZoneInfo("Europe/Prague")
CET = timezone(timedelta(hours=1))
LAT = radians(50.087)
TILT = radians(23.44)
EQ = 227.0
OFFSET = EQ * tan(TILT)
RADIUS = EQ / cos(TILT)
OUTER = RADIUS + OFFSET
INNER = RADIUS - OFFSET


def observer():
    o = ephem.Observer()
    o.lat, o.lon, o.elevation = LAT, radians(14.421), 195
    o.pressure = 0
    o.horizon = "-0:34"
    return o


def hour(t):
    return t.hour + t.minute / 60 + (t.second + t.microsecond / 1e6) / 3600


@lru_cache(32)
def daylight(day):
    o = observer()
    o.date = datetime(day.year, day.month, day.day)
    sun = ephem.Sun()

    def local(value):
        return value.datetime().replace(tzinfo=timezone.utc).astimezone(CET)

    return local(o.next_rising(sun)), local(o.next_setting(sun))


def index(day):
    return (
        date(2001, day.month, min(day.day, 28) if day.month == 2 else day.day)
        - date(2001, 1, 1)
    ).days


def ra(longitude):
    a = radians(longitude)
    return degrees(atan2(sin(a) * cos(TILT), cos(a)))


def distance(angle):
    # Intersection of a radial arm with the eccentric ecliptic.
    b = -OFFSET * sin(radians(angle))
    return b + sqrt(EQ**2 + b**2)


@dataclass(frozen=True)
class State:
    time: datetime
    hand: float
    zodiac: float
    sun: float
    moon: float
    phase: float
    rise: datetime
    setting: datetime


def sky(t):
    o = observer()
    o.date = t.astimezone(timezone.utc).replace(tzinfo=None)
    sun, moon = ephem.Sun(o), ephem.Moon(o)
    star = degrees(o.sidereal_time())

    def longitude(body):
        return degrees(ephem.Ecliptic(body, epoch=o.date).lon)

    s, m = longitude(sun), longitude(moon)
    return star, star - ra(s), star - ra(m), (m - s) % 360


@lru_cache(1)
def reference():
    return sky(datetime(2025, 1, 1, tzinfo=CET))


def state(t, gears=False):
    if t.utcoffset() is None:
        raise ValueError("An aware datetime is required")
    t = t.astimezone(CET)
    hand = (hour(t) - 12) * 15
    if gears:
        d = (t - datetime(2025, 1, 1, tzinfo=CET)).total_seconds() / 86400
        z, s, m, p = reference()
        star = z + 360 * d * 366 / 365
        sun = hand
        moon = m + 360 * d * 366 / 379
        phase = p + 360 * d / 29.5
    else:
        star, sun, moon, phase = sky(t)
    return State(
        t, hand, star % 360, sun % 360, moon % 360, phase % 360, *daylight(t.date())
    )
