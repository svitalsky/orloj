"""Offline, global eclipse visibility on a half-degree geographic grid."""

from functools import lru_cache
import json
from math import asin, atan2, cos, sin, sqrt, degrees, radians, hypot, isfinite
from pathlib import Path

import astronomy as astro
from astronomy import astronomy as engine
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from eclipses import instant, year_events

W, H = 720, 360
R = engine._EARTH_EQUATORIAL_RADIUS_KM
F = engine._EARTH_FLATTENING
SEA, LAND, COAST = "#102332", "#385060", "#b2c8ce"
ANY, PEAK, GOLD = "#327e88", "#67d7c2", "#ffcb62"


def wrap(lon):
    return (lon + 180) % 360 - 180


def coords(lat, lon):
    return f"{abs(lat):.2f}°{'N' if lat>=0 else 'S'}   {abs(lon):.2f}°{'E' if lon>=0 else 'W'}"


def parallels():
    for row in range(H):
        phi = radians(90 - (row + 0.5) / 2)
        c, s = cos(phi), sin(phi)
        n = R / hypot(c, F * s)
        yield row * W, c, s, n * c, n * F * F * s


ROWS = tuple(parallels())


def direction(t, vector):
    """Equator of date, with longitude relative to Greenwich."""
    v = astro.RotateVector(astro.Rotation_EQJ_EQD(t), vector)
    ra = atan2(v.y, v.x)
    dec = atan2(v.z, hypot(v.x, v.y))
    return ra, dec, wrap(degrees(ra) - 15 * astro.SiderealTime(t))


def lunar_frame(t, mask):
    moon = astro.GeoMoon(t)
    _, dec, lon = direction(t, moon)
    # Approximate parallax, semidiameter and 34 arcminutes of refraction.
    limit = (R - engine._MOON_MEAN_RADIUS_KM) / (
        moon.Length() * astro.KM_PER_AU
    ) - radians(34 / 60)
    for start, c, s, _, _ in ROWS:
        edge = (limit - s * sin(dec)) / (c * cos(dec))
        if edge >= 1:
            continue
        half = 180 if edge <= -1 else 90 - degrees(asin(edge))
        left = round((lon - half + 180) * 2)
        count = round((lon + half + 180) * 2) - left
        x = left % W
        first = min(W - x, count)
        mask[start + x : start + x + first] = b"\1" * first
        if count > first:
            mask[start : start + count - first] = b"\1" * (count - first)
    return degrees(dec), lon


def solar_frame(shadow, mask):
    """Project sea-level observers onto the plane normal to the shadow axis."""
    t = shadow.time
    ra, dec, lon = direction(t, -shadow.dir)
    moon = astro.RotateVector(astro.Rotation_EQJ_EQD(t), -shadow.target)
    cd, sd = cos(dec), sin(dec)
    # East and north components of the Moon in the fundamental plane.
    X = (moon.y * cos(ra) - moon.x * sin(ra)) * astro.KM_PER_AU
    Y = (moon.z * cd - (moon.x * cos(ra) + moon.y * sin(ra)) * sd) * astro.KM_PER_AU
    slope = (engine._SUN_RADIUS_KM + engine._MOON_MEAN_RADIUS_KM) / (
        shadow.dir.Length() * astro.KM_PER_AU
    )
    # The Sun's upper limb can still be visible below the geometric horizon.
    minimum = -sin(radians(0.83))
    base = (lon + 180) * 2 - 0.5
    angles = [radians((i - base) / 2) for i in range(W)]
    grid = [(sin(a), cos(a)) for a in angles]
    for start, c, s, rho, z in ROWS:
        if s * sd + c * cd < minimum or abs(z * cd - Y) > shadow.p + rho * abs(sd):
            continue
        lower = (minimum - s * sd) / (c * cd)
        y0 = z * cd - Y
        dy = rho * sd
        radius = shadow.p - slope * z * sd
        dr = slope * rho * cd

        # Sample longitudes sparsely in the interior, refining both edges.
        def inside(i):
            sn, cs = grid[i % W]
            if cs < lower:
                return False
            x = rho * sn - X
            y = y0 - dy * cs
            p = radius - dr * cs
            return x * x + y * y <= p * p

        previous = inside(-6)
        for i in range(0, W, 6):
            current = inside(i)
            if current != previous:
                for j in range(i - 5, i):
                    if inside(j):
                        mask[start + j % W] = 1
            elif current:
                left = start + (i - 5) % W
                mask[left : left + 5] = b"\1" * 5
            if current:
                mask[start + i] = 1
            previous = current
    # For a partial-only eclipse the axis misses Earth. Project its closest
    # approach onto the limb, instead of reporting a fictitious central path.
    lat = asin(max(-1, min(1, Y * cd / hypot(X, Y)))) if X or Y else 0
    return degrees(lat), wrap(lon + degrees(atan2(X, -sd * Y)))


