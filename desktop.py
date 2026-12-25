"""Frameless desktop host for the same live Face widget."""

import sys
from datetime import timedelta, timezone
from saints import ENTRIES
from model import moon_info, SKY, dial_times, daylight, light_intervals, part_of_day
from places import PROJECTIONS
from PySide6.QtCore import Qt, QTimer, QPoint, QEvent, QRect
from PySide6.QtGui import QKeySequence, QShortcut, QGuiApplication
from PySide6.QtWidgets import (
    QWidget,
    QMenu,
    QVBoxLayout,
    QGridLayout,
    QLabel,
    QGraphicsDropShadowEffect,
)
from PySide6.QtGui import (
    QColor,
    QRegion,
    QPainter,
    QPainterPath,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtCore import QPointF
from math import sin, cos, pi


def set_wm_state(wid, state, enabled):
    """Change one EWMH state on a mapped X11 window."""
    from Xlib import X, display
    from Xlib.protocol import event

    d = display.Display()
    try:
        # EWMH: REMOVE (0) or ADD (1), first state, no second state, normal application, unused.
        msg = event.ClientMessage(
            window=wid,
            client_type=d.intern_atom("_NET_WM_STATE"),
            data=(32, [int(enabled), d.intern_atom(state), 0, 1, 0]),
        )
        d.screen().root.send_event(
            msg, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask
        )
        d.sync()
    finally:
        d.close()


MAXIMIZED_AXES = ("_NET_WM_STATE_MAXIMIZED_HORZ", "_NET_WM_STATE_MAXIMIZED_VERT")


def maximized_axes(wid):
    """Return horizontal and vertical maximisation for an X11 window."""
    from Xlib import Xatom, display

    d = display.Display()
    try:
        window = d.create_resource_object("window", wid)
        prop = window.get_full_property(d.intern_atom("_NET_WM_STATE"), Xatom.ATOM)
        states = set(prop.value) if prop else set()
        return tuple(d.intern_atom(name) in states for name in MAXIMIZED_AXES)
    finally:
        d.close()


def disable_minimize(wid):
    """Remove only Minimize from the X11 Motif window functions."""
    from Xlib import display

    d = display.Display()
    try:
        window = d.create_resource_object("window", wid)
        atom = d.intern_atom("_MOTIF_WM_HINTS")
        prop = window.get_full_property(atom, atom)
        hints = list(prop.value) if prop and len(prop.value) >= 5 else [0] * 5
        functions, all_except, minimize = 1, 1, 8
        if not hints[0] & functions:
            hints[0] |= functions
            hints[1] = all_except
        # With MWM_FUNC_ALL, individual bits mean exclusions.
        if hints[1] & all_except:
            hints[1] |= minimize
        else:
            hints[1] &= ~minimize
        window.change_property(atom, atom, 32, hints)
        d.sync()
    finally:
        d.close()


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


def on_all_workspaces(wid):
    """Read the workspace assignment published by the X11 window manager."""
    from Xlib import Xatom, display

    d = display.Display()
    try:
        window = d.create_resource_object("window", wid)
        prop = window.get_full_property(
            d.intern_atom("_NET_WM_DESKTOP"), Xatom.CARDINAL
        )
        return bool(prop and len(prop.value) and prop.value[0] == 0xFFFFFFFF)
    finally:
        d.close()


def format_dms(value, hemispheres):
    # Round before splitting so 59.9 seconds carries into the next minute.
    degrees, remainder = divmod(round(abs(value) * 3600), 3600)
    minutes, seconds = divmod(remainder, 60)
    direction = hemispheres[1] if value < 0 else hemispheres[0]
    return f"{degrees}°{minutes:02}′{seconds:02}″ {direction}"


SEASON_NAMES = (
    "Spring equinox",
    "Summer solstice",
    "Autumn equinox",
    "Winter solstice",
)


# Each section owns the separator immediately above it.
BUBBLE_SECTIONS = {
    "info_location": ("Location", ("GPS", "Altitude")),
    "info_time": (
        "Time and calendar",
        (
            "Standard time",
            "Local mean solar time",
            "Civil time",
            "Part of day",
            "Calendar",
        ),
    ),
    "info_clocks": (
        "Astronomical clock times",
        ("Old Czech time", "Star time", "Babylonian time"),
    ),
    "info_light": (
        "Daylight and twilight",
        (
            "Daylight",
            "Dawn",
            "Dawn stages",
            "Dusk",
            "Dusk stages",
            "Astronomical night",
        ),
    ),
    "info_seasons": ("Equinoxes and solstices", SEASON_NAMES),
    "info_mode": ("Astrolabe mode", ("Playback", "Projection", "Model", "Start date")),
}


def duration(minutes):
    return f"{minutes//60}:{minutes%60:02}"


def daylight_summary(state, place, polar):
    if polar:
        return polar
    rise, setting = state.rise, state.setting
    if (
        rise
        and setting
        and setting.astimezone(timezone.utc) < rise.astimezone(timezone.utc)
    ):
        # The sunset on this dial date belongs to the preceding sunrise.
        _, setting = daylight(state.time.date() + timedelta(days=1), place)
    start = f"{rise:%H:%M}" if rise else "—"
    end = f"{setting:%H:%M}" if setting else "—"
    elapsed = "—"
    if rise and setting:
        if setting.date() != rise.date():
            end += " (+1)"
        a, b = (
            t.replace(second=0, microsecond=0).astimezone(timezone.utc)
            for t in (rise, setting)
        )
        elapsed = duration(round((b - a).total_seconds() / 60))
    return f"{start}–{end}  /  {elapsed}"


class InfoBubble(QWidget):
    """A managed transient window that follows the ornament’s stacking layer."""

    title = "PRAŽSKÝ ORLOJ"
    sections = BUBBLE_SECTIONS
    headings = {}

    def __init__(self, host):
        super().__init__(
            host,
            # A tooltip bypasses the X11 window manager and floats above other apps.
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.hide)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        card = QWidget()
        card.setObjectName("card")
        card.setStyleSheet("""
            #card {background:#101f2a; border:1px solid #bd9754; border-radius:14px}
            QLabel {font:14px 'DejaVu Sans'; color:#fff1d2; background:transparent}
            QLabel#title {font:bold 12px 'DejaVu Sans'; color:#e7bc70; letter-spacing:2px}
            QLabel#location, QLabel#dial {font:bold 18px 'DejaVu Serif'; color:#ffdf9a}
            QLabel#key {color:#b4cad3; font-size:13px}
        """)
        box.addWidget(card)
        self.grid = grid = QGridLayout(card)
        grid.setContentsMargins(18, 15, 18, 16)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)

        def label(role, row, col=0, span=1, text=""):
            field = QLabel(objectName=role)
            field.setTextFormat(Qt.PlainText)
            field.setText(text)
            field.setWordWrap(role != "key")
            field.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            grid.addWidget(field, row, col, 1, span)
            return field

        label("title", 0, 0, 2, self.title)
        self.location = label("location", 1, 0, 2)
        self.dial = label("dial", 2, 0, 2)
        self.fields = {}
        self.rules = {}
        row = 3
        for section, (_, names) in self.sections.items():
            rule = QWidget()
            rule.setFixedHeight(1)
            rule.setStyleSheet("background:#475457")
            grid.addWidget(rule, row, 0, 1, -1)
            self.rules[section] = rule
            row += 1
            if section in self.headings:
                heading = label("heading", row, 0, -1, self.headings[section])
                heading.setStyleSheet("color:#e7bc70;font-weight:bold")
                row += 1
            for name in names:
                self.fields[name] = (
                    label("key", row, text=name),
                    label("value", row, 1, -1),
                )
                row += 1

        self.finish_layout()

    def finish_layout(self):
        self.fields["Dawn stages"][0].setText("Astro / Naut / Civil")
        self.fields["Dusk stages"][0].setText("Civil / Naut / Astro")

    def show_dial_times(self, state, place, polar, phase):
        old, star, babylonian = dial_times(state, place)
        if polar or phase != "Daylight":
            babylonian = None
        for name, hours in (
            ("Old Czech time", old),
            ("Star time", star),
            ("Babylonian time", babylonian),
        ):
            key, value = self.fields[name]
            key.setVisible(hours is not None)
            value.setVisible(hours is not None)
            if hours is None:
                continue
            h, rest = divmod(int(hours * 3600 + 1e-8), 3600)
            m, sec = divmod(rest, 60)
            stamp = f"{h:02}:{m:02}:{sec:02}"
            if name == "Babylonian time":
                stamp += f"  ·  Hour {h + 1}"
            elif name == "Old Czech time" and stamp == "00:00:00":
                stamp = "24:00:00"
            value.setText(stamp)

    def show_twilight(self, day, place):
        def stamp(t):
            offset = (t.date() - day).days
            return f"{t:%H:%M}" + (f" ({offset:+d})" if offset else "")

        dawn, dusk, night = light_intervals(day, place)
        for name, period in (("Dawn", dawn), ("Dusk", dusk)):
            summary = self.fields[name]
            stages = self.fields[name + " stages"]
            for field in (*summary, *stages):
                field.setVisible(period is not None)
            if period:
                summary[1].setText(
                    f"{stamp(period.start)}–{stamp(period.end)}  /  {duration(sum(period.minutes))}"
                )
                minutes = period.minutes[::-1] if name == "Dawn" else period.minutes
                stages[1].setText(
                    "  /  ".join(duration(n) if n else "—" for n in minutes)
                )

        row = self.fields["Astronomical night"]
        for field in row:
            field.setVisible(night is not None)
        if night:
            row[1].setText(
                f"{stamp(night.start)}–{night.end:%H:%M}  /  {duration(night.minutes)}"
            )

    def refresh(self):
        host = self.parentWidget()
        c = host.clock
        t = c.face.s.time
        self.location.setText(c.location_text)
        self.dial.setText(f"{c.date_text}   ·   {t:%H:%M:%S %Z}")
        self.update_rows(c, t)
        self.fit_to_screen(host)

    def update_rows(self, c, t):
        enabled = {k for k, box in c.info_boxes.items() if box.isChecked()}
        for section, rule in self.rules.items():
            visible = section in enabled
            if rule.isHidden() == visible:
                rule.setVisible(visible)
                for name in BUBBLE_SECTIONS[section][1]:
                    for field in self.fields[name]:
                        field.setVisible(visible)
        if "info_location" in enabled:
            lat = format_dms(c.place.lat, "NS")
            lon = format_dms(c.place.lon, "EW")
            self.fields["GPS"][1].setText(f"{lat}   ·   {lon}")
            self.fields["Altitude"][1].setText(f"{c.place.elevation} m")
        if enabled.intersection(("info_time", "info_clocks")):
            phase = part_of_day(t, c.active_place)
        if "info_time" in enabled:
            self.fields["Standard time"][1].setText(
                c.time_text(t, c.standard_place.clock)
            )
            self.fields["Local mean solar time"][1].setText(
                c.time_text(t, c.solar_place.clock, seconds=True)
            )
            self.fields["Civil time"][1].setText(c.civil_text)
            self.fields["Part of day"][1].setText(phase)
            self.fields["Calendar"][1].setText(c.feast)
        if "info_clocks" in enabled:
            self.show_dial_times(c.face.s, c.active_place, c.polar, phase)
        if "info_light" in enabled:
            self.fields["Daylight"][1].setText(
                daylight_summary(c.face.s, c.active_place, c.polar)
            )
            self.show_twilight(t.date(), c.active_place)
        if "info_seasons" in enabled:
            for i, (_, stamp, zone, julian) in enumerate(c.season_events):
                label, value = self.fields[SEASON_NAMES[i]]
                label.setText(SEASON_NAMES[(i + 2) % 4 if c.place.lat < 0 else i])
                value.setText(f"{stamp} {zone}" + (" (Julian)" if julian else ""))
        if "info_mode" in enabled:
            rate = c.rate.currentText()
            n = c.factor.value()
            if rate == "Day per N seconds":
                rate = f"1 day per {n} second" + ("s" if n != 1 else "")
            elif rate == "N days per second":
                rate = f"{n} day" + ("s" if n != 1 else "") + " per second"
            self.fields["Playback"][1].setText(rate)
            self.fields["Projection"][1].setText(
                PROJECTIONS[2 if c.place.southern else 1]
            )
            model = c.model.currentText()
            self.fields["Model"][1].setText(model)
            for field in self.fields["Start date"]:
                field.setVisible(model != SKY)
            if model != SKY:
                self.fields["Start date"][1].setText(
                    c.calendar.label(c.gear_date).text()
                )

    def fit_to_screen(self, host):
        area = host.screen().availableGeometry()
        width = min(450, area.width())
        self.setFixedWidth(width)
        for spacing in (8, 6, 4, 2):
            self.grid.setVerticalSpacing(spacing)
            self.grid.activate()
            self.layout().invalidate()
            self.layout().activate()
            height = self.layout().totalHeightForWidth(width)
            if height <= area.height():
                break
        self.resize(width, height)
        self.reposition()

    def reposition(self):
        host = self.parentWidget()
        area = host.screen().availableGeometry()
        rect = host.frameGeometry()
        w, h = self.width(), self.height()
        x, y = rect.center().x() - w // 2, rect.center().y() - h // 2

        def clamp(left, top):
            return QPoint(
                max(area.left(), min(left, area.right() - w + 1)),
                max(area.top(), min(top, area.bottom() - h + 1)),
            )

        for left, top in (
            (rect.right() + 12, y),
            (rect.left() - w - 12, y),
            (x, rect.bottom() + 12),
            (x, rect.top() - h - 12),
        ):
            point = clamp(left, top)
            if not QRect(point, self.size()).intersects(rect):
                self.move(point)
                return
        self.move(clamp(x, y))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
            self.hide()
        else:
            super().mousePressEvent(event)

    def hideEvent(self, event):
        if not event.spontaneous():
            self.timeout.stop()
        super().hideEvent(event)

    def show_for_host(self, timeout_ms):
        host = self.parentWidget()
        active = host.isActiveWindow()
        self.setWindowFlag(Qt.WindowStaysOnBottomHint, host.below)
        self.refresh()
        self.show()
        if active:
            host.activateWindow()
        host.schedule_workspace_restore()
        if timeout_ms > 0:
            self.timeout.start(timeout_ms)

    def toggle(self):
        if self.isVisible():
            self.hide()
        else:
            host = self.parentWidget()
            if host.bubble is not self:
                host.bubble.hide()
                host.bubble = self
            self.show_for_host(host.clock.info_timeout.value() * 1000)


