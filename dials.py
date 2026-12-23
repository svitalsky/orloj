"""Vector artwork in a 1000-unit square."""

from pathlib import Path
from math import sin, cos, tan, radians, degrees, acos, atan2, pi, sqrt
from dataclasses import dataclass
from datetime import date
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (
    QColor,
    QPen,
    QFont,
    QPainter,
    QPainterPath,
    QPolygonF,
    QRadialGradient,
    QImageReader,
)
from model import LAT, EQ, INNER, OUTER, OFFSET, RADIUS, TILT, distance, index, hour, ra

G = "#edc375"
L = "#fff0ad"
B = "#97612e"
D = "#15151a"
months = "LEDEN ÚNOR BŘEZEN DUBEN KVĚTEN ČERVEN ČERVENEC SRPEN ZÁŘÍ ŘÍJEN LISTOPAD PROSINEC".split()
roman = "XII I II III IV V VI VII VIII IX X XI".split()


def pt(a, r):
    a = radians(a)
    return QPointF(r * sin(a), -r * cos(a))


def radial(r, *colors):
    g = QRadialGradient(0, 0, r)
    for i, c in enumerate(colors):
        g.setColorAt(i / (len(colors) - 1), QColor(c))
    return g


def pen(p, c, w=1):
    p.setPen(QPen(QColor(c), w) if c else Qt.NoPen)


def circle(p, r, fill=None, c=G, w=1, x=0, y=0):
    pen(p, c, w)
    p.setBrush(QColor(fill) if isinstance(fill, str) else fill or Qt.NoBrush)
    p.drawEllipse(QPointF(x, y), r, r)


def line(p, a, b, c=G, w=1):
    pen(p, c, w)
    p.drawLine(a, b)


def poly(p, points, fill, c=None, w=1):
    pen(p, c, w)
    p.setBrush(QColor(fill))
    p.drawPolygon(QPolygonF(points))


def label(p, a, r, s, size, c=G, family="DejaVu Serif", bold=False):
    p.save()
    p.rotate(a)
    f = QFont(family)
    f.setPixelSize(size)
    f.setBold(bold)
    p.setFont(f)
    pen(p, c)
    p.drawText(QRectF(-180, -r - size, 360, 2 * size), Qt.AlignCenter, str(s))
    p.restore()


def frame(p):
    for r, f in [(498, "#100e0e"), (493, B), (488, L), (485, "#653c21"), (478, D)]:
        circle(p, r, f, B, 2)
    for a in range(0, 360, 2):
        v = pt(a, 482)
        circle(p, 2.4, G, None, x=v.x(), y=v.y())


def altitude_circle(h, lat=LAT):
    angle = radians(h)
    k = sin(lat) - sin(angle)
    return EQ * cos(angle) / k, EQ * cos(lat) / k


def inscription(p, word, angle, altitude, length, lat=LAT):
    """Set each capital tangent to its altitude circle, in reading order."""
    k = sin(lat) - sin(radians(altitude))
    flat = abs(k) < 0.001
    radius, center = (1, 0) if flat else altitude_circle(altitude, lat)
    # Anchor the lettering near the equator on unfamiliar latitudes.
    direction = 1 if angle > 0 else -1
    y = -EQ * sin(radians(altitude)) / cos(lat)
    x = direction * sqrt(max(0, EQ**2 - y**2))
    if lat != LAT and not flat:
        angle = degrees(atan2(x / radius, (center - y) / radius))
    font = QFont("DejaVu Serif")
    font.setPixelSize(19)
    font.setBold(True)
    glyphs = []
    for letter in word:
        path = QPainterPath()
        path.addText(QPointF(), font, letter)
        glyphs.append(path)
    tracking = 2.5
    scale = length / (
        sum(g.boundingRect().width() for g in glyphs) + tracking * (len(glyphs) - 1)
    )
    offset = -length / 2
    for glyph in glyphs:
        bounds = glyph.boundingRect()
        width = bounds.width() * scale
        p.save()
        if flat:
            p.translate(x + offset + width / 2, y)
        else:
            p.translate(0, center)
            p.rotate(angle + degrees((offset + width / 2) / radius))
            p.translate(0, -radius)
        p.scale(scale, 1)
        p.translate(-bounds.center())
        p.fillPath(glyph, QColor(L))
        p.restore()
        offset += width + tracking * scale


