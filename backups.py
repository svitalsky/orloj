"""Portable backups of the personal database and persistent preferences only."""

from dataclasses import asdict, fields, replace
from datetime import date
import base64
import json
import os
from pathlib import Path
import tempfile
from typing import NamedTuple
from zipfile import ZipFile, ZIP_DEFLATED

from PySide6.QtCore import QByteArray, QPoint
from PySide6.QtWidgets import QWidget

from places import BUILTIN_CATEGORIES, CITIES, HOME, Place, Store, key as name_key
from profiles import Profile
from preferences import POSITION_KEYS
from model import DEFAULT_GEAR_DATE

ALL = "all"
PROFILES = "profiles"
LOCATIONS = "locations"
SCOPES = {
    ALL: "All saved data",
    PROFILES: "Profiles only",
    LOCATIONS: "Saved locations and categories only",
}
PRESET_NAMES = {row["id"]: p.name for p, row in CITIES}


class Backup(NamedTuple):
    values: dict | None
    profile: Profile | None
    stage: Store
    scope: str = ALL
    additions: dict | None = None


MEMBER = "orloj.json"
LIMIT = 32 * 1024 * 1024
PRESETS = {-r["id"]: r["categories"] for _, r in CITIES}
# The active model is a session choice. Named profiles do store their model.
PROFILE_KEYS = {
    "gear_date": "gearDate",
    "calendar": "calendarMode",
    "reform_date": "firstGregorian",
    "automatic_time": "automaticDialTime",
    "planets": "showPlanets",
    "twilight": "twilightBands",
    "analemma": "showAnalemma",
}
DEFAULTS = {
    "home": HOME.encode(),
    "observer": HOME.encode(),
    "defaultGearDate": DEFAULT_GEAR_DATE.isoformat(),
    "gothic": True,
    "layout": 1,
    "view": 0,
    "desktop/active": False,
    "desktop/text": False,
    "desktop/below": False,
    "desktop/every": False,
    "desktop/dayKeys": False,
    "desktop/diameter": 320,
    "desktop/infoTimeout": 10,
}
for name, value in asdict(Profile()).items():
    if name not in ("model", "numerals"):
        prefix = "desktop/" if name.startswith("info_") else "layers/"
        PROFILE_KEYS.setdefault(name, prefix + name)
        DEFAULTS[PROFILE_KEYS[name]] = value


def require(condition, message="Invalid or incomplete Orloj backup."):
    if not condition:
        raise ValueError(message)


def preferences(settings):
    result = {
        k: settings.value(k, default, type=type(default))
        for k, default in DEFAULTS.items()
    }
    for key in ("home", "observer"):
        result[key] = asdict(Place.decode(result[key]))
    if settings.contains("selectedProfile"):
        result["selectedProfile"] = settings.value("selectedProfile", type=str)
    if settings.contains("help/window"):
        result["help/window"] = settings.value("help/window")
    if settings.contains("geometry"):
        result["geometry"] = base64.b64encode(bytes(settings.value("geometry"))).decode(
            "ascii"
        )
    for key in POSITION_KEYS:
        if settings.contains(key):
            point = settings.value(key, type=QPoint)
            result[key] = [point.x(), point.y()]
    return result


def decode_place(data):
    require(isinstance(data, dict) and set(data) == {f.name for f in fields(Place)})
    require(type(data["override"]) is bool)
    return Place(**data)


