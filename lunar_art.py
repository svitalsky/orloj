"""Shared near-side image for Moon info and lunar eclipses."""

from pathlib import Path
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from functools import lru_cache


@lru_cache(maxsize=4)
def texture(diameter):
    # NASA/Goddard Space Flight Center/Arizona State University, Lunar Near Side.
    image = QImage(str(Path(__file__).with_name("moon.png")))
    return image.scaledToWidth(diameter, Qt.SmoothTransformation)


def draw_moon(painter, radius):
    """The caller clips the disc to the visible portion of the Moon."""
    painter.save()
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    diameter = radius * 2
    image = texture(round(diameter * painter.device().devicePixelRatioF()))
    painter.drawImage(QRectF(-radius, -radius, diameter, diameter), image)
    painter.restore()