def moon_picture(percent, waxing):
    """Orthographic illuminated disc. The terminator is half an ellipse."""
    image = QPixmap(144, 144)
    image.setDevicePixelRatio(2)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(36, 36)
    p.setPen(QColor("#ad985f"))
    p.setBrush(QColor("#182536"))
    p.drawEllipse(QPointF(), 34, 34)
    p.setPen(Qt.NoPen)
    side = 1 if waxing else -1
    edge = [
        QPointF(side * 33.5 * sin(i * pi / 100), 33.5 * cos(i * pi / 100))
        for i in range(101)
    ]
    path = QPainterPath(edge[0])
    for pt in edge[1:]:
        path.lineTo(pt)
    for pt in reversed(edge):
        path.lineTo(pt.x() * (1 - percent / 50), pt.y())
    path.closeSubpath()
    p.setClipPath(path)
    light = QRadialGradient(5 * side, -6, 42)
    light.setColorAt(0, QColor("#fff9e2"))
    light.setColorAt(0.78, QColor("#e4dabe"))
    light.setColorAt(1, QColor("#aa9e89"))
    p.fillPath(path, light)
    # Muted maria and crater rims stay fixed as the shadow moves.
    p.setBrush(QColor(84, 84, 82, 59))
    for x, y, rx, ry in [
        (-18, -5, 9, 14),
        (-10, -15, 11, 8),
        (-23, 6, 6, 8),
        (-11, 9, 7, 5),
        (6, -14, 6, 6),
        (13, -5, 8, 6),
        (21, 3, 5, 4),
        (25, -11, 4, 4),
        (3, 4, 4, 3),
    ]:
        p.drawEllipse(QPointF(x, y), rx, ry)
    for x, y, r in [
        (-7, 21, 3),
        (-17, 16, 2),
        (14, 17, 3),
        (3, 11, 1.5),
        (-9, -2, 2),
        (19, -16, 2),
        (-5, -24, 2.4),
        (4, 26, 1.6),
    ]:
        p.setPen(QColor(255, 251, 238, 140))
        p.drawEllipse(QPointF(x, y), r, r)
    p.end()
    return image


