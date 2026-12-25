"""Eclipse searches by UTC year, with local contacts and horizon crossings."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from math import degrees
import astronomy as astro
from astronomy import astronomy as engine
import ephem
from model import observer, ephem_day, horizon_crossings

UTC = timezone.utc


def instant(t):
    return t.Utc().replace(tzinfo=UTC)


@dataclass(frozen=True)
class Eclipse:
    solar: bool
    kind: str
    global_peak: datetime
    peak: datetime
    contacts: tuple
    coverage: float | None
    central_seconds: float
    visible: tuple
    # Schematic shadow offset, dark radius and penumbra radius in disc radii.
    shadow: tuple

    @property
    def whole(self):
        return self.visible == ((self.contacts[0][1], self.contacts[-1][1]),)

    def above(self, t):
        return any(start <= t <= end for start, end in self.visible)


@lru_cache(3208)
def year_events(year, solar):
    search = astro.SearchGlobalSolarEclipse if solar else astro.SearchLunarEclipse
    # Search by conjunction/opposition, which can fall across New Year.
    t = astro.Time.Make(year, 1, 1, 0, 0, 0).AddDays(-2)
    result = []
    while True:
        event = search(t)
        y = instant(event.peak).year
        if y > year:
            return tuple(result)
        if y == year:
            result.append(event)
        t = event.peak.AddDays(10)


def altitude(place, solar, t):
    o = observer(place)
    o.date = ephem_day(t.astimezone(UTC).replace(tzinfo=None))
    body = ephem.Sun(o) if solar else ephem.Moon(o)
    return degrees(body.alt), body.alt + body.radius >= o.horizon


def visible_parts(place, solar, start, end):
    # Split the eclipse at every crossing. Both ends can be below the
    # horizon even when the middle is visible at high latitudes.
    body = ephem.Sun() if solar else ephem.Moon()
    crossings = horizon_crossings(
        observer(place), start.replace(tzinfo=None), end.replace(tzinfo=None), body
    )
    times = [start, *(t for t, _ in crossings), end]
    return tuple(
        (a, b)
        for a, b in zip(times, times[1:])
        if altitude(place, solar, a + (b - a) / 2)[1]
    )


def solar_details(event, place):
    # Astronomy Engine 2.1.19's public forward-only local search skips
    # events with both contacts below the horizon. Evaluate this specific
    # conjunction instead, then use Orloj's own upper-limb visibility rule.
    site = astro.Observer(place.lat, place.lon, place.elevation)
    shadow = engine._PeakLocalMoonShadow(event.peak, site)
    peak = instant(event.peak)
    if shadow.r < shadow.p:
        local = engine._LocalEclipse(shadow, site)
        start, end = instant(local.partial_begin.time), instant(local.partial_end.time)
        visible = visible_parts(place, True, start, end)
        if visible:
            maximum = instant(local.peak.time)
            contacts = [
                ("Eclipse begins", start),
                ("Maximum", maximum),
                ("Eclipse ends", end),
            ]
            duration = 0
            if local.total_begin:
                a, b = instant(local.total_begin.time), instant(local.total_end.time)
                duration = (b - a).total_seconds()
                stage = (
                    "Totality"
                    if local.kind == astro.EclipseKind.Total
                    else "Annularity"
                )
                contacts[1:2] = [
                    (stage + " begins", a),
                    ("Maximum", maximum),
                    (stage + " ends", b),
                ]
            return Eclipse(
                True,
                local.kind.name,
                peak,
                maximum,
                tuple(contacts),
                local.obscuration,
                duration,
                visible,
                solar_disc(shadow, shadow.r),
            )
    # No local eclipse. Show the global classification and greatest instant.
    shadow = engine._MoonShadow(event.peak)
    offset = max(0, shadow.r - engine._EARTH_EQUATORIAL_RADIUS_KM)
    return Eclipse(
        True,
        event.kind.name,
        peak,
        peak,
        (("Global maximum", peak),),
        event.obscuration,
        0,
        (),
        solar_disc(shadow, offset),
    )


def solar_disc(shadow, offset):
    # At the observer plane the penumbral and umbral radii are
    # respectively the sum and signed difference of the apparent radii.
    sun = (shadow.p - shadow.k) / 2
    return offset / sun, (shadow.p + shadow.k) / (2 * sun), 0


def lunar_details(event, place):
    peak = instant(event.peak)
    rows = [("Maximum", peak)]
    for name, minutes in (
        ("Totality", event.sd_total),
        ("Partial phase", event.sd_partial),
        ("Penumbral phase", event.sd_penum),
    ):
        if minutes:
            delta = timedelta(minutes=minutes)
            rows.insert(0, (name + " begins", peak - delta))
            rows.append((name + " ends", peak + delta))
    visible = visible_parts(place, False, rows[0][1], rows[-1][1])
    shadow = engine._EarthShadow(event.peak)
    geometry = tuple(
        x / engine._MOON_MEAN_RADIUS_KM for x in (shadow.r, shadow.k, shadow.p)
    )
    return Eclipse(
        False,
        event.kind.name,
        peak,
        peak,
        tuple(rows),
        event.obscuration,
        event.sd_total * 120,
        visible,
        geometry,
    )


@lru_cache(4096)
def details(year, index, solar, place):
    event = year_events(year, solar)[index]
    return (solar_details if solar else lunar_details)(event, place)


def matches_kind(actual, selected):
    if selected == "Annular or total":
        return actual in ("Annular", "Total")
    if selected == "Partial or total":
        return actual in ("Partial", "Total")
    return selected is None or actual == selected


def find_eclipse(
    place,
    solar,
    local_only,
    anchor,
    direction,
    first,
    last,
    inclusive=False,
    kind=None,
    progress=None,
):
    """Use the global peak for stable ordering, even across a filter change."""
    year = (anchor - timedelta(days=direction) if inclusive else anchor).year
    while first.year - 1 <= year <= last.year + 1:
        if progress:
            progress(year)
        indices = range(len(year_events(year, solar)))
        for i in indices if direction > 0 else reversed(indices):
            raw = year_events(year, solar)[i]
            delta = (instant(raw.peak) - anchor).total_seconds() * direction
            if delta < (-86400 if inclusive else 1):
                continue
            if not solar and not matches_kind(raw.kind.name, kind):
                continue
            if (
                solar
                and raw.kind.name == "Partial"
                and not matches_kind("Partial", kind)
            ):
                continue
            e = details(year, i, solar, place)
            if not matches_kind(e.kind, kind):
                continue
            if (
                inclusive
                and (e.contacts[-1 if direction > 0 else 0][1] - anchor).total_seconds()
                * direction
                < 0
            ):
                continue
            if first <= e.peak < last and (e.visible or not local_only):
                return e
        year += direction
    return None


def eclipse_bounds(clock):
    def midnight(day):
        return datetime.combine(
            day, datetime.min.time(), tzinfo=clock.dial_place(day).clock
        ).astimezone(UTC)

    return midnight(clock.calendar.first), midnight(
        clock.calendar.last + timedelta(days=1)
    )


@lru_cache(128)
def _visible_event(place, solar, anchor, first, last, inclusive):
    event = find_eclipse(place, solar, True, anchor, 1, first, last, inclusive)
    if event is None:
        return None, None
    return event, altitude(place, solar, event.peak)[0]


def upcoming_eclipse(place, solar, utc, first, last):
    """Reuse the day's search until the last locally visible contact."""
    day = utc.replace(hour=0, minute=0, second=0, microsecond=0)
    event, angle = _visible_event(place, solar, day, first, last, True)
    if event and utc >= event.visible[-1][1]:
        return _visible_event(place, solar, event.global_peak, first, last, False)
    return event, angle
