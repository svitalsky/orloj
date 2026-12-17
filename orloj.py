#!/usr/bin/env python3
"""Pražský orloj, a desktop model."""

import sys
import time
from datetime import datetime, timedelta
from PySide6.QtCore import Qt, QTimer, QSettings, QRectF
from PySide6.QtGui import QPainter, QImage, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
)
from model import state, index, CET, PRAGUE
import dials
from saints import entry
from desktop import Ornament


def layer(n, draw, *args):
    image = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    with QPainter(image) as p:
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.translate(n / 2, n / 2)
        p.scale(n / 1000, n / 1000)
        draw(p, *args)
    return image


class Face(QWidget):
    orientation = 0
    gothic = False
    mode = 0

    def __init__(self):
        super().__init__()
        self.setStyleSheet("background:transparent")
        self.img = dials.photo()
        if self.img.isNull():
            raise RuntimeError("Cannot load manes.jpg beside orloj.py")
        self.base = layer(2000, dials.backdrop)
        self.plate = layer(2400, dials.calendar, self.img)
        self.cache = {}
        self.s = state(datetime.now(CET))

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            across = self.orientation == 1 or (not self.orientation and w >= h)
            n = (
                min(w / (2 if across else 1), h / (1 if across else 2))
                if not self.mode
                else min(w, h)
            )
            side = max(1, round(n * self.devicePixelRatioF()))
            if side not in self.cache:
                self.cache = {
                    side: [
                        img.scaled(
                            side, side, Qt.IgnoreAspectRatio, Qt.SmoothTransformation
                        )
                        for img in (self.base, self.plate)
                    ]
                }
            for i in range(2):
                if self.mode and self.mode != i + 1:
                    continue
                p.save()
                off = 0 if self.mode else (i - 0.5) * n
                p.translate(
                    w / 2 + (off if across else 0), h / 2 + (0 if across else off)
                )
                p.scale(n / 1010, n / 1010)
                box = QRectF(-500, -500, 1000, 1000)
                if i == 0:
                    p.drawImage(box, self.cache[side][0])
                    dials.arms(p, self.s, self.gothic)
                else:
                    dials.frame(p)
                    p.save()
                    p.rotate(index(self.s.time.date()) * 360 / 365)
                    p.drawImage(box, self.cache[side][1])
                    p.restore()
                    dials.pointer(p, self.img)
                p.restore()


