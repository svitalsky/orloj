"""Vector artwork in a 1000-unit square."""

from pathlib import Path
from math import sin, cos, tan, radians, degrees, acos, atan2, pi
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


def backdrop(p):
    frame(p)
    circle(p, 422, "#1b3140", G, 4)
    for i in range(24):
        label(p, i * 15, 391, roman[i % 12], 36, L)
        a = i * 15 + 7.5
        poly(p, [pt(a, 375), pt(a + 0.6, 391), pt(a, 407), pt(a - 0.6, 391)], G)
    circle(p, 361, radial(361, "#92cdd0", "#4597ae", "#135274"), G, 3)
    p.save()
    clip = QPainterPath()
    clip.addEllipse(QPointF(), 360, 360)
    p.setClipPath(clip)
    # Stereographic altitude circles at the horizon and astronomical dusk.
    for h, col in [(0, "#b65131"), (-18, "#121822")]:
        k = sin(LAT) - sin(radians(h))
        circle(p, EQ * cos(radians(h)) / k, col, G, 2, y=EQ * cos(LAT) / k)
    for i in range(13):
        path = QPainterPath()
        for j in range(101):
            dec = (j / 50 - 1) * TILT
            half = degrees(acos(-tan(LAT) * tan(dec)))
            v = pt((i / 6 - 1) * half, EQ * tan(pi / 4 + dec / 2))
            if j:
                path.lineTo(v)
            else:
                path.moveTo(v)
        p.setBrush(Qt.NoBrush)
        pen(p, L, 1.6)
        p.drawPath(path)
        if i < 12:
            label(p, ((i + 0.5) / 6 - 1) * 113, 322, i + 1, 28, L)
    for r in (INNER, EQ, OUTER):
        circle(p, r, None, L, 3)
    for a in range(0, 360, 15):
        line(p, pt(a, 65), pt(a, INNER), G, 1)
    for a, s in [
        (-85, "ORTVS"),
        (85, "OCCASVS"),
        (-123, "AVRORA"),
        (123, "CREPVSCVLVM"),
    ]:
        label(p, a, 185 if abs(a) < 100 else 274, s, 14, L)
    circle(p, 83, radial(83, "#488492", "#183443"), G, 3)
    for w in [28, 56, 78]:
        pen(p, G, 1)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(), w, 81)
        p.drawEllipse(QPointF(), 81, w)
    p.restore()


def zodiac(p):
    # Equinox is at 12 o'clock in this local frame.
    p.save()
    p.translate(-OFFSET, 0)
    circle(p, RADIUS - 26, None, "#302219", 61)
    circle(p, RADIUS - 26, None, "#162334", 55)
    for r in (RADIUS + 3, RADIUS - 5, RADIUS - 52):
        circle(p, r, None, L, 2)

    def angle(lon):
        a = -ra(lon)
        v = pt(a, distance(a))
        return degrees(atan2(v.x() + OFFSET, -v.y()))

    for i in range(72):
        a = angle(i * 5)
        line(p, pt(a, RADIUS + 3), pt(a, RADIUS - (52 if i % 6 == 0 else 5)), G, 2)
    for i, s in enumerate("♈♉♊♋♌♍♎♏♐♑♒♓"):
        p.save()
        p.rotate(angle(i * 30 + 15))
        f = QFont("DejaVu Sans")
        f.setPixelSize(36)
        shape = QPainterPath()
        shape.addText(QPointF(), f, s + "\ufe0e")
        p.translate(QPointF(0, 29 - RADIUS) - shape.boundingRect().center())
        p.fillPath(shape, QColor(L))
        p.restore()
    p.restore()
    line(p, pt(0, EQ), pt(0, 354), G, 4)
    p.translate(pt(0, 351))
    poly(p, [pt(i * 22.5, 23 if i % 2 == 0 else 7) for i in range(16)], L, B, 1)


def arms(p, s):
    p.save()
    p.rotate((hour(s.setting) - 12) * 15)
    for i in range(24):
        label(p, i * 15, 449, i or 24, 39, G, "DejaVu Serif", True)
        a = i * 15 + 7.5
        poly(p, [pt(a, 439), pt(a + 0.6, 449), pt(a, 459), pt(a - 0.6, 449)], L)
    p.restore()
    p.save()
    p.rotate(s.zodiac)
    zodiac(p)
    p.restore()
    p.save()
    p.rotate(s.hand)
    for c, w in [(D, 13), (G, 8), (L, 2)]:
        line(p, pt(0, -95), pt(0, 420), c, w)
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
    p.save()
    p.translate(pt(s.sun, distance(s.sun - s.zodiac)))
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
    v = pt(s.moon, distance(s.moon - s.zodiac))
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
    circle(p, 19, B, L, 3)
    circle(p, 11, L, G, 2)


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
    poly(p, [QPointF(-18, -494), QPointF(18, -494), QPointF(0, -442)], "#a72522", L, 3)