@dataclass(frozen=True)
class Markings:
    show_babylonian: bool = True
    show_horizon: bool = True
    show_tropics: bool = True
    show_old_czech: bool = True
    show_german: bool = True
    show_earth: bool = True
    show_twilight: bool = True
    show_night: bool = True


def backdrop(p, lat=LAT, twilight_bands=False, markings=Markings()):
    frame(p)
    # Extend the same projected sky under any hidden scales.
    edge = (
        477 if not markings.show_old_czech else (361 if markings.show_german else 422)
    )
    sky = radial(edge, "#92cdd0", "#4597ae", "#135274")
    circle(p, edge, sky, G, 3)
    p.save()
    clip = QPainterPath()
    clip.addEllipse(QPointF(), edge - 1, edge - 1)
    p.setClipPath(clip)
    if markings.show_horizon or markings.show_twilight or markings.show_night:
        # Nested altitude regions. Keep gold outlines only at daylight and night.
        bands = (
            (
                (0, "#cb633a"),  # civil
                (-6, "#a33c36"),  # nautical
                (-12, "#66283b"),  # astronomical
            )
            if twilight_bands
            else ((0, "#b65131"),)
        )
        below = QColor("#354c46") if markings.show_horizon else sky
        regions = (
            [(h, QColor(col)) for h, col in bands] if markings.show_twilight else []
        )
        if markings.show_horizon and not markings.show_twilight:
            regions.append((0, below))
        # End twilight at -18° even when the night layer is switched off.
        if markings.show_night or markings.show_twilight:
            regions.append((-18, QColor("#121822") if markings.show_night else below))
        for h, fill in regions:
            outline = (
                markings.show_night if h == -18 else h == 0 and markings.show_horizon
            )
            # A negative denominator puts the lower sky outside the circle.
            # At zero the projected boundary is a straight line.
            k = sin(lat) - sin(radians(h))
            if abs(k) < 0.001:
                y = -EQ * tan(radians(h))
                p.fillRect(QRectF(-edge, y, 2 * edge, 2 * edge), fill)
                if outline:
                    line(p, QPointF(-edge, y), QPointF(edge, y), G, 2)
            else:
                radius, center = altitude_circle(h, lat)
                region = QPainterPath()
                if k < 0:
                    region.addRect(QRectF(-500, -500, 1000, 1000))
                region.addEllipse(QPointF(0, center), abs(radius), abs(radius))
                if outline:
                    pen(p, G, 2)
                else:
                    p.setPen(Qt.NoPen)
                p.setBrush(fill)
                p.drawPath(region)
    if markings.show_babylonian:
        # Beyond the polar circles only a band of declinations has two crossings.
        span = min(TILT, pi / 2 - abs(lat))
        for i in range(13 if span > 0.005 else 0):
            # The first and last boundaries coincide with the horizon.
            if markings.show_horizon or 0 < i < 12:
                path = QPainterPath()
                for j in range(101):
                    dec = (j / 50 - 1) * span
                    half = degrees(acos(max(-1, min(1, -tan(lat) * tan(dec)))))
                    v = pt((i / 6 - 1) * half, EQ * tan(pi / 4 + dec / 2))
                    if j:
                        path.lineTo(v)
                    else:
                        path.moveTo(v)
                p.setBrush(Qt.NoBrush)
                pen(p, L, 1.6)
                p.drawPath(path)
            if i < 12 and span > radians(7):
                dec = span * 0.85
                half = degrees(acos(max(-1, min(1, -tan(lat) * tan(dec)))))
                if lat == LAT:
                    half = 112
                label(
                    p,
                    ((i + 0.5) / 6 - 1) * half,
                    325 if lat == LAT else EQ * tan(pi / 4 + dec / 2),
                    i + 1,
                    25 if lat < 0 else 28,
                    L,
                )
    if markings.show_tropics:
        for r in (INNER, EQ, OUTER):
            circle(p, r, None, L, 3)
    # Sunrise and sunset lie just above the horizon. Dawn and dusk
    # follow a lower altitude inside the twilight band.
    if markings.show_twilight and abs(lat) < radians(65):
        inscription(p, "ORTVS", -56, 4, 95, lat)
        inscription(p, "OCCASVS", 55.7, 4, 104, lat)
        inscription(p, "AVRORA", -86, -8, 123, lat)
        inscription(p, "CREPVSCVLVM", 86, -8, 178, lat)
    if markings.show_earth:
        circle(p, 83, radial(83, "#488492", "#183443"), G, 3)
        for w in [28, 56, 78]:
            pen(p, G, 1)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(), w, 81)
            p.drawEllipse(QPointF(), 81, w)
    p.restore()
    if markings.show_german:
        circle(p, 391.5, None, "#1b3140", 61)
        circle(p, 422, None, G, 4)
        circle(p, 361, None, G, 3)
        for i in range(24):
            label(p, i * 15, 391, roman[i % 12], 36, L)
            a = i * 15 + 7.5
            poly(p, [pt(a, 375), pt(a + 0.6, 391), pt(a, 407), pt(a - 0.6, 391)], G)