class Clock(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pražský orloj")
        self.ornament = None
        self.settings = QSettings("Orloj", "Praha")
        self.setStyleSheet("""
        QWidget {background:#101820;color:#efdbb6;font:14px 'DejaVu Sans'}
        QLabel#time {font:bold 19px 'DejaVu Serif';color:#ffdc95}
        QPushButton,QComboBox,QDateTimeEdit {border:1px solid #536069;
          background:#20303b;padding:6px;border-radius:4px}
        QPushButton:hover,QComboBox:hover {background:#384956}
        QPushButton:checked {background:#874632}
        """)
        layout = QVBoxLayout(self)
        self.head = QLabel(objectName="time")
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.head.setWordWrap(True)
        self.face = Face()
        for item in (self.head, self.face, self.info):
            layout.addWidget(item, 1 if item == self.face else 0)
            if item != self.face:
                item.setAlignment(Qt.AlignCenter)
        self.bar = QWidget()
        rows = QVBoxLayout(self.bar)
        rows.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        rows.addLayout(row)
        row.setContentsMargins(0, 4, 0, 0)
        layout.addWidget(self.bar)
        row.addStretch()

        def button(name, fn, tip):
            b = QPushButton(name)
            b.clicked.connect(fn)
            b.setToolTip(tip)
            row.addWidget(b)
            return b

        def combo(values):
            c = QComboBox()
            c.addItems(values)
            row.addWidget(c)
            return c

        button("Now", self.live, "Return to live time (N)")
        button("Date…", self.choose, "Set a date in fixed CET (D)")
        button("−1 d", lambda: self.step(-1), "Previous day (Left)")
        button("+1 d", lambda: self.step(1), "Next day (Right)")
        button("Desktop", self.toggle_desktop, "Desktop ornament (O)")
        self.arrangement = combo(["Auto", "Horizontal", "Vertical"])
        self.arrangement.setToolTip("Dial arrangement (A)")
        self.arrangement.setCurrentIndex(self.settings.value("layout", 0, type=int))
        row.addStretch()
        row = QHBoxLayout()
        rows.addLayout(row)
        row.addStretch()
        self.rate = combo(
            ["Live", "Paused", "× 1", "× 60", "× 3 600", "Day / s", "Year / min"]
        )
        self.model = combo(["Sky", "Gears"])
        self.view = combo(["Both dials", "Astrolabe", "Calendar"])
        self.view.setCurrentIndex(self.settings.value("view", 0, type=int))
        self.numerals = combo(["Arabic", "Gothic"])
        self.numerals.setToolTip("Outer hour ring numerals (G)")
        self.numerals.setCurrentIndex(
            int(self.settings.value("gothic", False, type=bool))
        )
        self.numerals.currentIndexChanged.connect(self.change_numerals)
        row.addStretch()
        self.anchor = datetime.now(CET)
        self.start = time.monotonic()
        self.speed = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.rate.currentIndexChanged.connect(self.change)
        self.view.currentIndexChanged.connect(self.layout_changed)
        self.arrangement.currentIndexChanged.connect(self.layout_changed)
        self.model.currentIndexChanged.connect(self.refresh)
        for key, fn in [
            ("N", self.live),
            ("Space", self.pause),
            ("D", self.choose),
            ("Right", lambda: self.step(1)),
            ("Left", lambda: self.step(-1)),
            ("F11", self.full),
            ("T", self.toggle_text),
            ("G", self.cycle_gothic),
            ("O", self.toggle_desktop),
            ("A", self.cycle_layout),
            ("Escape", self.normal),
            ("Q", self.close),
            ("V", self.cycle_view),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)
        self.resize(1120, 720)
        if self.settings.contains("geometry"):
            self.restoreGeometry(self.settings.value("geometry"))
        self.change(0)

    def cycle_layout(self):
        self.arrangement.setCurrentIndex((self.arrangement.currentIndex() + 1) % 3)

    def cycle_view(self):
        self.view.setCurrentIndex((self.view.currentIndex() + 1) % 3)

    def cycle_gothic(self):
        self.numerals.setCurrentIndex(1 - self.numerals.currentIndex())

    def across(self, width, height):
        return self.arrangement.currentIndex() == 1 or (
            self.arrangement.currentIndex() == 0 and width >= height
        )

    def layout_changed(self):
        self.settings.setValue("layout", self.arrangement.currentIndex())
        self.settings.setValue("view", self.view.currentIndex())
        self.face.orientation = self.arrangement.currentIndex()
        self.face.mode = self.view.currentIndex()
        if self.ornament:
            self.ornament.fit()
        self.face.update()

    def toggle_desktop(self):
        if self.ornament:
            host = self.ornament
            host.save()
            self.ornament = None
            self.layout().insertWidget(1, self.face, 1)
            self.face.setAttribute(Qt.WA_TransparentForMouseEvents, False)
            self.face.show()
            self.show()
            host.hide()
            host.deleteLater()
            self.activateWindow()
        else:
            if self.isFullScreen():
                self.normal()
            self.settings.setValue("geometry", self.saveGeometry())
            self.ornament = Ornament(self)
            self.ornament.attach()
            self.hide()
        self.settings.setValue("desktop/active", self.ornament is not None)

    def now(self):
        if self.speed is None:
            return datetime.now(CET)
        return self.anchor + timedelta(
            seconds=(time.monotonic() - self.start) * self.speed
        )

    def change(self, i):
        if i == 1:
            self.previous = [None, 0, 1, 60, 3600, 86400, 525600].index(self.speed)
        self.anchor = self.now()
        self.start = time.monotonic()
        self.speed = [None, 0, 1, 60, 3600, 86400, 525600][i]
        self.timer.start(1000 if i < 3 else 50)
        self.refresh()

    def freeze(self, t):
        self.rate.setCurrentIndex(1)
        self.anchor = t
        self.refresh()

    def step(self, d):
        self.freeze(self.now() + timedelta(days=d))

    def pause(self):
        if self.speed == 0:
            self.rate.setCurrentIndex(self.previous or 2)
        else:
            self.rate.setCurrentIndex(1)

    previous = 0

    def live(self):
        self.rate.setCurrentIndex(0)
        self.refresh()

    def choose(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Date and time · CET (UTC+1)")
        layout = QVBoxLayout(dialog)
        t = self.now()
        edit = QDateTimeEdit()
        from PySide6.QtCore import QTimeZone

        edit.setTimeZone(QTimeZone.utc())
        from PySide6.QtCore import QDateTime, QDate, QTime

        edit.setDisplayFormat("dd.MM.yyyy   HH:mm:ss")
        edit.setDateRange(QDate(1800, 1, 1), QDate(2199, 12, 31))
        edit.setDateTime(
            QDateTime(
                QDate(t.year, t.month, t.day),
                QTime(t.hour, t.minute, t.second),
                QTimeZone.utc(),
            )
        )
        edit.setCalendarPopup(True)
        layout.addWidget(edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            self.freeze(edit.dateTime().toPython().replace(tzinfo=CET))

    def full(self):
        if self.isFullScreen():
            self.normal()
        else:
            for w in self.bar, self.info, self.head:
                w.hide()
            self.showFullScreen()

    def change_numerals(self, index):
        self.face.gothic = bool(index)
        self.settings.setValue("gothic", self.face.gothic)
        self.face.update()

    def toggle_text(self):
        if self.isFullScreen():
            show = self.head.isHidden()
            self.head.setVisible(show)
            self.info.setVisible(show)

    def normal(self):
        for w in self.bar, self.info, self.head:
            w.show()
        self.showNormal()

    def refresh(self):
        t = self.now()
        if not 1800 <= t.year <= 2199:
            self.freeze(
                datetime(1800, 1, 1, tzinfo=CET)
                if t.year < 1800
                else datetime(2199, 12, 31, 23, 59, 59, tzinfo=CET)
            )
            return
        s = state(t, self.model.currentIndex() == 1)
        self.face.s = s
        self.face.gothic = bool(self.numerals.currentIndex())
        self.face.orientation = self.arrangement.currentIndex()
        self.face.mode = self.view.currentIndex()
        self.face.update()
        self.head.setText(
            f"PRAŽSKÝ ORLOJ     ·     {t:%d. %m. %Y}     ·     {t:%H:%M:%S} CET"
        )
        self.feast = entry(t.date())
        self.daylight_text = f"Praha   {t.astimezone(PRAGUE):%H:%M %Z}     •     Sunrise   {s.rise:%H:%M} CET     •     Sunset   {s.setting:%H:%M} CET"
        self.info.setText(f"{self.daylight_text}     •     {self.feast}")

        if self.ornament and self.ornament.text:
            self.ornament.update_text()

    def closeEvent(self, event):
        self.settings.setValue("desktop/active", False)
        if not self.isFullScreen():
            self.settings.setValue("geometry", self.saveGeometry())
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    clock = Clock()
    if "--desktop" in sys.argv or (
        "--window" not in sys.argv
        and clock.settings.value("desktop/active", False, type=bool)
    ):
        clock.toggle_desktop()
    else:
        clock.show()
    sys.exit(app.exec())