@lru_cache(16)
def visibility(solar, peak):
    raw = next(e for e in year_events(peak.year, solar) if instant(e.peak) == peak)
    mask = bytearray(W * H)
    track = []
    if solar:
        centre = solar_frame(engine._MoonShadow(raw.peak), mask)
        at_peak = bytes(mask)
        if isfinite(raw.latitude):
            centre = (raw.latitude, raw.longitude)
        for minute in range(-300, 301):
            # One-minute spacing along the central line, two for the penumbra.
            if minute % 2 and not isfinite(raw.latitude):
                continue
            shadow = engine._MoonShadow(raw.peak.AddDays(minute / 1440))
            if shadow.r > R + shadow.p:
                continue
            if shadow.r <= R and isfinite(raw.latitude):
                pos = engine._GeoidIntersect(shadow)
                if isfinite(pos.latitude):
                    track.append((pos.latitude, pos.longitude))
            if minute and not minute % 2:
                solar_frame(shadow, mask)
    else:
        centre = lunar_frame(raw.peak, mask)
        at_peak = bytes(mask)
        for i in range(-16, 17):
            lunar_frame(raw.peak.AddDays(i * raw.sd_penum / (16 * 1440)), mask)
    return raw.kind.name, centre, tuple(track), bytes(mask), at_peak


@lru_cache(1)
def land():
    path = QPainterPath()
    data = json.loads(Path(__file__).with_name("land.json").read_text(encoding="utf-8"))
    for feature in data["features"]:
        for ring in feature["geometry"]["coordinates"]:
            for i, (lon, lat) in enumerate(ring):
                point = QPointF(2 * (180 + lon), 2 * (90 - lat))
                if i:
                    path.lineTo(point)
                else:
                    path.moveTo(point)
            path.closeSubpath()
    return path


def shade(mask, color):
    image = QImage(mask, W, H, W, QImage.Format_Indexed8)
    tint = QColor(color)
    tint.setAlpha(186)
    image.setColorTable([0, tint.rgba()])
    return image.convertToFormat(QImage.Format_ARGB32_Premultiplied)