def decode_preferences(raw):
    require(
        isinstance(raw, dict)
        and DEFAULTS.keys()
        <= raw.keys()
        <= DEFAULTS.keys()
        | {"geometry", "help/window", *POSITION_KEYS, "selectedProfile"}
    )
    require(isinstance(raw.get("selectedProfile", ""), str))
    values = raw.copy()
    for key in ("home", "observer"):
        values[key] = decode_place(raw[key]).encode()
    for key, default in DEFAULTS.items():
        require(type(values[key]) is type(default))
    require(values["view"] in range(3) and values["layout"] in (1, 2))
    require(
        0 <= values["desktop/infoTimeout"] <= 3600
        and 1 <= values["desktop/diameter"] <= 100000
    )
    require(
        date(1401, 1, 1)
        <= date.fromisoformat(values["defaultGearDate"])
        <= date(3000, 12, 31)
    )
    if "help/window" in raw:
        win = raw["help/window"]
        require(
            type(win) is dict
            and set(win) == {"width", "height", "horizontal", "vertical"}
        )
        require(
            all(
                type(win[k]) is int and 0 < win[k] < 1000000
                for k in ("width", "height")
            )
        )
        require(all(type(win[k]) is bool for k in ("horizontal", "vertical")))
    if "geometry" in raw:
        data = QByteArray(base64.b64decode(raw["geometry"], validate=True))
        require(
            len(data) <= 4096 and QWidget().restoreGeometry(data),
            "Invalid window geometry.",
        )
        values["geometry"] = data
    for key in raw.keys() & set(POSITION_KEYS):
        xy = raw[key]
        require(
            type(xy) is list
            and len(xy) == 2
            and all(type(x) is int and abs(x) < 1000000 for x in xy)
        )
        values[key] = QPoint(*xy)
    profile = Profile.decode(
        json.dumps(
            dict(
                numerals="Gothic" if values["gothic"] else "Arabic",
                **{k: values[v] for k, v in PROFILE_KEYS.items()},
            )
        )
    )
    return values, profile


def database_data(store, scope=ALL):
    data = {}
    if scope != LOCATIONS:
        data["profiles"] = [
            dict(name=r["name"], settings=asdict(Profile.decode(r["settings"])))
            for r in store.profiles()
        ]
    if scope != PROFILES:
        data.update(location_data(store))
    return data


def location_data(store):
    memberships = {}
    for ident, name in store.db.execute(
        "SELECT location,name FROM memberships JOIN categories ON category=categories.id ORDER BY name"
    ):
        memberships.setdefault(ident, []).append(name)
    locations = []
    for place, row in store.rows():
        ident = row["id"]
        if (
            ident in PRESETS
            and row["categories"] == PRESETS[ident]
            and not row["favorite"]
            and not row["notes"]
            and ident not in memberships
        ):
            continue
        entry = {"preset": -ident} if ident < 0 else {"place": asdict(place)}
        entry.update(
            favorite=bool(row["favorite"]),
            notes=row["notes"],
            groups=[c for c in row["categories"].split(",") if c in BUILTIN_CATEGORIES],
            categories=memberships.get(ident, []),
        )
        locations.append(entry)
    return dict(
        locations=locations,
        categories=[r["name"] for r in store.categories()],
    )