def zodiac_point(longitude, radius, offset=OFFSET):
    """Intersect a ray from the dial pivot with a rim of the offset zodiac."""
    a = -ra(longitude)
    projection = -offset * sin(radians(a))
    along = projection + sqrt(radius**2 - offset**2 + projection**2)
    return pt(a, along)


def zodiac(p, offset=OFFSET, *, signs=True, outer=True, star=True):
    # The sign band and the graduated rim share a boundary.
    inner = RADIUS - (52 if signs else 5)
    edge = RADIUS + (3 if outer else -5)
    if signs or outer:
        p.save()
        p.translate(-offset, 0)
        mid = (inner + edge) / 2
        circle(p, mid, None, "#302219", edge - inner + 6)
        circle(p, mid, None, "#162334", edge - inner)
        for r in sorted({inner, RADIUS - 5, edge}):
            circle(p, r, None, L, 2)
        p.restore()
        if signs:
            for lon in (0, 90):
                start = zodiac_point(lon, edge, offset)
                end = zodiac_point(lon + 180, edge, offset)
                line(p, start, end, "#392818", 6)
                line(p, start, end, G, 4)
        for lon in range(0, 360, 5 if outer else 30):
            if signs and lon % 90 == 0:
                continue
            tick = inner if lon % 30 == 0 else RADIUS - 5
            line(
                p,
                zodiac_point(lon, tick, offset),
                zodiac_point(lon, edge, offset),
                G,
                2,
            )
    if signs:
        for i, s in enumerate("♈♉♊♋♌♍♎♏♐♑♒♓"):
            p.save()
            v = zodiac_point(i * 30 + 15, RADIUS - 29, offset)
            p.translate(v)
            p.rotate(degrees(atan2(v.x() + offset, -v.y())))
            f = QFont("DejaVu Sans")
            f.setPixelSize(36)
            shape = QPainterPath()
            shape.addText(QPointF(), f, s + "\ufe0e")
            p.translate(-shape.boundingRect().center())
            p.fillPath(shape, QColor(L))
            p.restore()
    if star:
        start = zodiac_point(0, edge, offset) if signs else QPointF()
        line(p, start, pt(0, 354), G, 4)
        p.translate(pt(0, 351))
        poly(p, [pt(i * 22.5, 23 if i % 2 == 0 else 7) for i in range(16)], L, B, 1)


