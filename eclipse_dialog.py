"""Browse solar and lunar eclipses without changing the displayed instant."""

from datetime import timezone
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPixmap, QPainter, QColor, QRadialGradient, QPainterPath
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QCheckBox,
    QComboBox,
    QProgressDialog,
    QTabBar,
)
from eclipses import find_eclipse, altitude, eclipse_bounds, matches_kind
from astronomy import Error
from lunar_art import draw_moon


def illustration(event):
    """Schematic sky-plane overlap at maximum, rotated to a common orientation."""
    pix = QPixmap(224, 224)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(56, 56)
    p.setPen(Qt.NoPen)
    r = 40
    offset, dark, outer = event.shadow
    centre = QPointF(-0.8 * offset * r, -0.6 * offset * r)
    if event.solar:
        glow = QRadialGradient(0, 0, 55)
        glow.setColorAt(0.72, QColor("#ffcc68"))
        glow.setColorAt(0.8, QColor(238, 153, 49, 82))
        glow.setColorAt(1, QColor(232, 137, 35, 0))
        p.setBrush(glow)
        p.drawEllipse(QPointF(), 55, 55)
        disc = QRadialGradient(0, 0, r)
        disc.setColorAt(0, QColor("#fff6bf"))
        disc.setColorAt(1, QColor("#ffb539"))
        p.setBrush(disc)
        p.drawEllipse(QPointF(), r, r)
        p.setBrush(QColor("#09131d"))
        p.drawEllipse(centre, r * dark, r * dark)
    else:
        clip = QPainterPath()
        clip.addEllipse(QPointF(), r, r)
        p.setClipPath(clip)
        shadow = QRadialGradient(centre, outer * r)
        edge = dark / outer
        for stop, color in [
            (0, "#67291f"),
            (edge * 0.88, "#ba5631"),
            (edge, "#783e33"),
            (edge + 0.035, "#84776c"),
            (1, "#fff4d7"),
        ]:
            shadow.setColorAt(stop, QColor(color))
        draw_moon(p, r)
        p.setCompositionMode(QPainter.CompositionMode_Multiply)
        p.fillPath(clip, shadow)
    p.end()
    return pix


