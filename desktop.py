"""Frameless desktop host for the same live Face widget."""

import sys
from model import PRAGUE
from saints import ENTRIES
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QKeySequence, QShortcut, QGuiApplication
from PySide6.QtWidgets import (
    QWidget,
    QMenu,
    QVBoxLayout,
    QLabel,
    QGraphicsDropShadowEffect,
)
from PySide6.QtGui import QColor, QRegion


def set_workspaces(wid, every):
    """EWMH desktop request. Clearing the option moves to the current workspace."""
    from Xlib import X, display
    from Xlib.protocol import event

    d = display.Display()
    try:
        root = d.screen().root
        atom = d.intern_atom
        current = root.get_full_property(
            atom("_NET_CURRENT_DESKTOP"), X.AnyPropertyType
        )
        target = 0xFFFFFFFF if every else (current.value[0] if current else 0)
        msg = event.ClientMessage(
            window=wid,
            client_type=atom("_NET_WM_DESKTOP"),
            data=(32, [int(target), 1, 0, 0, 0]),
        )
        root.send_event(
            msg, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask
        )
        d.sync()
    finally:
        d.close()


class Ornament(QWidget):
    def __init__(self, clock):
        super().__init__(
            None, Qt.Window | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        )
        self.clock = clock
        self.setWindowTitle("Pražský orloj · Desktop")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.OpenHandCursor)
        cfg = clock.settings
        self.diameter = cfg.value("desktop/diameter", 320, type=int)
        self.text = cfg.value("desktop/text", False, type=bool)
        self.below = cfg.value("desktop/below", False, type=bool)
        self.every = cfg.value("desktop/every", False, type=bool)
        self.x11 = QGuiApplication.platformName() == "xcb"
        self.drag = None
        self.shape_timer = QTimer(self)
        self.shape_timer.setSingleShot(True)
        self.shape_timer.timeout.connect(self.input_shape)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.labels = []
        for size in (15, 13):
            label = QLabel()
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet(
                f"background:transparent;color:#ffe4a6;font:bold {size}px 'DejaVu Sans'"
            )
            shadow = QGraphicsDropShadowEffect(label)
            shadow.setBlurRadius(5)
            shadow.setColor(QColor("#000000"))
            shadow.setOffset(0, 1)
            label.setGraphicsEffect(shadow)
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.labels.append(label)
            self.box.addWidget(label)
        self.setWindowFlag(Qt.WindowStaysOnBottomHint, self.below)
        for key, fn in [
            ("O", clock.toggle_desktop),
            ("Escape", clock.toggle_desktop),
            ("T", self.toggle_text),
            ("Ctrl+Q", self.close),
            ("F1", clock.show_help),
            ("A", clock.cycle_layout),
            ("V", clock.cycle_view),
            ("G", clock.cycle_gothic),
            ("N", clock.live),
            ("Space", clock.pause),
            ("F11", self.full),
            ("+", lambda: self.zoom(1)),
            ("=", lambda: self.zoom(1)),
            ("-", lambda: self.zoom(-1)),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)

    def full(self):
        self.clock.toggle_desktop()
        self.clock.full()

    def attach(self):
        c = self.clock
        c.face.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.box.insertWidget(1, c.face, 1)
        c.face.show()
        self.move(
            c.settings.value(
                "desktop/position",
                c.screen().availableGeometry().topLeft() + QPoint(30, 30),
                type=QPoint,
            )
        )
        self.fit()
        self.show()
        self.activateWindow()
        self.shape_timer.start(100)
        if self.every:
            QTimer.singleShot(100, self.apply_workspaces)

    def save(self):
        cfg = self.clock.settings
        for key, val in [
            ("position", self.pos()),
            ("diameter", self.diameter),
            ("text", self.text),
            ("below", self.below),
            ("every", self.every),
        ]:
            cfg.setValue("desktop/" + key, val)

    def update_text(self):
        if not self.text:
            return
        c = self.clock
        if self.width() >= 510:
            parts = (c.head.text(), c.daylight_text)
        else:
            s = c.face.s
            t = s.time
            city = f"Praha   {t.astimezone(PRAGUE):%H:%M %Z}"
            if self.width() >= 245:
                parts = (
                    f"PRAŽSKÝ ORLOJ\n{t:%d. %m. %Y}   {t:%H:%M:%S} CET",
                    f"{city}\n↑ {s.rise:%H:%M}    ↓ {s.setting:%H:%M} CET",
                )
            else:
                parts = (
                    f"PRAŽSKÝ ORLOJ\n{t:%d. %m. %Y}\n{t:%H:%M:%S} CET",
                    f"{city}\n↑ {s.rise:%H:%M} CET\n↓ {s.setting:%H:%M} CET",
                )
        # Break only at word boundaries on narrow ornaments.
        parts = (parts[0], parts[1] + "\n" + self.wrap_entry(c.feast, self.width()))
        for label, text in zip(self.labels, parts):
            label.setText(text)

    def wrap_entry(self, name, width):
        fm = self.labels[1].fontMetrics()
        lines = [""]
        for word in name.split():
            candidate = (lines[-1] + " " + word).strip()
            if lines[-1] and fm.horizontalAdvance(candidate) > width - 8:
                lines.append(word)
            else:
                lines[-1] = candidate
        return "\n".join(lines)

    def input_shape(self):
        # Leave transparent corners available for icons and windows underneath.
        if not self.x11 or not self.isVisible():
            return
        try:
            from Xlib import display, X
            from Xlib.ext import shape

            d = display.Display()
            try:
                if not d.has_extension("SHAPE"):
                    return
                window = d.create_resource_object("window", int(self.winId()))
                ratio = self.devicePixelRatioF()
                rect = self.clock.face.geometry()
                size = round(min(rect.width(), rect.height()) * ratio)
                region = QRegion()
                for x in range(2 if rect.width() > rect.height() else 1):
                    for y in range(2 if rect.height() > rect.width() else 1):
                        region |= QRegion(
                            x * size,
                            round(rect.y() * ratio) + y * size,
                            size,
                            size,
                            QRegion.Ellipse,
                        )
                if self.text:
                    for label in self.labels:
                        region |= QRegion(
                            0,
                            round(label.y() * ratio),
                            round(self.width() * ratio),
                            round(label.height() * ratio),
                        )
                window.shape_rectangles(
                    shape.SO.Set,
                    shape.SK.Input,
                    X.Unsorted,
                    0,
                    0,
                    [(r.x(), r.y(), r.width(), r.height()) for r in region],
                )
                d.sync()
            finally:
                d.close()
        except Exception as exc:
            print(f"X11 input shape unavailable: {exc}", file=sys.stderr)

    def fit(self):
        c = self.clock
        screen = QGuiApplication.screenAt(self.pos()) or c.screen()
        area = screen.availableGeometry()
        both = c.view.currentIndex() == 0
        # Auto follows the available monitor orientation in desktop mode.
        across = c.across(area.width(), area.height())
        cols, rows = (2, 1) if both and across else (1, 2) if both else (1, 1)
        self.diameter = max(
            160, min(self.diameter, area.width() // cols, area.height() // rows)
        )
        # Reserve complete lines above and below, even for narrow stacked dials.
        for _ in range(4):
            width = self.diameter * cols
            lines = 1 if width >= 510 else 2 if width >= 245 else 3
            text_height = 0
            for label, size in zip(self.labels, (15, 13)):
                label.setVisible(self.text)
                if self.text:
                    f = label.font()
                    f.setPixelSize(min(size, width // 13))
                    label.setFont(f)
                    label.setStyleSheet(
                        f"background:transparent;color:#ffe4a6;font:bold {f.pixelSize()}px 'DejaVu Sans'"
                    )
                    count = lines
                    if label is self.labels[1]:
                        # Keep the clock stationary as the simulated date changes.
                        count += max(
                            self.wrap_entry(n, width).count("\n") + 1 for n in ENTRIES
                        )
                    height = label.fontMetrics().lineSpacing() * count + 12
                    label.setFixedHeight(height)
                    text_height += height
            limit = max(96, (area.height() - text_height) // rows)
            if self.diameter <= limit:
                break
            self.diameter = limit
        self.setFixedSize(width, self.diameter * rows + text_height)
        self.update_text()
        self.shape_timer.start(100)
        self.move(
            max(area.left(), min(self.x(), area.right() + 1 - self.width())),
            max(area.top(), min(self.y(), area.bottom() + 1 - self.height())),
        )
        self.box.activate()
        c.face.update()
        self.save()

    def zoom(self, direction):
        self.diameter += direction * 24
        self.fit()

    def toggle_text(self):
        self.text = not self.text
        self.fit()

    def apply_workspaces(self):
        if self.x11 and self.isVisible():
            try:
                set_workspaces(int(self.winId()), self.every)
            except Exception as exc:
                print(f"Workspace request failed: {exc}", file=sys.stderr)
                self.every = False

    def toggle_every(self):
        self.every = not self.every
        self.apply_workspaces()
        self.save()

    def toggle_below(self):
        self.below = not self.below
        self.save()
        pos = self.pos()
        self.setWindowFlag(Qt.WindowStaysOnBottomHint, self.below)
        self.move(pos)
        self.show()
        self.shape_timer.start(100)
        if self.every:
            QTimer.singleShot(100, self.apply_workspaces)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag = e.globalPosition().toPoint() - self.pos()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, e):
        if self.drag is not None:
            self.drag = None
            self.setCursor(Qt.OpenHandCursor)
            self.save()

    def wheelEvent(self, e):
        if e.angleDelta().y():
            self.zoom(1 if e.angleDelta().y() > 0 else -1)
            e.accept()

    def contextMenuEvent(self, e):
        c = self.clock
        m = QMenu(self)

        def option(menu, title, fn, checked=None):
            a = menu.addAction(title)
            if checked is not None:
                a.setCheckable(True)
                a.setChecked(checked)
            a.triggered.connect(lambda unused=False: fn())
            return a

        option(m, "Normal window\tO", c.toggle_desktop)
        option(m, "Full screen\tF11", self.full)
        m.addSeparator()
        for name, control in [("Dials", c.view), ("Layout", c.arrangement)]:
            sub = m.addMenu(name)
            for i in range(control.count()):
                option(
                    sub,
                    control.itemText(i),
                    lambda i=i, ctrl=control: ctrl.setCurrentIndex(i),
                    i == control.currentIndex(),
                )
        option(m, "Show text\tT", self.toggle_text, self.text)
        option(m, "Gothic numerals\tG", c.cycle_gothic, c.face.gothic)
        option(m, "Larger\t+", lambda: self.zoom(1))
        option(m, "Smaller\t−", lambda: self.zoom(-1))
        m.addSeparator()
        option(m, "Keep below other windows", self.toggle_below, self.below)
        option(m, "All workspaces", self.toggle_every, self.every).setEnabled(self.x11)
        m.addSeparator()
        option(m, "Help\tF1", c.show_help)
        option(m, "Quit\tCtrl+Q", self.close)
        m.exec(e.globalPos())
        m.deleteLater()

    def closeEvent(self, event):
        if self.clock.help_window:
            self.clock.help_window.close()
        self.save()
        self.clock.settings.setValue("desktop/active", True)
        self.clock.settings.sync()
        event.accept()