# Hand-drawn forms after the Prague čtyřiadvacetník.
# Coordinates in a 40-unit em, with the origin on the top edge.
_GLYPHS = (
    (
        24,
        "M 12 0 C -4 12 -4 26 12 40 C 28 26 28 12 12 0 Z "
        "M 10 5 C 18 12 21 24 14 35 C 6 28 3 16 10 5 Z",
    ),
    (10, "M 0 0 L 10 0 L 8 5 L 8 35 L 10 40 L 0 40 L 2 35 L 2 5 Z"),
    (20, "M 2 5 L 6 0 L 19 9 L 7 25 L 18 33 L 14 40 L 0 29 L 13 11 Z"),
    (20, "M 2 5 L 6 0 L 18 9 L 8 19 L 19 24 L 6 40 L 3 38 L 12 27 L 0 22 L 12 11 Z"),
    (
        27,
        "M 13 0 C -1 9 -1 18 10 29 L 0 38 L 3 40 L 13 32 L 23 40 L 27 35 "
        "L 16 28 C 26 16 24 8 13 0 Z M 12 5 C 20 11 20 18 14 26 C 7 18 6 11 12 5 Z",
    ),
    (
        21,
        "M 10 0 L 18 0 L 10 15 C 24 20 23 32 14 40 L 5 40 L 5 37 "
        "C 17 35 17 22 2 17 Z",
    ),
    (
        25,
        "M 23 0 C -3 5 -6 28 11 40 C 21 34 27 21 18 10 L 7 15 "
        "C 10 9 16 5 24 3 Z M 7 18 L 14 15 C 20 23 17 31 12 36 C 7 31 5 25 7 18 Z",
    ),
    (
        27,
        "M 17 0 C -1 9 -4 26 6 40 L 17 32 L 19 40 L 27 40 L 24 35 Z "
        "M 14 6 L 17 28 L 9 34 C 4 25 6 14 14 6 Z",
    ),
    (
        24,
        "M 12 0 C -1 4 -2 13 8 20 C -4 27 1 36 12 40 C 26 36 26 25 16 19 "
        "C 27 12 23 4 12 0 Z M 10 3 C 18 5 22 12 13 17 C 5 13 4 7 10 3 Z "
        "M 10 22 C 21 28 20 33 14 37 C 5 34 2 27 10 22 Z",
    ),
    (
        25,
        "M 12 0 C -2 12 -2 23 7 33 L 17 28 C 14 33 9 36 2 38 L 2 40 "
        "C 23 38 32 16 12 0 Z M 11 5 C 18 11 20 17 18 24 L 10 28 C 4 20 5 12 11 5 Z",
    ),
)


def make_glyph(spec):
    path = QPainterPath()
    words = iter(spec.split())
    for op in words:
        if op == "Z":
            path.closeSubpath()
        elif op == "C":
            path.cubicTo(*(float(next(words)) for _ in range(6)))
        else:
            draw = path.moveTo if op == "M" else path.lineTo
            draw(float(next(words)), float(next(words)))
    return path


GOTHIC = [(width, make_glyph(spec)) for width, spec in _GLYPHS]


def gothic_label(p, angle, value):
    digits = [GOTHIC[int(ch)] for ch in str(value)]
    width = sum(w for w, _ in digits) + 2 * (len(digits) - 1)
    p.save()
    p.rotate(angle)
    p.translate(-width / 2, -469)
    for w, path in digits:
        p.fillPath(path, QColor(G))
        p.translate(w + 2, 0)
    p.restore()


# Radii in dial units, deliberately compressed so Mercury remains visible.
PLANET_STYLE = {
    "Mercury": (9, "#a9a59f", -10),
    "Venus": (12, "#f5dfb3", -22),
    "Mars": (10, "#de5937", 18),
    "Jupiter": (19, "#ffc586", 8),
    "Saturn": (16, "#edc562", -24),
    "Uranus": (14, "#62e1e9", 72),
    "Neptune": (13.5, "#337aea", -16),
}