class MoonBubble(InfoBubble):
    title = "Moon info"
    headings = {"Solar": "Next solar eclipse", "Lunar": "Next lunar eclipse"}
    sections = {
        "moon": (
            "Moon",
            (
                "Phase",
                "Illuminated",
                "Age",
                "Moonrise",
                "Moonset",
                "Rise interval",
                "Set interval",
            ),
        ),
        **{
            body: (
                body,
                tuple(
                    body + " " + field
                    for field in ("type", "maximum", "duration", "altitude")
                ),
            )
            for body in ("Solar", "Lunar")
        },
    }

    def finish_layout(self):
        for body in ("Solar", "Lunar"):
            for key, text in (
                ("type", "Type"),
                ("maximum", "Maximum"),
                ("duration", "Visible"),
                ("altitude", "Altitude at max."),
            ):
                self.fields[body + " " + key][0].setText(text)
        self.picture = QLabel()
        self.picture.setFixedSize(72, 72)
        self.grid.addWidget(self.picture, 0, 2, 3, 1, Qt.AlignCenter)
        self.picture_key = None

    def update_rows(self, c, t):
        moon = moon_info(t, c.active_place)
        self.fields["Phase"][1].setText(moon.phase)
        self.fields["Illuminated"][1].setText(f"{moon.percent:.1f}%")
        age = f"{moon.age:.1f}"
        self.fields["Age"][1].setText(f"{age} day" if age == "1.0" else f"{age} days")
        key = round(moon.percent, 2), moon.waxing
        if key != self.picture_key:
            self.picture.setPixmap(moon_picture(*key))
            self.picture_key = key
        utc = t.astimezone(timezone.utc)
        for event, name, interval in (
            (moon.rise, "Moonrise", "Rise interval"),
            (moon.setting, "Moonset", "Set interval"),
        ):
            label, value = self.fields[interval]
            if event is None:
                self.fields[name][1].setText("—")
                label.setText(interval)
                value.setText("—")
                continue
            place = c.dial_place(c.place.wall(event).date())
            local = place.wall(event)
            # Round on the UTC timeline even when the dial crosses a DST change.
            if local.second >= 30:
                rounded = place.wall(
                    event
                    + timedelta(
                        seconds=60 - local.second, microseconds=-local.microsecond
                    )
                )
            else:
                rounded = local
            stamp = f"{rounded:%H:%M %Z}"
            if rounded.date() != t.date():
                stamp = f"{c.calendar.label(rounded.date()).text()}   ·   {stamp}"
            self.fields[name][1].setText(stamp)
            label.setText(("Since " if event <= utc else "Until ") + name.lower())
            minutes = int(abs((event - utc).total_seconds()) + 30) // 60
            days, rest = divmod(minutes, 1440)
            value.setText((f"{days} d  " if days else "") + duration(rest))

        self.show_eclipses(c, utc)

    def show_eclipses(self, c, utc):
        from astronomy import Error
        from eclipses import eclipse_bounds, upcoming_eclipse

        bounds = eclipse_bounds(c)

        def wall(instant):
            rounded = instant + timedelta(seconds=30)
            return c.dial_place(c.place.wall(rounded).date()).wall(rounded)

        for body in ("Solar", "Lunar"):
            try:
                event, angle = upcoming_eclipse(c.place, body == "Solar", utc, *bounds)
                missing = "None in date range"
            except (Error, ValueError, OverflowError):
                event = None
                missing = "Unavailable"
            self.fields[body + " type"][1].setText(event.kind if event else missing)
            for name in self.sections[body][1][1:]:
                for field in self.fields[name]:
                    field.setVisible(event is not None)
            if not event:
                continue
            peak = wall(event.peak)
            date = c.calendar.label(peak.date()).text()
            self.fields[body + " maximum"][1].setText(f"{date}   ·   {peak:%H:%M %Z}")

            def stamp(instant):
                local = wall(instant)
                offset = (local.date() - peak.date()).days
                zone = f" {local:%Z}" if local.tzname() != peak.tzname() else ""
                return f"{local:%H:%M}" + zone + (f" ({offset:+d})" if offset else "")

            spans = [f"{stamp(a)}–{stamp(b)}" for a, b in event.visible]
            elapsed = sum((b - a).total_seconds() for a, b in event.visible)
            self.fields[body + " duration"][1].setText(
                ", ".join(spans) + "  /  " + duration(round(elapsed / 60))
            )
            note = "" if event.above(event.peak) else "  ·  below horizon"
            self.fields[body + " altitude"][1].setText(f"{angle:+.1f}°" + note)


