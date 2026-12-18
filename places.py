"""Portable location catalogue and individual observer settings."""

import csv
import json
import os
import tempfile
from dataclasses import dataclass, asdict
from datetime import timezone, timedelta, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from functools import cached_property

ROOT = Path(__file__).resolve().parent / "locations"
CUSTOM = ROOT / "custom.json"
MODES = ("Standard time", "Civil time (DST)", "Local mean solar time")


def offset_label(minutes):
    return f"UTC{'+' if minutes>=0 else '-'}{abs(minutes)//60:02}:{abs(minutes)%60:02}"


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float
    elevation: int
    zone: str
    minutes: int
    mode: int = 0

    def __post_init__(self):
        if (
            not isinstance(self.name, str)
            or not self.name.strip()
            or not isinstance(self.zone, str)
            or not isinstance(self.elevation, int)
            or not isinstance(self.minutes, int)
            or self.minutes % 15 != 0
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
        ZoneInfo(self.zone)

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

    def encode(self):
        return json.dumps(asdict(self), ensure_ascii=False)


def catalogue():
    with (ROOT / "cities.tsv").open(encoding="utf8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            p = Place(
                r["name"],
                float(r["lat"]),
                float(r["lon"]),
                int(r["elevation"]),
                r["zone"],
                int(r["minutes"]),
            )
            yield p, r


CITIES = list(catalogue())
HOME = next(p for p, r in CITIES if p.name == "Praha")


def load_custom(path=CUSTOM):
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf8"))
    if not isinstance(data, list):
        raise ValueError("Expected a list of locations")
    return [Place(**x) for x in data]


def store_custom(items, path=CUSTOM):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_text(
            json.dumps([asdict(p) for p in items], ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
        )
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