def planet_disc(p, name):
    """Paint a patterned globe in local coordinates, with a split Saturn ring."""
    radius, colour, tilt = PLANET_STYLE[name]
    p.save()
    p.rotate(tilt)
    p.scale(radius, radius)

    def rings(front):
        p.save()
        p.setBrush(Qt.NoBrush)
        if front:
            p.setClipRect(QRectF(-2, 0, 4, 1), Qt.IntersectClip)
        rect = QRectF(-1.72, -0.46, 3.44, 0.92)
        for shade, width in (("#211923", 0.43), ("#f1d997", 0.29), ("#90662e", 0.08)):
            pen(p, shade, width)
            p.drawEllipse(rect)
        p.restore()

    if name == "Saturn":
        rings(False)
    circle(p, 1, colour, "#161220", 0.22)
    p.save()
    clip = QPainterPath()
    clip.addEllipse(QPointF(), 1, 1)
    p.setClipPath(clip, Qt.IntersectClip)
    p.fillPath(clip, QColor(colour))

    def band(y, width, shade):
        path = QPainterPath(QPointF(-1.1, y - 0.09))
        path.quadTo(0, y + 0.1, 1.1, y - 0.09)
        pen(p, shade, width)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

    if name == "Mercury":
        for x, y, r in (
            (-0.37, -0.36, 0.22),
            (0.32, 0.3, 0.29),
            (0.47, -0.48, 0.12),
            (-0.48, 0.52, 0.14),
        ):
            circle(p, r, "#726e6c", "#d4cfc5", 0.06, x, y)
    elif name == "Venus":
        for y in (-0.55, -0.12, 0.39):
            band(y, 0.18, "#d5ad78")
            band(y + 0.16, 0.11, "#fff4d0")
    elif name == "Mars":
        poly(
            p,
            [
                QPointF(x, y)
                for x, y in (
                    (-1, -0.28),
                    (-0.25, 0.12),
                    (0.06, -0.23),
                    (0.68, 0.26),
                    (0.31, 0.57),
                    (-0.5, 0.38),
                )
            ],
            "#9c3829",
        )
        band(-0.93, 0.26, "#ffe2c6")
    elif name == "Jupiter":
        for y in (-0.74, -0.34, 0.22, 0.67):
            band(y, 0.18, "#b55b29")
            band(y + 0.16, 0.1, "#ffe5b6")
        pen(p, "#ffdaa0", 0.07)
        p.setBrush(QColor("#b63d1d"))
        p.drawEllipse(QPointF(0.33, 0.27), 0.27, 0.15)
    elif name == "Saturn":
        band(-0.28, 0.24, "#fce293")
        band(0.12, 0.16, "#cf933e")
    elif name == "Uranus":
        band(-0.42, 0.24, "#a3f6f7")
        band(0.21, 0.13, "#36becb")
    elif name == "Neptune":
        band(-0.45, 0.12, "#81b8fb")
        band(0.28, 0.3, "#224bb1")
        circle(p, 0.14, "#182e80", None, x=-0.32, y=0.25)
    light = QRadialGradient(-0.33, -0.44, 1.5)
    light.setColorAt(0, QColor(255, 255, 255, 115))
    light.setColorAt(0.49, QColor(255, 255, 255, 0))
    light.setColorAt(1, QColor(5, 9, 30, 155))
    p.fillPath(clip, light)
    p.restore()
    circle(p, 1, None, "#ffebbe", 0.075)
    if name == "Saturn":
        rings(True)
    p.restore()


@dataclass(frozen=True)
class Layers:
    sun: bool = True
    moon: bool = True
    hand: bool = True
    zodiac: bool = True
    small_sun: bool = False
    show_star: bool = True
    show_outer_zodiac: bool = True