def write_backup(path, settings, store, scope=ALL):
    require(scope in SCOPES)
    payload = dict(format="Orloj", version=1, **database_data(store, scope))
    if scope == ALL:
        payload["preferences"] = preferences(settings)
    else:
        payload.update(version=2, scope=scope)
    data = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False).encode(
        "utf-8"
    )
    require(len(data) <= LIMIT, "The backup exceeds the 32 MiB JSON limit.")
    # Never leave a partial archive over a previous export.
    with tempfile.NamedTemporaryFile(dir=Path(path).parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with ZipFile(temp, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr(MEMBER, data)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def populate(store, data):
    for name in ("locations", "categories", "profiles"):
        require(isinstance(data[name], list))
    categories = {name: store.category(name) for name in data["categories"]}
    for item in data["profiles"]:
        require(isinstance(item["name"], str) and item["name"].strip())
        require(set(item["settings"]) == set(asdict(Profile())))
        profile = Profile.decode(json.dumps(item["settings"]))
        store.save_profile(item["name"], profile.encode())
    seen = set()
    for row in data["locations"]:
        require(("preset" in row) != ("place" in row))
        if "preset" in row:
            require(
                type(row["preset"]) is int and -row["preset"] in PRESETS,
                "Unknown predefined location.",
            )
            ident = -row["preset"]
            groups = []
        else:
            ident = store.save(decode_place(row["place"]))
            groups = ["custom"]
        require(
            ident not in seen
            and type(row["favorite"]) is bool
            and isinstance(row["notes"], str)
        )
        seen.add(ident)
        require(
            isinstance(row["groups"], list)
            and set(row["groups"]) <= BUILTIN_CATEGORIES.keys()
        )
        groups.extend(row["groups"])
        require(
            isinstance(row["categories"], list)
            and set(row["categories"]) <= categories.keys()
        )
        with store.db:
            store.db.execute(
                "UPDATE locations SET favorite=?,notes=?,categories=? WHERE id=?",
                (row["favorite"], row["notes"], ",".join(groups), ident),
            )
            store.db.executemany(
                "INSERT INTO memberships(location,category) VALUES (?,?)",
                [(ident, categories[c]) for c in row["categories"]],
            )


def read_backup(path):
    # Read a single known member without extracting any paths.
    with ZipFile(path) as archive:
        require(archive.namelist() == [MEMBER], "Choose a ZIP exported by Orloj.")
        require(archive.getinfo(MEMBER).file_size <= LIMIT, "Backup too large.")
        data = json.loads(archive.read(MEMBER).decode("utf-8"))
    require(
        isinstance(data, dict) and data.get("format") == "Orloj",
        "Unsupported Orloj backup format.",
    )
    if data.get("version") == 1:
        scope = ALL
        require(
            "scope" not in data
            and {"preferences", "locations", "categories", "profiles"} <= data.keys()
        )
        values, profile = decode_preferences(data["preferences"])
    else:
        scope = data.get("scope")
        require(
            data.get("version") == 2 and scope in (PROFILES, LOCATIONS),
            "Unsupported Orloj backup format.",
        )
        expected = {"profiles"} if scope == PROFILES else {"locations", "categories"}
        require(set(data) == {"format", "version", "scope"} | expected)
        values = profile = None
        data = {"profiles": [], "locations": [], "categories": [], **data}
    staged = Store(":memory:")
    try:
        populate(staged, data)
        return Backup(values, profile, staged, scope)
    except Exception:
        staged.db.close()
        raise


def replace_tables(db, staged, scope):
    tables = () if scope == PROFILES else ("locations", "categories", "memberships")
    if scope != LOCATIONS:
        tables += ("profiles",)
    for table in reversed(tables):
        db.execute(f"DELETE FROM {table}")
    for table in tables:
        rows = staged.execute(f"SELECT * FROM {table}")
        columns = ",".join(col[0] for col in rows.description)
        params = ",".join("?" for _ in rows.description)
        db.executemany(f"INSERT INTO {table} ({columns}) VALUES ({params})", rows)


def location_key(row):
    # A user can save a namesake of a catalogue city, or of another preset.
    return row["preset"] if "preset" in row else name_key(row["place"]["name"])


def prepare(clock, backup, scope, adding, confirm):
    """Plan every choice before writing. A cancelled review discards the plan."""
    require(scope in SCOPES and backup.scope in (ALL, scope))
    plan = backup._replace(scope=scope)
    if scope != ALL:
        plan = plan._replace(values=None, profile=None)
    if not adding:
        return plan

    incoming = database_data(backup.stage, scope)
    current = database_data(clock.store, scope)
    if scope == ALL:
        old = preferences(clock.settings)
        new = dict(backup.values)
        for k in ("home", "observer"):
            new[k] = asdict(Place.decode(new[k]))
        for k in POSITION_KEYS:
            if k in new:
                new[k] = [new[k].x(), new[k].y()]
        if "geometry" in new:
            new["geometry"] = base64.b64encode(bytes(new["geometry"])).decode("ascii")
        if old == new or not confirm("Basic settings", old, new):
            plan = plan._replace(values=None, profile=None)

    if "profiles" in incoming:
        existing = {name_key(r["name"]): r for r in current["profiles"]}
        accepted = []
        for row in incoming["profiles"]:
            old = existing.get(name_key(row["name"]))
            if old is None or (
                old != row and confirm("Profile · " + row["name"], old, row)
            ):
                accepted.append(row)
        incoming["profiles"] = accepted

    if "locations" in incoming:
        categories = {name_key(name): name for name in current["categories"]}
        existing = {location_key(r): r for r in current["locations"]}
        accepted = []
        for row in incoming["locations"]:
            row["categories"] = sorted(
                categories.get(name_key(c), c) for c in row["categories"]
            )
            ident = location_key(row)
            old = existing.get(ident)
            if old is not None:
                if set(old["groups"]) == set(row["groups"]):
                    row["groups"] = old["groups"]
                if old == row:
                    continue
                title = (
                    "Predefined location · " + PRESET_NAMES[ident]
                    if "preset" in row
                    else "Saved location · " + row["place"]["name"]
                )
                if not confirm(title, old, row):
                    continue
            accepted.append(row)
        incoming["locations"] = accepted
    return plan._replace(additions=incoming)


def add_records(store, data):
    """Run inside restore's transaction. Keep local IDs and untouched records."""
    db = store.db
    for row in data.get("profiles", []):
        db.execute(
            """INSERT INTO profiles(name,normalized,settings) VALUES(?,?,?)
            ON CONFLICT(normalized) DO UPDATE SET name=excluded.name,settings=excluded.settings""",
            (row["name"], name_key(row["name"]), json.dumps(row["settings"])),
        )
    if "locations" not in data:
        return
    for name in data["categories"]:
        db.execute(
            """INSERT INTO categories(name,normalized) VALUES(?,?)
            ON CONFLICT(normalized) DO NOTHING""",
            (name, name_key(name)),
        )
    ids = {
        r["normalized"]: r["id"]
        for r in db.execute("SELECT id,normalized FROM categories")
    }
    for row in data["locations"]:
        if "preset" in row:
            ident = -row["preset"]
            groups = row["groups"]
        else:
            p = decode_place(row["place"])
            existing = db.execute(
                "SELECT id FROM locations WHERE custom_key=?", (name_key(p.name),)
            ).fetchone()
            if existing:
                ident = existing[0]
                db.execute(
                    """UPDATE locations SET name=?,lat=?,lon=?,elevation=?,zone=?,minutes=?,mode=?,
                projection=?,offset_override=?,country=? WHERE id=?""",
                    (*asdict(p).values(), ident),
                )
            else:
                ident = store._insert(p)
            groups = ["custom", *row["groups"]]
        db.execute(
            "UPDATE locations SET favorite=?,notes=?,categories=? WHERE id=?",
            (row["favorite"], row["notes"], ",".join(groups), ident),
        )
        db.execute("DELETE FROM memberships WHERE location=?", (ident,))
        db.executemany(
            "INSERT INTO memberships(location,category) VALUES(?,?)",
            [(ident, ids[name_key(c)]) for c in row["categories"]],
        )


def apply_preferences(clock, values, profile):
    if clock.ornament:
        clock.toggle_desktop()
    clock.default_gear_date = date.fromisoformat(values["defaultGearDate"])
    clock.set_home(Place.decode(values["home"]))
    clock.set_place(Place.decode(values["observer"]))
    clock.apply_profile(replace(profile, model=clock.model.currentText()))
    clock.view.setCurrentIndex(values["view"])
    clock.arrangement.setCurrentIndex(values["layout"] - 1)
    clock.info_timeout.setValue(values["desktop/infoTimeout"])
    clock.ornament_arrows.setChecked(values["desktop/dayKeys"])
    cfg = clock.settings
    for key in (*POSITION_KEYS, "geometry", "help/window", "selectedProfile"):
        if key not in values:
            cfg.remove(key)
    for key, value in values.items():
        cfg.setValue(key, value)
    if "geometry" in values:
        clock.restoreGeometry(values["geometry"])
    if values["desktop/active"]:
        clock.toggle_desktop()


def restore(clock, store, backup):
    values, profile, stage, scope, additions = Backup(*backup)
    before = decode_preferences(preferences(clock.settings))
    changed = False
    try:
        with store.db:
            store.db.execute("BEGIN IMMEDIATE")
            if additions is None:
                replace_tables(store.db, stage.db, scope)
            else:
                add_records(store, additions)
            if values is not None:
                changed = True
                apply_preferences(clock, values, profile)
            if scope != LOCATIONS:
                changed = True
                selected = (values if values is not None else before[0]).get(
                    "selectedProfile", ""
                )
                clock.restore_selection(store.profiles(), selected)
    except Exception:
        if changed:
            # Restore the widgets. Discard writes triggered by their signals,
            # since SQLite has already restored the exact previous rows.
            store.db.execute("BEGIN")
            try:
                apply_preferences(clock, *before)
                clock.restore_selection(
                    store.profiles(), before[0].get("selectedProfile", "")
                )
            finally:
                store.db.rollback()
        raise