class EclipseDialog(QDialog):
    def __init__(self, clock):
        super().__init__(clock.ornament or clock)
        self.clock = clock
        self.place = clock.place
        self.anchor = clock.face.s.time.astimezone(timezone.utc)
        self.first, self.last = eclipse_bounds(clock)
        self.current = None
        self.selection = {}
        self.setWindowTitle("Eclipses · Pražský orloj")
        self.setStyleSheet(clock.styleSheet() + """
            QTabBar::tab {padding:7px 25px; color:#b4cad3; background:#1b2b35}
            QTabBar::tab:selected {color:#ffdc95; background:#293f4c; border-bottom:2px solid #d6a559}
            QLabel#heading {font:bold 19px 'DejaVu Serif'; color:#ffdc95}
            QLabel#muted {color:#afc5ce;font-size:13px}
            QLabel#accent {color:#ffdc95;font-weight:bold}
            QPushButton#jump {background:#865032; border-color:#bc8a55}
            QPushButton#jump:hover {background:#995f3e}
            QPushButton#jump:disabled {background:#20303b}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        def label(role=""):
            field = QLabel(objectName=role)
            field.setTextFormat(Qt.PlainText)
            return field

        self.location = label("heading")
        self.location.setWordWrap(True)
        self.location.setText(f"Eclipses: {clock.location_text}")
        layout.addWidget(self.location)
        nav = QHBoxLayout()
        layout.addLayout(nav)
        self.tabs = QTabBar()
        self.tabs.addTab("Solar")
        self.tabs.addTab("Lunar")
        self.tabs.setDrawBase(False)
        nav.addWidget(self.tabs)
        nav.addStretch()
        self.previous = QPushButton("‹  Previous")
        self.from_clock = QPushButton("From clock")
        self.from_clock.setToolTip(
            "Show the eclipse in progress or the next one from the displayed clock time."
        )
        self.next = QPushButton("Next  ›")
        for button in (self.previous, self.from_clock, self.next):
            button.setAutoDefault(False)
            nav.addWidget(button)
        self.local = QCheckBox("Visible from current location only")
        self.local.setChecked(True)
        filters = QHBoxLayout()
        filters.addWidget(self.local)
        filters.addStretch()
        filters.addWidget(QLabel("Type"))
        self.kind = QComboBox()
        self.kinds = [None, None]
        filters.addWidget(self.kind)
        self.kind.ensurePolished()
        self.kind.setMinimumWidth(
            self.kind.fontMetrics().horizontalAdvance("Annular or total") + 40
        )
        layout.addLayout(filters)
        hero = QHBoxLayout()
        layout.addLayout(hero)
        self.picture = label()
        hero.addWidget(self.picture)
        summary = QVBoxLayout()
        hero.addLayout(summary, 1)
        self.title = label("heading")
        self.day = label("accent")
        self.status = label()
        self.stats = label("muted")
        for field in (self.title, self.day, self.status, self.stats):
            field.setWordWrap(True)
            summary.addWidget(field)
        self.table = QGridLayout()
        self.table.setHorizontalSpacing(14)
        self.table.setVerticalSpacing(7)
        self.table.setColumnStretch(0, 1)
        layout.addLayout(self.table)
        self.rows = []
        for i in range(11):
            row = []
            for j in range(3):
                field = label()
                if j:
                    field.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.addWidget(field, i, j)
                row.append(field)
            self.rows.append(row)
        layout.addStretch()
        self.notice = label("muted")
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        self.jump = QPushButton("Go to maximum", objectName="jump")
        self.jump.setDefault(True)
        close = QPushButton("Close")
        close.setAutoDefault(False)
        self.map_button = QPushButton("Visibility map…")
        self.map_button.setAutoDefault(False)
        self.map_button.setToolTip(
            "Show where this eclipse can be seen around the world."
        )
        self.map_button.clicked.connect(self.show_map)
        buttons.addWidget(self.map_button)
        buttons.addStretch()
        buttons.addWidget(self.jump)
        buttons.addWidget(close)
        self.resize(540, 535)
        self.tabs.currentChanged.connect(self.change_tab)
        self.kind.currentIndexChanged.connect(self.change_type)
        self.local.toggled.connect(self.reset)
        self.previous.clicked.connect(lambda: self.navigate(-1))
        self.from_clock.clicked.connect(self.return_to_clock)
        self.next.clicked.connect(lambda: self.navigate(1))
        self.jump.clicked.connect(self.go_to_maximum)
        close.clicked.connect(self.reject)
        self.change_tab(0)

    def change_tab(self, index):
        self.kind.blockSignals(True)
        self.kind.clear()
        self.kind.addItem("All types", None)
        if index == 0:
            choices = ("Annular or total", "Annular", "Total")
            self.kind.setToolTip(
                "Annular or total skips purely partial solar eclipses."
            )
        else:
            choices = ("Partial or total", "Total")
            self.kind.setToolTip(
                "Partial or total skips purely penumbral lunar eclipses."
            )
        for name in choices:
            self.kind.addItem(name, name)
        self.kind.setCurrentIndex(self.kind.findText(self.kinds[index] or "All types"))
        self.kind.blockSignals(False)
        self.reset()

    def change_type(self):
        self.kinds[self.tabs.currentIndex()] = self.kind.currentData()
        self.reset()

    def return_to_clock(self):
        self.anchor = self.clock.face.s.time.astimezone(timezone.utc)
        self.selection.pop(self.tabs.currentIndex(), None)
        self.reset()

    def show_map(self):
        if self.current is None:
            return
        from eclipse_map import MapDialog
        from PySide6.QtWidgets import QApplication, QMessageBox

        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                dialog = MapDialog(self, self.current, self.place, self.clock.calendar)
            finally:
                QApplication.restoreOverrideCursor()
        except (Error, OSError, ValueError, OverflowError) as exc:
            QMessageBox.warning(self, "Visibility map", str(exc))
            return
        dialog.exec()
        dialog.deleteLater()

    def go_to_maximum(self):
        if self.current:
            self.clock.freeze(self.current.peak)

    def wall(self, t):
        return self.clock.dial_place(self.place.wall(t).date()).wall(t)

    def reset(self):
        self.current = self.selection.get(self.tabs.currentIndex())
        if (
            self.current
            and (self.current.visible or not self.local.isChecked())
            and matches_kind(self.current.kind, self.kind.currentData())
        ):
            self.render()
        else:
            self.navigate(1, initial=True)

    def navigate(self, direction, initial=False):
        anchor = self.current.global_peak if self.current else self.anchor

        progress = QProgressDialog("Searching for eclipses…", "Cancel", 0, 0, self)
        progress.setWindowTitle("Eclipses")
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(500)
        progress.setAutoReset(False)

        def report(year):
            progress.setLabelText(f"Searching for eclipses in {year}…")
            progress.setValue(abs(year - anchor.year))
            if progress.wasCanceled():
                raise InterruptedError

        def search(step):
            progress.setMaximum(
                abs((self.last if step > 0 else self.first).year - anchor.year) + 3
            )
            progress.setValue(0)
            return find_eclipse(
                self.place,
                self.tabs.currentIndex() == 0,
                self.local.isChecked(),
                anchor,
                step,
                self.first,
                self.last,
                inclusive=self.current is None,
                kind=self.kind.currentData(),
                progress=report,
            )

        try:
            event = search(direction)
            if not event and initial:
                event = search(-1)
        except InterruptedError:
            self.search_notice("Search cancelled.", initial)
            return
        except (Error, ValueError, OverflowError) as exc:
            self.search_notice(f"Calculation failed: {exc}", initial)
            return
        finally:
            progress.close()
            progress.deleteLater()
        if not event:
            (self.next if direction > 0 else self.previous).setEnabled(False)
            self.search_notice(
                (
                    "No matching eclipse in the date range."
                    if initial
                    else "No further matching eclipse in this direction."
                ),
                initial,
            )
            return
        self.current = event
        self.selection[self.tabs.currentIndex()] = event
        self.render()

    def search_notice(self, message, clear):
        self.notice.setText(message)
        self.notice.show()
        if clear:
            self.current = None
            self.jump.setEnabled(False)
            self.map_button.setEnabled(False)
            self.next.setEnabled(False)
            self.previous.setEnabled(False)
            for field in (self.picture, self.title, self.day, self.status, self.stats):
                field.clear()
            for row in self.rows:
                for field in row:
                    field.hide()

    def render(self):
        e = self.current
        self.notice.hide()
        self.jump.setEnabled(True)
        self.map_button.setEnabled(True)
        self.next.setEnabled(True)
        self.previous.setEnabled(True)
        self.picture.setPixmap(illustration(e))
        self.picture.setToolTip(
            "Schematic at maximum. Orientation and colours are illustrative."
        )
        global_only = e.solar and not e.visible
        self.title.setText(f"{e.kind} {'solar' if e.solar else 'lunar'} eclipse")
        day = self.wall(e.peak).date()
        self.day.setText(self.clock.calendar.label(day).text())
        status = (
            "Visible throughout"
            if e.whole
            else "Partly visible" if e.visible else "Not visible here"
        )
        if global_only:
            status += " · worldwide event"
        elif e.visible and not e.above(e.peak):
            status += " · maximum below horizon"
        self.status.setText(status)
        parts = []
        if e.coverage is not None:
            prefix = (
                "Global obscuration"
                if global_only
                else "Obscuration" if e.solar else "Umbra coverage"
            )
            parts.append(f"{prefix}  {e.coverage:.1%}")
        if e.central_seconds:
            mins, secs = divmod(round(e.central_seconds), 60)
            parts.append(
                ("Annularity" if e.kind == "Annular" else "Totality")
                + f"  {mins}m {secs:02d}s"
            )
        self.stats.setText("   ·   ".join(parts))
        self.stats.setVisible(bool(parts))
        rows = list(e.contacts)
        for start, end in e.visible:
            if start != e.contacts[0][1]:
                rows.append(("Sunrise" if e.solar else "Moonrise", start))
            if end != e.contacts[-1][1]:
                rows.append(("Sunset" if e.solar else "Moonset", end))
        rows.sort(key=lambda pair: pair[1])
        self.rows[0][0].setText("Stage")
        self.rows[0][1].setText("Dial time")
        self.rows[0][2].setText("Sun altitude" if e.solar else "Moon altitude")
        for field in self.rows[0]:
            field.setStyleSheet(
                "color:#afc5ce; border-bottom:1px solid #45606c; padding-bottom:5px"
            )
        for i, row in enumerate(self.rows[1:]):
            for field in row:
                field.setVisible(i < len(rows))
            if i >= len(rows):
                continue
            name, t = rows[i]
            local = self.wall(t)
            stamp = f"{local:%H:%M:%S %Z}"
            if local.date() != day:
                stamp = (
                    self.clock.calendar.label(local.date()).text(short=True)
                    + "  "
                    + stamp
                )
            alt, up = altitude(self.place, e.solar, t)
            crossing = name in ("Sunrise", "Sunset", "Moonrise", "Moonset")
            color = (
                "#ffdc95"
                if t == e.peak
                else "#91d4ce" if crossing else "#efdbb6" if up else "#96a4ad"
            )
            for field, text in zip(row, (name, stamp, f"{alt:+.1f}°")):
                field.setText(text)
                field.setStyleSheet(
                    "color:" + color + (";font-weight:bold" if t == e.peak else "")
                )
                field.setToolTip(
                    "Altitude of the centre above the geometric horizon."
                    if up or crossing
                    else "Below the horizon at this location."
                )
        self.jump.setText("Go to global maximum" if global_only else "Go to maximum")