def planet_positions(s, layers=Layers()):
    """Keep longitudes fixed, preferring small radial shifts at conjunctions."""
    occupied = [
        (pt(a, distance(a - s.zodiac, s.offset)), size)
        for a, size, visible in (
            (s.sun, 13 if layers.small_sun else 36, layers.sun),
            (s.moon, 30, layers.moon),
        )
        if visible
    ]
    if layers.hand:
        occupied.append((pt(s.hand + 180, 357), 17))
    for name, lon in sorted(s.planets, key=lambda item: -PLANET_STYLE[item[0]][0]):
        angle = -ra(lon)
        r = distance(angle, s.offset)
        anchor = pt(s.zodiac + angle, r)
        size = 29 if name == "Saturn" else PLANET_STYLE[name][0]

        def candidates():
            yield anchor
            for shift in range(2, 360, 2):
                for radius in (r + shift, r - shift):
                    if 24 + size < radius < 384 - size:
                        yield pt(s.zodiac + angle, radius)

        pos = next(
            (
                v
                for v in candidates()
                if all(
                    (v.x() - other.x()) ** 2 + (v.y() - other.y()) ** 2
                    >= (size + pad + 3) ** 2
                    for other, pad in occupied
                )
            ),
            anchor,
        )
        occupied.append((pos, size))
        yield name, anchor, pos


def draw_planets(p, s, layers):
    markers = list(planet_positions(s, layers))
    for _, anchor, pos in markers:
        if anchor != pos:
            line(p, anchor, pos, D, 3)
            line(p, anchor, pos, L, 1.4)
            circle(p, 2.4, L, D, 0.9, anchor.x(), anchor.y())
    for name, _, pos in markers:
        p.save()
        p.translate(pos)
        planet_disc(p, name)
        p.restore()


