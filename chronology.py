"""Calendar labels for continuous days stored as Python Gregorian dates."""

from datetime import date, timedelta
from typing import NamedTuple
from PySide6.QtCore import QCalendar, QDate, QDateTime, QTime, QTimeZone, QSignalBlocker
from places import CITIES, key

JULIAN = QCalendar("Julian")
GREGORIAN = QCalendar("Gregorian")
MODES = ("Automatic", "Gregorian", "Julian", "Custom reform")
# First Gregorian day. Country defaults approximate regions with multiple reforms.
# https://kalendar.beda.cz/data-prijeti-gregorianskeho-kalendare-v-ruznych-zemich
REFORMS = {
    code: date.fromisoformat(day)
    for day, countries in (
        ("1582-10-15", "IT VA SM ES PT PL AD MT"),
        ("1582-12-20", "FR MC"),
        ("1582-12-31", "LU"),
        ("1583-01-12", "NL"),
        ("1583-01-01", "BE"),
        ("1583-12-25", "SI"),
        ("1584-01-17", "CZ AT"),
        ("1587-11-01", "HU SK HR"),
        ("1700-03-01", "DE DK NO"),
        ("1700-11-28", "IS"),
        ("1701-01-12", "CH"),
        ("1752-09-14", "GB IE US CA"),
        ("1753-03-01", "SE FI"),
        ("1912-12-01", "AL"),
        ("1915-05-25", "LT"),
        ("1916-04-14", "BG"),
        ("1918-01-14", "EE"),
        ("1918-02-14", "RU BY"),
        ("1918-02-15", "LV"),
        ("1918-03-01", "UA"),
        ("1919-01-28", "RS ME MK"),
        ("1919-04-14", "RO"),
        ("1923-03-01", "GR"),
    )
    for code in countries.split()
}
COUNTRIES = {key(p.country): r["code"] for p, r in CITIES}
COUNTRIES.update(
    {
        "cesko": "CZ",
        "ceska republika": "CZ",
        "czech republic": "CZ",
        "uk": "GB",
        "great britain": "GB",
        "england": "GB",
        "usa": "US",
        "united states of america": "US",
        "netherlands": "NL",
        "russian federation": "RU",
    }
)
ZONES = {
    p.zone: r["code"]
    for p, r in CITIES
    if r["code"] in REFORMS and not p.zone.startswith("Etc/")
}


def adoption(place):
    country = key(place.country.strip())
    code = COUNTRIES.get(country, country.upper()) if country else ZONES.get(place.zone)
    name = key(place.name.strip())
    if code == "CZ":
        if name in {
            "brno",
            "olomouc",
            "zlin",
            "ostrava",
            "jihlava",
            "trebic",
            "znojmo",
            "prerov",
            "kromeriz",
            "prostejov",
            "mistek",
        }:
            return date(1584, 10, 14)
        if name in {
            "opava",
            "havirov",
            "frydek",
            "frydek-mistek",
            "karvina",
            "cesky tesin",
        }:
            return date(1584, 1, 23)
        if name == "cheb":
            return date(1604, 8, 9)
    if code == "DE" and name in {"munich", "munchen"}:
        return date(1583, 10, 16)
    return REFORMS.get(code, date.min)


class Label(NamedTuple):
    year: int
    month: int
    day: int
    julian: bool

    def text(self, short=False):
        stamp = (
            f"{self.day:02}.{self.month:02}."
            if short
            else f"{self.day:02}. {self.month:02}. {self.year}"
        )
        return stamp + (" (Julian)" if self.julian else "")


class Calendar:
    def __init__(self, place, mode="Automatic", custom=date(1582, 10, 15)):
        self.reform = {
            "Automatic": adoption(place),
            "Julian": date.max,
            "Gregorian": date.min,
            "Custom reform": custom,
        }[mode]
        self.first = self.resolve(1400, 1, 1)
        self.last = self.resolve(3000, 12, 31)
        self.standard_from = self.resolve(1880, 1, 1) or self.reform

    def system(self, day):
        return JULIAN if day < self.reform else GREGORIAN

    def label(self, day):
        if day >= self.reform:
            return Label(day.year, day.month, day.day, False)
        q = QDate(day.year, day.month, day.day)
        return Label(q.year(JULIAN), q.month(JULIAN), q.day(JULIAN), True)

    def resolve(self, y, m, d):
        """Return None for a nonexistent date, including skipped reform days."""
        if (y, m, d) >= (self.reform.year, self.reform.month, self.reform.day):
            try:
                return date(y, m, d)
            except ValueError:
                return None
        q = QDate(y, m, d, JULIAN)
        if q.isValid() and q.toPython() < self.reform:
            return q.toPython()
        return None

    def transition(self):
        if self.reform == date.min:
            return "Gregorian throughout"
        if self.reform == date.max:
            return "Julian throughout"
        return f"{self.label(self.reform-timedelta(days=1)).text()} → {self.reform:%d. %m. %Y} (Gregorian)"


class DateField:
    """Keep the entered day/month/year when editing across a reform."""

    def __init__(self, edit, rules, status, ok, clock=None):
        self.edit, self.rules, self.status, self.ok, self.clock = (
            edit,
            rules,
            status,
            ok,
            clock,
        )
        edit.setCalendarPopup(True)
        edit.setKeyboardTracking(False)
        edit.setTimeZone(QTimeZone.utc())
        self.set_bounds(GREGORIAN)
        edit.dateChanged.connect(self.changed)

    def set_bounds(self, system):
        # setDateRange alone inherits local time offsets at the end points.
        self.edit.setDateTimeRange(
            QDateTime(QDate(1400, 1, 1, system), QTime(0, 0), QTimeZone.utc()),
            QDateTime(
                QDate(3000, 12, 31, system), QTime(23, 59, 59, 999), QTimeZone.utc()
            ),
        )

    def set(self, day):
        day = max(self.rules.first, min(day, self.rules.last))
        edit = self.edit
        system = self.rules.system(day)
        wall_time = edit.time()
        with QSignalBlocker(edit):
            if edit.calendar().name() != system.name():
                edit.setCalendar(system)
                edit.calendarWidget().setCalendar(system)
                self.set_bounds(system)
            edit.setDate(day)
            edit.setTime(wall_time)
        self.ok.setEnabled(True)
        zone = f"   ·   {self.clock(day)}" if self.clock else ""
        self.status.setText(system.name() + zone)

    def changed(self, q):
        system = self.edit.calendar()
        day = self.rules.resolve(q.year(system), q.month(system), q.day(system))
        if day is None:
            self.ok.setEnabled(False)
            self.status.setText("Date omitted or invalid. Choose another day.")
        else:
            self.set(day)