class Ornament(QWidget):
    def __init__(self, clock):
        super().__init__(
            None,
            Qt.Window
            | Qt.CustomizeWindowHint
            | Qt.FramelessWindowHint
            | Qt.NoDropShadowWindowHint,
        )
        self.clock = clock
        self.info_bubble = InfoBubble(self)
        self.moon_bubble = MoonBubble(self)
        self.bubble = self.info_bubble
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
        self.restore_timer = QTimer(self)
        self.restore_timer.setSingleShot(True)
        self.restore_timer.timeout.connect(self.restore_ornament)
        self.workspace_check = QTimer(self)
        self.workspace_check.setSingleShot(True)
        self.workspace_check.timeout.connect(self.check_workspaces)
        self.workspace_timer = QTimer(self)
        self.workspace_timer.setSingleShot(True)
        self.workspace_timer.timeout.connect(self.restore_workspaces)
        self.shape_timer = QTimer(self)
        self.shape_timer.setSingleShot(True)
        self.shape_timer.timeout.connect(self.input_shape)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.labels = []
        for size in (15, 13):
            label = QLabel()
            label.setTextFormat(Qt.PlainText)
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
        for key, bubble in (("I", self.info_bubble), ("M", self.moon_bubble)):
            shortcut = QShortcut(QKeySequence(key), self, activated=bubble.toggle)
            shortcut.setAutoRepeat(False)
        self.profile_shortcut = clock.make_profile_shortcut(self)
        for key, days in (("Left", -1), ("Right", 1)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(lambda d=days: clock.step(d))
            shortcut.setEnabled(clock.ornament_arrows.isChecked())
            clock.ornament_arrows.toggled.connect(shortcut.setEnabled)
        for key, fn in [
            ("O", clock.toggle_desktop),
            ("Escape", lambda: self.bubble.hide()),
            ("S", clock.show_settings),
            ("T", self.toggle_text),
            ("Ctrl+Q", self.close),
            ("F1", clock.show_help),
            ("D", clock.choose),
            ("E", clock.choose_eclipse),
            ("L", clock.choose_location),
            ("H", clock.home_button.click),
            ("A", clock.cycle_layout),
            ("V", clock.cycle_view),
            ("G", clock.cycle_gothic),
            ("R", clock.choose_playback),
            ("N", clock.live),
            ("Space", clock.pause),
            ("F11", self.full),
            ("+", lambda: self.zoom(1)),
            ("=", lambda: self.zoom(1)),
            ("-", lambda: self.zoom(-1)),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)

    def event(self, event):
        # A modal window can move the ornament onto just the current workspace.
        # Wait for the window manager to finish mapping or dismissing it.
        if event.type() in (QEvent.WindowBlocked, QEvent.WindowUnblocked):
            self.schedule_workspace_restore()
        if event.type() in (QEvent.Hide, QEvent.WindowBlocked):
            self.bubble.hide()
        elif event.type() in (QEvent.Move, QEvent.Resize) and self.bubble.isVisible():
            self.bubble.reposition()
        return super().event(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and self.isMinimized():
            # Let Qt finish processing the WM's minimize event before undoing it.
            self.restore_timer.start(0)

    def restore_ornament(self):
        if self.clock.ornament is self and self.isVisible() and self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
            self.schedule_workspace_restore()

    def schedule_workspace_restore(self):
        if self.x11 and self.every and self.isVisible():
            self.workspace_check.stop()
            self.workspace_timer.start(100)

    def showEvent(self, event):
        super().showEvent(event)
        # Wait for Qt to map the window before using another X11 connection.
        if self.x11:
            QTimer.singleShot(0, self.hide_from_panel)

    def hide_from_panel(self):
        if self.isVisible():
            try:
                QGuiApplication.sync()
                set_wm_state(int(self.winId()), "_NET_WM_STATE_SKIP_TASKBAR", True)
            except Exception as exc:
                print(f"Taskbar request failed: {exc}", file=sys.stderr)
            try:
                disable_minimize(int(self.winId()))
            except Exception as exc:
                print(f"Minimize hint failed: {exc}", file=sys.stderr)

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
        self.schedule_workspace_restore()

    def save(self):
        cfg = self.clock.settings
        with cfg.transaction():
            for key, val in [
                ("position", self.pos()),
                ("diameter", self.diameter),
                ("text", self.text),
                ("below", self.below),
                ("every", self.every),
            ]:
                cfg.setValue("desktop/" + key, val)

    def header_text(self, width):
        c = self.clock
        fm = self.labels[0].fontMetrics()
        if fm.horizontalAdvance(c.head.text().split("\n")[-1]) <= width - 8:
            return c.head.text()
        t = c.face.s.time
        location = self.wrap_entry(c.location_text, width, self.labels[0])
        dial = f"{c.date_text}   {t:%H:%M:%S %Z}"
        if fm.horizontalAdvance(dial) > width - 8:
            dial = f"{c.date_text}\n{t:%H:%M:%S %Z}"
        return f"PRAŽSKÝ ORLOJ\n{location}\n{dial}"

    def season_lines(self, width):
        fm = self.labels[1].fontMetrics()
        if fm.horizontalAdvance(self.clock.season_text) <= width - 8:
            return self.clock.season_text
        entries = self.clock.season_entries
        short = [
            e.replace("Equinox", "Eq.").replace("Solstice", "Sol.") for e in entries
        ]
        for group in (entries, short):
            pairs = ["   •   ".join(group[i : i + 2]) for i in (0, 2)]
            if all(fm.horizontalAdvance(pair) <= width - 8 for pair in pairs):
                return "\n".join(pairs)
        return "\n".join(
            entries
            if all(fm.horizontalAdvance(e) <= width - 8 for e in entries)
            else short
        )

    def update_text(self):
        if not self.text:
            return
        c = self.clock
        width = self.width()
        footer = c.daylight_text
        if width < 510:
            events = c.polar or f"↑ {c.rise_text}   ↓ {c.set_text}"
            sep = "   " if width >= 245 else "\n"
            footer = f"Civil time{sep}{c.civil_text}\n{events}"
        parts = (
            self.header_text(width),
            footer
            + "\n"
            + self.wrap_entry(c.feast, width)
            + "\n"
            + self.season_lines(width),
        )
        for label, text in zip(self.labels, parts):
            fm = label.fontMetrics()
            label.setText(
                "\n".join(
                    fm.elidedText(x, Qt.ElideRight, width - 4) for x in text.split("\n")
                )
            )

    def wrap_entry(self, name, width, label=None):
        fm = (label or self.labels[1]).fontMetrics()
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
        across = c.face.horizontal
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
                    if label is self.labels[0]:
                        count = self.header_text(width).count("\n") + 1
                    else:
                        count = lines + self.season_lines(width).count("\n") + 1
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

    def apply_workspaces(self, verify=True):
        if self.x11 and self.isVisible():
            try:
                set_workspaces(int(self.winId()), self.every)
                if self.bubble.isVisible():
                    set_workspaces(int(self.bubble.winId()), self.every)
                if self.every and verify:
                    self.workspace_check.start(250)
            except Exception as exc:
                print(f"Workspace request failed: {exc}", file=sys.stderr)
                self.every = False

    def restore_workspaces(self):
        if self.every:
            self.apply_workspaces()

    def check_workspaces(self):
        if self.x11 and self.every and self.isVisible():
            try:
                if not on_all_workspaces(int(self.winId())):
                    self.apply_workspaces(verify=False)
            except Exception as exc:
                print(f"Workspace check failed: {exc}", file=sys.stderr)

    def toggle_every(self):
        self.workspace_timer.stop()
        self.workspace_check.stop()
        self.every = not self.every
        self.apply_workspaces()
        self.save()

    def toggle_below(self):
        # A flag change can hide the bubble. Preserve its remaining lifetime.
        visible = self.bubble.isVisible()
        remaining = self.bubble.timeout.remainingTime()
        below = not self.below
        if self.x11:
            # Remapping via setWindowFlag loses the taskbar and workspace hints.
            try:
                set_wm_state(int(self.winId()), "_NET_WM_STATE_BELOW", below)
                self.schedule_workspace_restore()
            except Exception as exc:
                print(f"Keep below request failed: {exc}", file=sys.stderr)
                return
        else:
            pos = self.pos()
            self.setWindowFlag(Qt.WindowStaysOnBottomHint, below)
            self.move(pos)
            self.show()
            self.shape_timer.start(100)
        self.below = below
        self.save()
        if visible and remaining != 0:
            self.bubble.show_for_host(remaining)
        elif visible:
            self.bubble.hide()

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
        option(m, "Information\tI", self.info_bubble.toggle)
        option(m, "Moon info\tM", self.moon_bubble.toggle)
        option(m, "Show text\tT", self.toggle_text, self.text)
        option(m, "Gothic numerals\tG", c.cycle_gothic, c.face.gothic).setEnabled(
            c.numerals.isEnabled()
        )
        option(m, "Larger\t+", lambda: self.zoom(1))
        option(m, "Smaller\t−", lambda: self.zoom(-1))
        m.addSeparator()
        option(m, "Keep below other windows", self.toggle_below, self.below)
        option(m, "All workspaces", self.toggle_every, self.every).setEnabled(self.x11)
        m.addSeparator()
        option(m, "Profiles…\tP", c.choose_profile).setEnabled(
            self.profile_shortcut.isEnabled()
        )
        option(m, "Playback rate…\tR", c.choose_playback)
        option(m, "Date…\tD", c.choose)
        option(m, "Eclipses…\tE", c.choose_eclipse)
        option(m, "Location…\tL", c.choose_location)
        option(m, "Home\tH", c.home_button.click).setEnabled(c.home_button.isEnabled())
        option(m, "Settings…\tS", c.show_settings)
        option(m, "Help\tF1", c.show_help)
        option(m, "Quit\tCtrl+Q", self.close)
        m.exec(e.globalPos())
        m.deleteLater()

    def closeEvent(self, event):
        if self.clock.help_window:
            self.clock.help_window.close()
        self.save()
        self.clock.settings.setValue("desktop/active", True)
        event.accept()
