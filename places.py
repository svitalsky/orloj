"""Portable location catalogue and individual observer settings."""

import sqlite3
import unicodedata
from contextlib import closing
import json
from dataclasses import dataclass, asdict
from datetime import timezone, timedelta, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from functools import cached_property, lru_cache

ROOT = Path(__file__).resolve().parent / "locations"
DATABASE = ROOT / "locations.sqlite3"
PROJECTIONS = ("Automatic", "Northern (Prague)", "Southern")
MODES = ("Standard time", "Civil time (DST)", "Local mean solar time")


def offset_label(minutes):
    return f"UTC{'+' if minutes>=0 else '-'}{abs(minutes)//60:02}:{abs(minutes)%60:02}"


def standard_minutes(name):
    return _standard_minutes(name, datetime.now().year)


@lru_cache(1024)
def _standard_minutes(name, year):
    # Use the lower seasonal offset, except for the Ramadan suspension.
    z = ZoneInfo(name)
    if name in ("Africa/Casablanca", "Africa/El_Aaiun"):
        return 60
    return min(
        int(datetime(year, m, 15, tzinfo=z).utcoffset().total_seconds() / 60)
        for m in range(1, 13)
    )


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float
    elevation: int
    zone: str
    minutes: int
    mode: int = 0
    projection: int = 0
    override: bool | None = None
    country: str = ""

    def __post_init__(self):
        if (
            not isinstance(self.name, str)
            or not self.name.strip()
            or not isinstance(self.country, str)
            or not isinstance(self.zone, str)
            or not isinstance(self.elevation, int)
            or not isinstance(self.minutes, int)
            or self.minutes % 15 != 0
            or not isinstance(self.projection, int)
            or self.projection not in range(len(PROJECTIONS))
            or not isinstance(self.mode, int)
            or not -90 <= self.lat <= 90
            or not -180 <= self.lon <= 180
            or not -500 <= self.elevation <= 9000
            or not -720 <= self.minutes <= 840
            or self.mode not in range(3)
        ):
            raise ValueError(
                "Check the name, coordinates, elevation and time settings."
            )
        automatic = standard_minutes(self.zone)
        # Older settings stored only the number. Preserve differing offsets.
        if self.override is None:
            object.__setattr__(self, "override", self.minutes != automatic)
        if not self.override:
            object.__setattr__(self, "minutes", automatic)

    @property
    def southern(self):
        return self.lat < 0 if self.projection == 0 else self.projection == 2

    @property
    def dial_latitude(self):
        # Reflect latitude together with declination to preserve solar altitude.
        return -self.lat if self.southern else self.lat

    @cached_property
    def clock(self):
        if self.mode == 1:
            return ZoneInfo(self.zone)
        if self.mode == 2:
            return timezone(timedelta(seconds=round(240 * self.lon)), "LMT")
        name = (
            "CET"
            if self.minutes == 60 and self.zone == "Europe/Prague"
            else offset_label(self.minutes)
        )
        return timezone(timedelta(minutes=self.minutes), name)

    def wall(self, t):
        return t.astimezone(self.clock)

    @classmethod
    def decode(cls, text):
        data = json.loads(text)
        place = cls(**data)
        if "country" not in data:
            for preset, _ in CITIES:
                if (preset.name, preset.lat, preset.lon) == (
                    place.name,
                    place.lat,
                    place.lon,
                ):
                    return cls(**data, country=preset.country)
        return place

    def encode(self):
        return json.dumps(asdict(self), ensure_ascii=False)


def key(text):
    return "".join(
        c
        for c in unicodedata.normalize(
            "NFD",
            text.casefold().translate(
                str.maketrans(
                    {"ø": "o", "ł": "l", "æ": "ae", "ð": "d", "þ": "th", "ı": "i"}
                )
            ),
        )
        if not unicodedata.combining(c)
    )