def draw_analemma(p, positions):
    points = QPolygonF([pt(angle, radius) for angle, radius in positions])
    path = QPainterPath()
    path.addPolygon(points)
    path.closeSubpath()
    p.save()
    p.setBrush(Qt.NoBrush)
    for colour, width in (("#14202c", 6), ("#fff2a1", 3)):
        p.setPen(QPen(QColor(colour), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
    p.restore()


def arms(p, s, gothic=False, layers=Layers(), trajectory=(), markings=Markings()):
    p.save()
    if markings.show_old_czech and s.setting is not None:
        p.rotate((hour(s.setting) - 12) * 15)
        for i in range(24):
            if gothic:
                gothic_label(p, i * 15, i or 24)
            else:
                label(p, i * 15, 449, i or 24, 39, G, "DejaVu Serif", True)
            a = i * 15 + 7.5
            poly(p, [pt(a, 439), pt(a + 0.6, 449), pt(a, 459), pt(a - 0.6, 449)], L)
    p.restore()
    if layers.zodiac or layers.show_star or layers.show_outer_zodiac:
        p.save()
        p.rotate(s.zodiac)
        zodiac(
            p,
            s.offset,
            signs=layers.zodiac,
            outer=layers.show_outer_zodiac,
            star=layers.show_star,
        )
        p.restore()
    if layers.hand:
        draw_hand(p, s, counterarm=markings.show_german)
    small_sun = layers.small_sun or bool(trajectory)
    if layers.sun and not small_sun:
        draw_sun(p, s)
    if layers.moon:
        draw_moon(p, s)
    if layers.zodiac and s.planets:
        draw_planets(p, s, layers)
    if trajectory:
        draw_analemma(p, trajectory)
    if layers.sun and small_sun:
        p.save()
        p.translate(pt(s.sun, distance(s.sun - s.zodiac, s.offset)))
        circle(p, 11, "#ffed99", D, 3)
        circle(p, 8, radial(8, L, "#ffbf27", "#c45d0a"), None)
        p.restore()
    if layers.hand and markings.show_german:
        draw_hour_index(p, s)
    if layers.hand or layers.moon or layers.show_star or layers.zodiac:
        circle(p, 19, B, L, 3)
        circle(p, 11, L, G, 2)


def draw_hand(p, s, *, counterarm=True):
    p.save()
    p.rotate(s.hand)
    # The opposite Roman scale repeats the same hour. Stop the T just
    # inside it and keep the counterarm distinct from the golden hand.
    if counterarm:
        for colour, width in ((D, 10), ("#ac8045", 5)):
            line(p, QPointF(), QPointF(0, 363), colour, width)
    for c, w in [(D, 13), (G, 8), (L, 2)]:
        line(p, QPointF(), pt(0, 420), c, w)
    hand = [
        (-9, 402),
        (-11, 418),
        (-22, 435),
        (-20, 441),
        (-10, 433),
        (-7, 466),
        (-3, 470),
        (1, 466),
        (2, 445),
        (12, 445),
        (18, 438),
        (13, 416),
        (9, 402),
    ]
    poly(p, [QPointF(x, -y) for x, y in hand], G, "#452818", 3)
    for y in (427, 433, 439):
        line(p, QPointF(5, -y), QPointF(14, -y), B, 2)
    p.restore()


def draw_sun(p, s):
    p.save()
    p.translate(pt(s.sun, distance(s.sun - s.zodiac, s.offset)))
    for i in range(16):
        a = i * 22.5
        poly(
            p,
            [pt(a - 9, 24), pt(a, 54 if i % 2 else 62), pt(a + 9, 24)],
            G,
            "#68431e",
            1.6,
        )
    circle(p, 31, radial(31, L, "#ffcb49", "#c17b19"), L, 2)
    p.restore()


def draw_moon(p, s):
    v = pt(s.moon, distance(s.moon - s.zodiac, s.offset))
    line(p, QPointF(), v, D, 9)
    line(p, QPointF(), v, G, 4)
    p.save()
    p.translate(v)
    circle(p, 28, "#171922", G, 3)
    side = 1 if s.phase < 180 else -1
    edge = [
        QPointF(26 * side * sin(i * pi / 80), 26 * cos(i * pi / 80)) for i in range(81)
    ]
    poly(
        p,
        edge + [QPointF(v.x() * cos(radians(s.phase)), v.y()) for v in reversed(edge)],
        "#f5efda",
    )
    p.restore()


def draw_hour_index(p, s):
    # Keep the index legible even when the Moon crosses behind it.
    p.save()
    p.rotate(s.hand)
    line(p, QPointF(0, 346), QPointF(0, 364), D, 10)
    line(p, QPointF(0, 346), QPointF(0, 364), G, 5)
    line(p, QPointF(-17, 364), QPointF(17, 364), D, 12)
    line(p, QPointF(-17, 364), QPointF(17, 364), G, 7)
    poly(p, [QPointF(-5, 365), QPointF(0, 373), QPointF(5, 365)], L, D, 1)
    p.restore()


def photo():
    reader = QImageReader(str(Path(__file__).with_name("manes.jpg")))
    reader.setAutoTransform(True)
    return reader.read()


def painting(p, img, r):
    p.save()
    clip = QPainterPath()
    clip.addEllipse(QPointF(), r, r)
    p.setClipPath(clip)
    p.drawImage(QRectF(-399 * 1.14, -508 * 1.14, 800 * 1.14, 800 * 1.14 * 4 / 3), img)
    p.restore()
    circle(p, r, None, G, 4)


def calendar(p, img):
    circle(p, 473, "#ecd4a0", G, 4)
    painting(p, img, 401)
    for m, name in enumerate(months, 1):
        first = index(date(2001, m, 1))
        stop = index(date(2001, m + 1, 1)) if m != 12 else 365
        step = -360 / 365
        for j in range(first, stop):
            a = step * (j - 0.5)
            day = j - first + 1
            line(
                p,
                pt(a, 402 if j == first else 437),
                pt(a, 446 if j == first else 449 if day % 5 == 0 else 444),
                B,
                1.5,
            )
            if day % 5 == 0:
                label(p, j * step, 458, day, 17, "#57251c", bold=True)
        for k, ch in enumerate(name):
            label(
                p,
                step * (first + stop - 1) / 2 + (k - (len(name) - 1) / 2) * 2.65,
                420,
                ch,
                20,
                "#57251c",
                bold=True,
            )
    circle(p, 437, None, B, 2)


def pointer(p, img):
    painting(p, img, 132)
    poly(
        p, [QPointF(-5, -477), QPointF(5, -477), QPointF(0, -462.5)], "#57252a", G, 0.8
    )