class World(QWidget):
    def __init__(self, data, place):
        super().__init__()
        _, self.centre, self.track, self.whole, self.peak = data
        self.place = place
        self.shift = round(self.centre[1] / 30) * 60
        self.layers = (shade(self.whole, ANY), shade(self.peak, PEAK))
        self.setMouseTracking(True)
        self.setMinimumSize(420, 210)
        self.frame = QRectF()
        self.status = None

    def point(self, lat, lon):
        return QPointF(((180 + lon) * 2 - self.shift) % W, 2 * (90 - lat))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        scale = min(self.width() / W, self.height() / H)
        self.frame = QRectF(
            (self.width() - W * scale) / 2,
            (self.height() - H * scale) / 2,
            W * scale,
            H * scale,
        )
        p.translate(self.frame.topLeft())
        p.scale(scale, scale)
        bounds = QRectF(0, 0, W, H)
        p.setClipRect(bounds)
        p.fillRect(bounds, QColor(SEA))
        for dx in (-W, 0, W):
            p.save()
            p.translate(dx - self.shift, 0)
            p.fillPath(land(), QColor(LAND))
            for layer in self.layers:
                p.drawImage(0, 0, layer)
            p.strokePath(land(), QPen(QColor(COAST), 0.55))
            p.restore()
        for x in range(0, W, 60):
            p.setPen(QPen(QColor(220, 240, 255, 42), 0.55))
            p.drawLine(x, 0, x, H)
        for y in range(60, H, 60):
            p.setPen(QPen(QColor(220, 240, 255, 85 if y == 180 else 42), 0.65))
            p.drawLine(0, y, W, y)
        path = QPainterPath()
        for i, coords_ in enumerate(self.track):
            pt = self.point(*coords_)
            if i == 0 or abs(path.currentPosition().x() - pt.x()) > W / 2:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
        p.strokePath(path, QPen(QColor("#45351c"), 3))
        p.strokePath(path, QPen(QColor(GOLD), 1.7))
        for location, center in [
            (self.centre, True),
            ((self.place.lat, self.place.lon), False),
        ]:
            pt = self.point(*location)
            p.save()
            p.translate(pt)
            if center:
                p.rotate(45)
            p.setBrush(QColor(GOLD if center else "#f7fbff"))
            p.setPen(QPen(QColor("#101820"), 1.5))
            if center:
                p.drawRect(QRectF(-5, -5, 10, 10))
            else:
                p.drawEllipse(QPointF(), 4, 4)
                p.setPen(QPen(QColor("#fff"), 1.1))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(), 7, 7)
            p.restore()
        p.end()

    def mouseMoveEvent(self, event):
        if not self.frame.contains(event.position()):
            self.status.setText(self.hint)
            return
        pos = event.position() - self.frame.topLeft()
        x = (pos.x() * W / self.frame.width() + self.shift) % W
        y = min(H - 0.001, pos.y() * H / self.frame.height())
        index = int(y) * W + int(x)
        message = (
            "Visible at global maximum"
            if self.peak[index]
            else (
                "Visible during part of the event"
                if self.whole[index]
                else "Outside the visibility area"
            )
        )
        self.status.setText(f"{coords(90-y/2,x/2-180)}    ·    {message}")

    def leaveEvent(self, event):
        self.status.setText(self.hint)


class MapDialog(QDialog):
    def __init__(self, parent, event, place, calendar):
        super().__init__(parent)
        self.setWindowTitle("Eclipse visibility · Pražský orloj")
        self.setStyleSheet(parent.styleSheet())
        data = visibility(event.solar, event.global_peak)
        kind, centre, track, _, _ = data
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(10)
        peak = event.global_peak
        stamp = calendar.label(peak.date()).text()
        title = QLabel(
            f"{kind} {'solar' if event.solar else 'lunar'} eclipse   ·   {stamp}",
            objectName="heading",
        )
        title.setWordWrap(True)
        box.addWidget(title)
        line = QLabel(f"Global maximum   {peak:%H:%M:%S} UTC")
        box.addWidget(line)
        world = World(data, place)
        box.addWidget(world, 1)

        def note(text):
            item = QLabel()
            item.setTextFormat(Qt.PlainText)
            item.setText(text)
            item.setWordWrap(True)
            box.addWidget(item)
            return item

        legend = QLabel(
            f'<span style="color:{ANY}">■</span> Visible during the event &nbsp;&nbsp; <span style="color:{PEAK}">■</span> Visible at global maximum'
            + (
                f' &nbsp;&nbsp; <span style="color:{GOLD}">━</span> Central line'
                if track
                else ""
            )
        )
        legend.setWordWrap(True)
        box.addWidget(legend)
        caption = (
            ("Shadow centre" if track else "Estimated shadow position")
            if event.solar
            else "Moon directly overhead"
        )
        note(f"◆  {caption} at maximum    {coords(*centre)}").setStyleSheet(
            "color:#ffdc95"
        )
        note(
            f"◉  {place.name}    {coords(place.lat,place.lon)}    ·    "
            + (
                f"{event.kind} solar eclipse here"
                if event.visible and event.solar
                else "Visible" if event.visible else "Not visible here"
            )
        )
        world.hint = (
            "Approximate boundaries. Move the pointer over the map to read coordinates."
        )
        world.status = note(world.hint)
        world.status.setObjectName("muted")
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        box.addWidget(close, 0, Qt.AlignRight)
        area = parent.screen().availableGeometry()
        width = min(960, area.width() - 40)
        self.resize(width, min(area.height() - 60, width // 2 + 225))