def catalogue():
    uri = (ROOT / "catalogue.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        for row in db.execute("SELECT * FROM cities ORDER BY id"):
            r = dict(row)
            yield Place(
                *(r[k] for k in ("name", "lat", "lon", "elevation", "zone", "minutes")),
                override=False,
                country=r["country"],
            ), r


CITIES = list(catalogue())
HOME = next(p for p, r in CITIES if p.name == "Praha")
BUILTIN_CATEGORIES = {
    "czech": "Czech cities",
    "europe": "European capitals",
    "world": "World capitals and seats of government",
    "state": "US state capitals",
    "other": "Other locations",
}
GROUPS = {
    "": "All locations",
    "favorites": "Favorites",
    "custom": "Saved locations",
    **BUILTIN_CATEGORIES,
}


OLD_MARKINGS = ("babylonian", "horizon", "tropics", "old_czech", "german")


def upgrade_layers(data):
    """Convert visibility flags once, preserving any already independent choices."""
    for name in OLD_MARKINGS:
        hidden = data.pop("hide_" + name, False)
        data.setdefault(
            "show_" + name, not hidden if isinstance(hidden, bool) else hidden
        )
    data.setdefault("show_twilight", data["show_horizon"])
    data.setdefault("show_night", data["show_twilight"])
    data.setdefault("show_earth", True)
    for name in ("show_star", "show_outer_zodiac"):
        data.setdefault(name, data.get("zodiac", True))


class Store:
    def __init__(self, path=DATABASE):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.executescript("""
            CREATE TABLE IF NOT EXISTS locations(
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL,
                elevation INTEGER NOT NULL, zone TEXT NOT NULL, minutes INTEGER NOT NULL, mode INTEGER NOT NULL,
                custom_key TEXT UNIQUE, favorite INTEGER NOT NULL DEFAULT 0,
                country TEXT DEFAULT '', region TEXT DEFAULT '', code TEXT DEFAULT '',
                aliases TEXT DEFAULT '', categories TEXT DEFAULT 'custom');
            CREATE TABLE IF NOT EXISTS profiles(
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
                normalized TEXT NOT NULL UNIQUE, settings TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, normalized TEXT NOT NULL UNIQUE);
            CREATE TABLE IF NOT EXISTS memberships(
                location INTEGER REFERENCES locations(id) ON DELETE CASCADE,
                category INTEGER REFERENCES categories(id) ON DELETE RESTRICT,
                PRIMARY KEY(location,category));
            CREATE TRIGGER IF NOT EXISTS protect_category BEFORE DELETE ON categories
            WHEN EXISTS(SELECT 1 FROM memberships WHERE category=OLD.id)
            BEGIN SELECT RAISE(ABORT,'Remove all locations from the category first.'); END;
            """)
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                version = self.db.execute("PRAGMA user_version").fetchone()[0]
                if version < 2:
                    self.db.execute(
                        "ALTER TABLE locations ADD COLUMN projection INTEGER NOT NULL DEFAULT 0 CHECK(projection BETWEEN 0 AND 2)"
                    )
                if version < 3:
                    self.db.execute(
                        "ALTER TABLE locations ADD COLUMN offset_override INTEGER NOT NULL DEFAULT 0 CHECK(offset_override IN (0,1))"
                    )
                    for row in self.db.execute(
                        "SELECT id,zone,minutes FROM locations WHERE custom_key IS NOT NULL"
                    ).fetchall():
                        if row["minutes"] != standard_minutes(row["zone"]):
                            self.db.execute(
                                "UPDATE locations SET offset_override=1 WHERE id=?",
                                (row["id"],),
                            )
                # Negative IDs are reserved for bundled cities. Keep favorites and memberships.
                existing = {
                    row[0]
                    for row in self.db.execute("SELECT id FROM locations WHERE id < 0")
                }
                for p, r in CITIES:
                    if -r["id"] not in existing:
                        self.db.execute(
                            """INSERT INTO locations(id,name,lat,lon,elevation,zone,minutes,mode,projection,offset_override,country,region,code,aliases,categories)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (
                                -r["id"],
                                *asdict(p).values(),
                                r["region"],
                                r["code"],
                                r["aliases"],
                                r["categories"],
                            ),
                        )
                if version == 0 and str(path) != ":memory:":
                    legacy = Path(path).with_name("custom.json")
                    if legacy.is_file():
                        items = json.loads(legacy.read_text(encoding="utf8"))
                        if not isinstance(items, list):
                            raise ValueError("Invalid custom.json")
                        for item in items:
                            self._insert(Place(**item))
                if version < 4:
                    self.db.execute(
                        "UPDATE locations SET country='' WHERE custom_key IS NOT NULL AND country='Saved'"
                    )
                if version < 5:
                    if not any(
                        row["name"] == "notes"
                        for row in self.db.execute("PRAGMA table_info(locations)")
                    ):
                        self.db.execute(
                            "ALTER TABLE locations ADD COLUMN notes TEXT NOT NULL DEFAULT ''"
                        )
                if version < 11:
                    # Preserve profile IDs, unknown fields and any existing choices.
                    for row in self.profiles():
                        try:
                            data = json.loads(row["settings"])
                        except (TypeError, ValueError):
                            continue
                        if not isinstance(data, dict):
                            continue
                        for section in (
                            "info_location",
                            "info_time",
                            "info_clocks",
                            "info_light",
                            "info_seasons",
                            "info_mode",
                        ):
                            data.setdefault(section, True)
                        upgrade_layers(data)
                        self.db.execute(
                            "UPDATE profiles SET settings=? WHERE id=?",
                            (json.dumps(data), row["id"]),
                        )
                    self.db.execute("PRAGMA user_version=11")
        except Exception:
            self.db.close()
            raise

    def profiles(self):
        return self.db.execute("SELECT * FROM profiles ORDER BY normalized").fetchall()

    def save_profile(self, name, settings, ident=None):
        with self.db:
            if ident is None:
                return self.db.execute(
                    "INSERT INTO profiles(name,normalized,settings) VALUES(?,?,?)",
                    (name, key(name), settings),
                ).lastrowid
            result = self.db.execute(
                "UPDATE profiles SET name=?,normalized=?,settings=? WHERE id=?",
                (name, key(name), settings, ident),
            )
            if not result.rowcount:
                raise sqlite3.DatabaseError("This profile no longer exists.")
            return ident

    def delete_profile(self, ident):
        with self.db:
            self.db.execute("DELETE FROM profiles WHERE id=?", (ident,))

    def countries(self):
        return sorted(
            (
                row[0]
                for row in self.db.execute(
                    "SELECT DISTINCT country FROM locations WHERE country <> ''"
                )
            ),
            key=key,
        )

    def rows(self, group=""):
        sql = "SELECT * FROM locations"
        args = ()
        if group == "favorites":
            sql += " WHERE favorite=1"
        elif isinstance(group, int):
            sql += " WHERE id IN (SELECT location FROM memberships WHERE category=?)"
            args = (group,)
        elif group:
            sql += " WHERE instr(','||categories||',', ','||?||',')>0"
            args = (group,)
        for row in sorted(
            self.db.execute(sql, args),
            key=lambda r: (key(r["name"]), r["name"], r["id"]),
        ):
            yield Place(
                *(
                    row[k]
                    for k in (
                        "name",
                        "lat",
                        "lon",
                        "elevation",
                        "zone",
                        "minutes",
                        "mode",
                        "projection",
                    )
                ),
                override=bool(row["offset_override"]),
                country=row["country"] or "",
            ), dict(row)

    def record(self, ident):
        return dict(
            self.db.execute("SELECT * FROM locations WHERE id=?", (ident,)).fetchone()
        )

    def _insert(self, p):
        return self.db.execute(
            "INSERT INTO locations(name,lat,lon,elevation,zone,minutes,mode,projection,offset_override,country,custom_key) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (*asdict(p).values(), key(p.name)),
        ).lastrowid

    def save(self, p, ident=None):
        with self.db:
            if ident is None:
                return self._insert(p)
            cur = self.db.execute(
                "UPDATE locations SET name=?,lat=?,lon=?,elevation=?,zone=?,minutes=?,mode=?,projection=?,offset_override=?,country=?,custom_key=? WHERE id=? AND custom_key IS NOT NULL",
                (*asdict(p).values(), key(p.name), ident),
            )
            if not cur.rowcount:
                raise ValueError("Select a saved location to update.")
            return ident

    def delete(self, ident):
        with self.db:
            self.db.execute(
                "DELETE FROM locations WHERE id=? AND custom_key IS NOT NULL", (ident,)
            )

    def set_notes(self, ident, text):
        with self.db:
            cur = self.db.execute(
                "UPDATE locations SET notes=? WHERE id=?", (text, ident)
            )
            if not cur.rowcount:
                raise ValueError("This location no longer exists.")

    def favorite(self, ident, on):
        with self.db:
            self.db.execute("UPDATE locations SET favorite=? WHERE id=?", (on, ident))

    def builtin_categories(self, ident=None):
        members = {code: set() for code in BUILTIN_CATEGORIES}
        for row in self.db.execute("SELECT id,categories FROM locations"):
            for code in row["categories"].split(","):
                if code in members:
                    members[code].add(row["id"])
        return [
            dict(
                id=code,
                name=name,
                size=len(members[code]),
                checked=ident in members[code],
            )
            for code, name in BUILTIN_CATEGORIES.items()
        ]

    def categories(self, ident=None):
        return list(
            self.db.execute(
                """SELECT c.id,c.name,count(m.location) AS size, count(CASE WHEN m.location=? THEN 1 END) AS checked
            FROM categories c LEFT JOIN memberships m ON m.category=c.id GROUP BY c.id ORDER BY c.normalized""",
                (ident,),
            )
        )

    def category(self, name, cid=None):
        name = name.strip()
        if not name or key(name) in map(key, GROUPS.values()):
            raise ValueError("Choose a distinct category name.")
        with self.db:
            if cid is None:
                return self.db.execute(
                    "INSERT INTO categories(name,normalized) VALUES(?,?)",
                    (name, key(name)),
                ).lastrowid
            self.db.execute(
                "UPDATE categories SET name=?,normalized=? WHERE id=?",
                (name, key(name), cid),
            )
            return cid

    def remove_category(self, cid):
        with self.db:
            self.db.execute("DELETE FROM categories WHERE id=?", (cid,))

    def assign(self, ident, cid, on):
        with self.db:
            if cid in BUILTIN_CATEGORIES:
                self.db.execute("BEGIN IMMEDIATE")
                codes = list(filter(None, self.record(ident)["categories"].split(",")))
                if on and cid not in codes:
                    codes.append(cid)
                elif not on and cid in codes:
                    codes.remove(cid)
                self.db.execute(
                    "UPDATE locations SET categories=? WHERE id=?",
                    (",".join(codes), ident),
                )
                return
            self.db.execute(
                (
                    "INSERT OR IGNORE INTO memberships(location,category) VALUES(?,?)"
                    if on
                    else "DELETE FROM memberships WHERE location=? AND category=?"
                ),
                (ident, cid),
            )
