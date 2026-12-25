"""Current Orloj preferences, separate from named snapshots in the same DB."""

import base64
import json
from contextlib import nullcontext
from PySide6.QtCore import QByteArray, QPoint, QSettings
from places import OLD_MARKINGS, upgrade_layers

POSITION_KEYS = (
    "desktop/position",
    "settings/position",
    "eclipses/position",
    "help/position",
)


def legacy_values(defaults):
    types = {k: type(v) for k, v in defaults.items()}
    types.update(
        {"desktop/position": QPoint, "geometry": QByteArray, "selectedProfile": str}
    )
    types.update({"layers/hide_" + k: bool for k in OLD_MARKINGS})
    values = {}
    # Read only this application's keys, with the newer file taking precedence.
    for name in ("Praha", "orloj"):
        source = QSettings("Orloj", name)
        source.setFallbacksEnabled(False)
        source.sync()
        for key in types.keys() & set(source.allKeys()):
            values[key] = source.value(key, type=types[key])
        if source.status() != QSettings.NoError:
            raise OSError(f"Cannot read old preferences in {source.fileName()}")
    layers = {k[7:]: values.pop(k) for k in list(values) if k.startswith("layers/")}
    if layers:
        upgrade_layers(layers)
        values.update({"layers/" + k: v for k, v in layers.items()})
    return values


class Preferences:
    def __init__(self, db, defaults):
        self.db = db
        # Table creation and migration commit together. Even an empty table
        # means we already checked the legacy files for this database.
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='preferences'"
            ).fetchone():
                db.execute(
                    "CREATE TABLE preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
                )
                for key, value in legacy_values(defaults).items():
                    self.setValue(key, value)

    def contains(self, key):
        return (
            self.db.execute("SELECT 1 FROM preferences WHERE key=?", (key,)).fetchone()
            is not None
        )

    def value(self, key, default=None, type=None):
        row = self.db.execute(
            "SELECT value FROM preferences WHERE key=?", (key,)
        ).fetchone()
        if row is None:
            return default
        value = json.loads(row[0])
        if key == "geometry":
            return QByteArray(base64.b64decode(value, validate=True))
        if key in POSITION_KEYS:
            return QPoint(*value)
        return type(value) if type else value

    def transaction(self):
        # Join the outer transaction during backup restore or profile loading.
        return nullcontext() if self.db.in_transaction else self.db

    def setValue(self, key, value):
        if isinstance(value, QPoint):
            value = [value.x(), value.y()]
        elif isinstance(value, QByteArray):
            value = base64.b64encode(bytes(value)).decode("ascii")
        with self.transaction():
            self.db.execute(
                """INSERT INTO preferences(key,value) VALUES(?,?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value
                WHERE preferences.value != excluded.value""",
                (key, json.dumps(value, ensure_ascii=False)),
            )

    def remove(self, key):
        with self.transaction():
            self.db.execute(
                "DELETE FROM preferences WHERE key=? OR instr(key, ?)=1",
                (key, key + "/"),
            )
