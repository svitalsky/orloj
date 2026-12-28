#!/usr/bin/env python3
"""Pražský orloj, a desktop model."""

if __name__ == "__main__":
    from launcher import guard

    try:
        _startup_lock = guard()
    except OSError as exc:
        raise SystemExit(f"Orloj: {exc}") from exc

import os
import backups
import backup_dialog
from contextlib import closing
import sys
import sqlite3
from dataclasses import replace
import chronology
from math import radians
from zoneinfo import ZoneInfo
import unicodedata
from pathlib import Path
import time
from datetime import date, datetime, timedelta
from PySide6.QtCore import (
    QLockFile,
    QStandardPaths,
    Qt,
    QTimer,
    QRectF,
    QUrl,
    QSignalBlocker,
    QEvent,
)
from PySide6.QtGui import (
    QPainter,
    QTextCursor,
    QImage,
    QShortcut,
    QKeySequence,
    QDesktopServices,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QApplication,
    QTextBrowser,
    QWidget,
    QVBoxLayout,
    QFormLayout,
    QFrame,
    QStackedWidget,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QCheckBox,
    QDateEdit,
    QDateTimeEdit,
    QLineEdit,
    QListWidget,
    QSpinBox,
    QDialog,
    QFileDialog,
    QDialogButtonBox,
    QMessageBox,
)
from model import (
    MODELS,
    SKY,
    analemma,
    seasons,
    DEFAULT_GEAR_DATE,
    state,
    index,
    CET,
    polar_status,
)
from list_navigation import connect_search_arrows
from places import HOME, Place, Store, DATABASE
from preferences import Preferences
from profiles import Profile, ProfilesDialog
from location_dialog import LocationDialog
import dials
from saints import ENTRIES, entry
from desktop import (
    Ornament,
    BUBBLE_SECTIONS,
    MAXIMIZED_AXES,
    maximized_axes,
    set_wm_state,
)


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
    horizontal = True
    gothic = False
    layers = dials.Layers()
    trajectory = ()
    mode = 0

    def __init__(self, place=HOME, twilight_bands=False, markings=dials.Markings()):
        super().__init__()
        self.setStyleSheet("background:transparent")
        self.img = dials.photo()
        if self.img.isNull():
            raise RuntimeError("Cannot load manes.jpg beside orloj.py")
        self.cache = {}
        self.markings = markings
        self.set_backdrop(place, twilight_bands)
        self.plate = layer(2400, dials.calendar, self.img)
        self.s = state(datetime.now(CET), place=place)
        self.plate_day = self.s.time.date()

    def set_backdrop(self, place, twilight_bands):
        self.base = layer(
            2000,
            dials.backdrop,
            radians(place.dial_latitude),
            twilight_bands,
            self.markings,
        )
        self.cache.clear()
        self.update()

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            across = self.horizontal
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
                    dials.arms(
                        p,
                        self.s,
                        self.gothic,
                        self.layers,
                        self.trajectory,
                        self.markings,
                    )
                else:
                    dials.frame(p)
                    p.save()
                    p.rotate(index(self.plate_day) * 360 / 365)
                    p.drawImage(box, self.cache[side][1])
                    p.restore()
                    dials.pointer(p, self.img)
                p.restore()


class HelpWindow(QWidget):
    """Independent, non-modal window in every display mode."""

    def __init__(self, clock):
        super().__init__(None, Qt.Window)
        self.settings = clock.settings
        self.x11 = QApplication.platformName() == "xcb"
        self.axes = (False, False)
        self.normal_rect = None
        self.track_timer = QTimer(self)
        self.track_timer.setSingleShot(True)
        self.track_timer.timeout.connect(self.track_geometry)
        self.restore_timer = QTimer(self)
        self.restore_timer.setSingleShot(True)
        self.restore_timer.timeout.connect(self.restore_axes)
        self.setWindowTitle("Pražský orloj — Help")
        self.resize(850, 680)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.headings = {}
        self.reader = QTextBrowser()
        self.reader.setOpenLinks(False)
        self.reader.anchorClicked.connect(self.open_link)
        self.reader.setStyleSheet(
            "QTextBrowser { background: #fcf8ef; color: #172f40;"
            "font: 15px 'DejaVu Sans'; border: none; }"
        )
        self.reader.document().setDocumentMargin(24)
        self.find_box = QLineEdit()
        self.find_box.setPlaceholderText("Find in README…  (Ctrl+F)")
        self.find_box.setClearButtonEnabled(True)
        self.find_count = QLabel()
        self.find_prev = QPushButton("Previous")
        self.find_next = QPushButton("Next")
        bar = QHBoxLayout()
        bar.setContentsMargins(12, 8, 12, 2)
        for widget in (self.find_box, self.find_count, self.find_prev, self.find_next):
            bar.addWidget(widget)
        layout.addLayout(bar)
        layout.addWidget(self.reader)
        self.matches = []
        self.match_index = -1
        self.find_box.textChanged.connect(self.find_text)
        self.find_next.clicked.connect(lambda: self.step_match(1))
        self.find_prev.clicked.connect(lambda: self.step_match(-1))
        self.find_box.returnPressed.connect(lambda: self.step_match(1))
        for key in ("Shift+Return", "Shift+Enter"):
            shortcut = QShortcut(
                QKeySequence(key), self.find_box, activated=lambda: self.step_match(-1)
            )
            shortcut.setContext(Qt.WidgetShortcut)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.focus_find)
        QShortcut(QKeySequence("F3"), self, activated=lambda: self.step_match(1))
        QShortcut(QKeySequence("Shift+F3"), self, activated=lambda: self.step_match(-1))
        self.find_text("")
        self.reader.setFocus()
        QShortcut(QKeySequence("Escape"), self, activated=self.close)
        QShortcut(QKeySequence("Ctrl+Q"), self, activated=clock.quit_clock)
        QShortcut(QKeySequence("F1"), self, activated=clock.show_help)
        try:
            guide = Path(__file__).resolve().with_name("README.md")
            doc = self.reader.document()
            doc.setBaseUrl(QUrl.fromLocalFile(str(guide)))
            self.reader.setMarkdown(guide.read_text(encoding="utf-8"))
            for folder in ("screenshots", "photos"):
                for path in (guide.parent / folder).glob("*.png"):
                    image = QImage(str(path))
                    if not image.isNull():
                        preview = image.scaled(
                            540, 540, Qt.KeepAspectRatio, Qt.SmoothTransformation
                        )
                        doc.addResource(
                            QTextDocument.ImageResource,
                            QUrl.fromLocalFile(str(path)),
                            preview,
                        )
            self.format_guide()
        except (OSError, UnicodeError) as exc:
            self.reader.setPlainText(
                f"Could not read README.md alongside orloj.py.\n\n{exc}"
            )

    def moveEvent(self, event):
        super().moveEvent(event)
        self.track_timer.start(80)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.track_timer.start(80)

    def track_geometry(self):
        if (
            self.normal_rect is None
            or not self.isVisible()
            or self.isMinimized()
            or self.restore_timer.isActive()
        ):
            return
        axes = (self.isMaximized(),) * 2
        if self.x11:
            try:
                axes = maximized_axes(int(self.winId()))
            except Exception:
                pass  # Qt still handles ordinary maximisation without Xlib.
        self.axes = axes
        # A partial maximise leaves the other dimension free to move or resize.
        pos, size = self.normal_rect
        if not axes[0]:
            pos.setX(self.x())
            size.setWidth(self.width())
        if not axes[1]:
            pos.setY(self.y())
            size.setHeight(self.height())

    def prepare_geometry(self, clock):
        self.setWindowState(Qt.WindowNoState)
        saved = self.settings.value("help/window")
        if saved:
            pos = self.settings.value("help/position")
            screen = (QApplication.screenAt(pos) if pos is not None else None) or (
                clock.ornament or clock
            ).screen()
            area = screen.availableGeometry()
            self.resize(
                min(saved["width"], area.width()), min(saved["height"], area.height())
            )
            self.axes = saved["horizontal"], saved["vertical"]
        else:
            self.axes = False, False
        clock.restore_position(self, "help/position")
        self.normal_rect = self.pos(), self.size()

    def restore_axes(self):
        if self.isVisible() and self.x11:
            try:
                for name, enabled in zip(MAXIMIZED_AXES, self.axes):
                    if enabled:
                        set_wm_state(int(self.winId()), name, True)
            except Exception:
                pass  # Keep the restored normal rectangle on unsupported desktops.

    def open_saved(self):
        if all(self.axes):
            self.showMaximized()
        else:
            if self.x11 and any(self.axes):
                # Let the WM map the normal rectangle before requesting one axis.
                self.restore_timer.start(100)
            self.showNormal()

    def save_position(self):
        if not self.isVisible() or self.normal_rect is None:
            return
        self.track_geometry()
        pos, size = self.normal_rect
        with self.settings.transaction():
            self.settings.setValue("help/position", pos)
            self.settings.setValue(
                "help/window",
                dict(
                    width=size.width(),
                    height=size.height(),
                    horizontal=self.axes[0],
                    vertical=self.axes[1],
                ),
            )

    def closeEvent(self, event):
        self.save_position()
        self.restore_timer.stop()
        self.track_timer.stop()
        super().closeEvent(event)

    def focus_find(self):
        self.find_box.setFocus()
        self.find_box.selectAll()

    def find_text(self, text):
        self.matches.clear()
        self.match_index = -1
        cursor = self.reader.textCursor()
        cursor.clearSelection()
        self.reader.setTextCursor(cursor)
        if text:
            query = unicodedata.normalize("NFC", text.casefold())
            strict = any(
                unicodedata.combining(ch) for ch in unicodedata.normalize("NFD", query)
            )
            block = self.reader.document().begin()
            while block.isValid():
                raw = block.text()
                folded = raw.casefold() if strict else search_key(raw)
                pos = folded.find(query)
                if pos >= 0:
                    # Qt indexes UTF-16 units. Folding can expand or drop characters.
                    offsets = []
                    offset = block.position()
                    for char in raw:
                        part = char.casefold() if strict else search_key(char)
                        offsets.extend([offset] * len(part))
                        offset += 2 if ord(char) > 0xFFFF else 1
                    offsets.append(offset)
                    while pos >= 0:
                        self.matches.append((offsets[pos], offsets[pos + len(query)]))
                        pos = folded.find(query, pos + len(query))
                block = block.next()
        for button in (self.find_prev, self.find_next):
            button.setEnabled(bool(self.matches))
        self.find_count.setText("No matches" if text else "")
        self.step_match(1)

    def step_match(self, direction):
        if not self.matches:
            return
        self.match_index = (self.match_index + direction) % len(self.matches)
        start, end = self.matches[self.match_index]
        cursor = QTextCursor(self.reader.document())
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.KeepAnchor)
        self.reader.setTextCursor(cursor)
        self.reader.ensureCursorVisible()
        self.find_count.setText(f"{self.match_index + 1} of {len(self.matches)}")

    def open_link(self, link):
        url = self.reader.document().baseUrl().resolved(link)
        if (
            url.fragment() in self.headings
            and url.toLocalFile() == self.reader.document().baseUrl().toLocalFile()
        ):
            block = self.headings[url.fragment()]
            top = self.reader.document().documentLayout().blockBoundingRect(block).top()
            self.reader.verticalScrollBar().setValue(max(0, int(top) - 12))
            return
        if url.scheme() in ("http", "https") or (
            url.isLocalFile() and url.toLocalFile().endswith(".png")
        ):
            QDesktopServices.openUrl(url)

    def format_guide(self):
        from PySide6.QtGui import QColor, QTextFormat, QTextLength

        block = self.reader.document().begin()
        while block.isValid():
            cursor = QTextCursor(block)
            table = cursor.currentTable()
            fmt = block.blockFormat()
            # Qt's Markdown reader drops links around inline images.
            if block.text() == "\ufffc":
                cursor.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
                image = cursor.charFormat().toImageFormat()
                image.setAnchor(True)
                image.setAnchorHref(image.name())
                if table is not None:
                    image.setWidth(254)
                image.setMaximumWidth(QTextLength(QTextLength.PercentageLength, 100))
                cursor.setCharFormat(image)
                fmt.setAlignment(Qt.AlignCenter)
                cursor.setBlockFormat(fmt)
            if table is None:
                level = fmt.headingLevel()
                if level:
                    slug = "".join(
                        c for c in block.text().lower() if c.isalnum() or c in " -_"
                    ).replace(" ", "-")
                    self.headings.setdefault(slug, block)
                fmt.setTopMargin(16 if level > 1 else 0)
                fmt.setBottomMargin(9)
                if fmt.hasProperty(QTextFormat.BlockCodeLanguage):
                    fmt.setBackground(QColor("#ede7d9"))
                    fmt.setLeftMargin(12)
                cursor.setBlockFormat(fmt)
            block = block.next()


def search_key(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.casefold())
        if not unicodedata.combining(c)
    )


class FeastDialog(QDialog):
    def __init__(self, parent, instant, clock=None):
        super().__init__(parent)
        self.setWindowTitle("Saints and feasts · Mánes calendar")
        self.resize(420, 470)
        self.instant = instant
        self.clock = clock or parent
        current = self.clock.calendar.label(instant.date())
        layout = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by saint or feast…")
        self.search.setClearButtonEnabled(True)
        layout.addWidget(self.search)
        self.results = QListWidget()
        layout.addWidget(self.results)
        self.keys = [search_key(name) for name in ENTRIES]
        row = QHBoxLayout()
        row.addWidget(QLabel("Year"))
        self.year = QSpinBox()
        self.year.setRange(1400, 3000)
        self.year.setValue(current.year)
        row.addWidget(self.year)
        row.addStretch()
        self.status = QLabel()
        row.addWidget(self.status)
        layout.addLayout(row)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.results.itemActivated.connect(
            lambda: self.accept() if self.selected_time() else None
        )
        self.year.valueChanged.connect(self.validate_day)
        self.results.currentRowChanged.connect(self.validate_day)
        self.search.textChanged.connect(self.filter_entries)
        layout.addWidget(self.buttons)
        connect_search_arrows(self.search, self.results)
        self.filter_entries("")
        self.results.setCurrentRow(index(current))
        self.results.scrollToItem(self.results.currentItem())
        self.search.setFocus()

    def filter_entries(self, query):
        words = search_key(query).split()
        self.results.clear()
        # A common year keeps all 365 plate positions aligned after February.
        for i, key in enumerate(self.keys):
            if all(word in key for word in words):
                day = datetime(2001, 1, 1) + timedelta(days=i)
                self.results.addItem(f"{day:%d. %m.}    {ENTRIES[i]}")
                self.results.item(self.results.count() - 1).setData(Qt.UserRole, i)
        self.results.setCurrentRow(0)
        self.validate_day()

    def validate_day(self):
        chosen = self.selected_time()
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(chosen is not None)
        if chosen:
            calendar = self.clock.calendar.system(chosen.date()).name()
            self.status.setText(f"{calendar} · Keep {chosen:%H:%M:%S %Z}")
        else:
            self.status.setText(
                "Date skipped at reform" if self.results.currentItem() else ""
            )

    def selected_time(self):
        if not self.results.currentItem():
            return None
        i = self.results.currentItem().data(Qt.UserRole)
        day = date(2001, 1, 1) + timedelta(days=i)
        actual = self.clock.calendar.resolve(self.year.value(), day.month, day.day)
        if actual:
            return datetime.combine(
                actual, self.instant.time(), tzinfo=self.clock.dial_place(actual).clock
            )


RATES = {
    "Live": None,
    "Paused": 0,
    "× 1": 1,
    "× 60": 60,
    "× 3 600": 3600,
    "Day per N seconds": lambda n: 86400 / n,
    "N days per second": lambda n: 86400 * n,
    "Year / min": 365 * 86400 / 60,
}


def backup_directory():
    # Qt reads user-dirs.dirs even when the shell exports no XDG variables.
    override = os.environ.get("XDG_DOWNLOAD_DIR")
    if override:
        folder = Path(os.path.expandvars(override)).expanduser()
        if folder.is_absolute() and folder.is_dir():
            return str(folder)
    folder = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
    return folder if folder and Path(folder).is_dir() else ""


class Clock(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pražský orloj")
        self.help_window = None
        self.ornament = None
        self.store = Store(DATABASE)
        self.settings = Preferences(self.store.db, backups.DEFAULTS)
        self.setStyleSheet("""
        QWidget {background:#101820;color:#efdbb6;font:14px 'DejaVu Sans'}
        QLabel#time {font:bold 19px 'DejaVu Serif';color:#ffdc95}
        QPushButton,QComboBox,QDateTimeEdit,QSpinBox,QLineEdit {border:1px solid #536069;
          background:#20303b;padding:6px;border-radius:4px}
        QPushButton:hover,QComboBox:hover {background:#384956}
        QPushButton:disabled {color:#77858c;background:#18242b}
        QPushButton:checked {background:#874632}
        """)
        layout = QVBoxLayout(self)
        self.head = QLabel(objectName="time")
        self.info = QLabel()
        self.info.setTextFormat(Qt.PlainText)
        self.info.setWordWrap(True)
        self.head.setTextFormat(Qt.PlainText)
        self.head.setWordWrap(True)
        try:
            self.place = Place.decode(self.settings.value("observer", HOME.encode()))
        except (ValueError, TypeError, KeyError):
            self.place = HOME
        try:
            self.home = Place.decode(self.settings.value("home", HOME.encode()))
        except (ValueError, TypeError, KeyError):
            self.home = HOME
        self.twilight_bands = QCheckBox("Show three twilight shades")
        self.twilight_bands.setChecked(
            self.settings.value("twilightBands", False, type=bool)
        )
        self.marking_boxes = {}
        for key, title in (
            ("show_babylonian", "Show Babylonian hours"),
            ("show_horizon", "Show horizon"),
            ("show_tropics", "Show tropics and equator"),
            ("show_old_czech", "Show Old Czech time ring"),
            ("show_german", "Show standard time ring"),
            ("show_earth", "Show Earth"),
            ("show_twilight", "Show twilight"),
            ("show_night", "Show night"),
        ):
            box = QCheckBox(title)
            box.setChecked(self.settings.value("layers/" + key, True, type=bool))
            box.toggled.connect(lambda checked, k=key: self.change_marking(k, checked))
            self.marking_boxes[key] = box
        markings = dials.Markings(
            **{k: box.isChecked() for k, box in self.marking_boxes.items()}
        )
        self.marking_boxes["show_german"].setToolTip(
            "Also shows the T-ended counterarm when the golden hand is visible."
        )
        self.marking_boxes["show_twilight"].setToolTip(
            "Includes all four Latin inscriptions."
        )
        self.marking_boxes["show_night"].setToolTip(
            "Astronomical night begins 18° below the horizon."
        )
        self.twilight_bands.setEnabled(markings.show_twilight)
        self.twilight_bands.setStyleSheet("QCheckBox:disabled {color:#869399}")
        self.face = Face(self.place, self.twilight_bands.isChecked(), markings)
        self.twilight_bands.toggled.connect(self.change_twilight)
        for item in (self.head, self.face, self.info):
            layout.addWidget(item, 1 if item == self.face else 0)
            if item != self.face:
                item.setAlignment(Qt.AlignCenter)
        self.bar = QWidget()
        row = QHBoxLayout(self.bar)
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
            return c

        button("Date…", self.choose, "Set the dial date and time (D)")
        self.now_button = button("Now", self.live, "Return to live time (N)")
        button("Location…", self.choose_location, "Change location (L)")
        self.home_button = button("Home", lambda: self.set_place(self.home), "")
        self.refresh_home_button()
        self.rate = combo(list(RATES))
        self.rate.setToolTip(
            "Playback speed · Choose Live, pause the clock or change its speed"
        )
        row.addWidget(self.rate)
        self.factor = QSpinBox()
        self.factor.setRange(1, 86400)
        for i, rate in enumerate(RATES.values()):
            if callable(rate):
                self.rate.setItemData(i, 5)
        self.factor.setPrefix("N = ")
        self.factor.setKeyboardTracking(False)
        self.factor.setToolTip("Enter N and press Enter to apply")
        self.factor.installEventFilter(self)
        self.factor.hide()
        row.addWidget(self.factor)
        self.factor.valueChanged.connect(self.change_factor)
        self.model = combo(MODELS)

        def gear_day(key, fallback):
            try:
                day = date.fromisoformat(self.settings.value(key, fallback.isoformat()))
                if date(1400, 1, 1) <= day <= chronology.Calendar(HOME, "Julian").last:
                    return day
            except (ValueError, TypeError):
                pass
            return fallback

        self.default_gear_date = gear_day("defaultGearDate", DEFAULT_GEAR_DATE)
        self.gear_date = gear_day("gearDate", self.default_gear_date)
        self.gear_button = QPushButton()
        self.gear_button.setToolTip(
            "Set the shared start date for both gear models (Ctrl+G)"
        )
        self.gear_button.clicked.connect(self.choose_gear_date)
        self.gear_button.hide()
        self.model.currentTextChanged.connect(
            lambda name: self.gear_button.setVisible(name != SKY)
        )
        self.view = combo(["Both dials", "Astrolabe", "Calendar"])
        self.view.setCurrentIndex(self.settings.value("view", 0, type=int))
        self.arrangement = combo(["Horizontal", "Vertical"])
        self.arrangement.setToolTip("Dial arrangement (A)")
        # Keep saved layout values 1 and 2. Legacy Auto defaults to horizontal.
        self.arrangement.setCurrentIndex(
            int(self.settings.value("layout", 1, type=int) == 2)
        )
        self.numerals = QCheckBox("Gothic outer ring numerals")
        self.numerals.setToolTip(
            "Use Gothic numerals on the Old Czech time ring. Clear for Arabic numerals (G)."
        )
        self.numerals.setChecked(self.settings.value("gothic", True, type=bool))
        old_czech = self.marking_boxes["show_old_czech"]
        self.numerals.setEnabled(old_czech.isChecked())
        self.numerals.setStyleSheet("QCheckBox:disabled {color:#869399}")
        old_czech.toggled.connect(self.numerals.setEnabled)
        self.numerals.toggled.connect(self.change_numerals)
        button("Eclipses…", self.choose_eclipse, "Browse solar and lunar eclipses (E)")
        button("Help", self.show_help, "Open README (F1)")
        self.preferences = QDialog(self)
        self.preferences.setWindowTitle("Settings · Pražský orloj")
        panes = QVBoxLayout(self.preferences)
        panes.setContentsMargins(14, 14, 14, 12)
        panes.setSpacing(12)

        def pane():
            frame = QFrame(objectName="settingsPane")
            frame.setStyleSheet(
                "QFrame#settingsPane {border:1px solid #405461;border-radius:6px}"
            )
            panes.addWidget(frame)
            return frame

        general = QFormLayout(pane())
        general.setContentsMargins(12, 12, 12, 12)
        general.setSpacing(7)
        general.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        profiled = QVBoxLayout(pane())
        profiled.setContentsMargins(12, 14, 12, 14)
        profiled.setSpacing(12)
        self.profile_header = QFormLayout()
        profiled.addLayout(self.profile_header)
        self.profile_header.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        actions = QHBoxLayout()
        profiled.addLayout(actions)
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background:#405461")
        profiled.addWidget(divider)
        tabs = QHBoxLayout()
        tabs.setSpacing(12)
        profiled.addLayout(tabs)
        self.settings_tabs = QListWidget()
        self.settings_tabs.setAccessibleName("Settings tabs")
        self.settings_tabs.setToolTip(
            "Select a settings tab. Use Up and Down to change tabs."
        )
        self.settings_tabs.setStyleSheet("""
            QListWidget {border:0;background:#101820}
            QListWidget::item {padding:10px 9px;border-left:3px solid transparent}
            QListWidget::item:hover {background:#20303b}
            QListWidget::item:selected {background:#2b414e;border-left:3px solid #edc375;color:#ffdf9a}
        """)
        self.settings_tabs.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.settings_pages = QStackedWidget()
        tabs.addWidget(self.settings_tabs)
        tabs.addWidget(self.settings_pages, 1)
        for title, hint in (
            ("Astrolabe mode and rings", "Set the model, calendar and hour rings."),
            ("Desk elements", "Choose the markings and colours on the fixed dial."),
            ("Astrolabe objects", "Choose the moving parts of the astrolabe."),
        ):
            self.settings_tabs.addItem(title)
            self.settings_tabs.item(self.settings_tabs.count() - 1).setToolTip(hint)
            page = QWidget()
            page.setAccessibleName(title)
            self.settings_pages.addWidget(page)
        self.settings_tabs.ensurePolished()
        self.settings_tabs.setWordWrap(True)
        self.settings_tabs.setTextElideMode(Qt.ElideNone)
        # Let the longer first title wrap, keeping the other tabs on one line.
        self.settings_tabs.setFixedWidth(
            max(
                self.settings_tabs.sizeHintForIndex(
                    self.settings_tabs.model().index(i, 0)
                ).width()
                for i in (1, 2)
            )
            + 10
        )
        self.settings_tabs.currentRowChanged.connect(
            self.settings_pages.setCurrentIndex
        )
        self.settings_tabs.setCurrentRow(0)
        form = self.mode_form = QFormLayout(self.settings_pages.widget(0))
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(9)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.profile_picker = combo([])
        self.profile_picker.setToolTip("Load a saved profile immediately")
        self.profile_picker.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.profile_picker.currentIndexChanged.connect(self.pick_profile)
        self.profile_values = {}
        self.profile_header.addRow("Profile", self.profile_picker)
        self.profile_header.setRowVisible(self.profile_picker, False)
        self.window_mode = combo(["Standard", "Desktop ornament"])
        self.window_mode.setToolTip(
            "Switch between the standard window and desktop ornament (O)"
        )
        self.window_mode.activated.connect(self.select_window_mode)
        self.view.setToolTip(
            "Choose both dials, the astrolabe alone or the calendar alone (V)."
        )
        general.addRow("Window mode", self.window_mode)
        general.addRow("View dials", self.view)
        general.addRow("Arrangement", self.arrangement)
        self.model.setToolTip(
            "Sky calculates astronomical positions. Medieval gears uses the original ratios. Modern gears includes the 1866 lunar correction."
        )
        form.addRow("Model", self.model)
        form.setWidget(form.rowCount(), QFormLayout.FieldRole, self.gear_button)
        self.calendar_mode = combo(chronology.MODES)
        self.calendar_mode.setCurrentText(
            self.settings.value("calendarMode", "Automatic")
        )
        self.calendar_mode.setToolTip(
            "Choose a calendar or let the location determine the historical reform date."
        )
        form.addRow("Calendar", self.calendar_mode)
        self.reform_date = QDateEdit()
        self.reform_date.setDisplayFormat("dd.MM.yyyy")
        self.reform_date.setCalendarPopup(True)
        self.reform_date.setDateRange(date(1401, 1, 1), date(3000, 12, 31))
        try:
            reform = date.fromisoformat(
                self.settings.value("firstGregorian", "1582-10-15")
            )
        except (ValueError, TypeError):
            reform = date(1582, 10, 15)
        self.reform_date.setDate(reform)
        self.reform_date.setToolTip(
            "Choose the first date that uses the Gregorian calendar."
        )
        form.addRow("First Gregorian day", self.reform_date)
        self.reform_note = QLabel()
        self.reform_note.setToolTip(
            "The last Julian date and the first Gregorian date for this calendar."
        )
        self.reform_note.setStyleSheet("color:#b4cbd0;font-size:12px")
        form.addRow(self.reform_note)
        self.auto_time = QCheckBox("Automatic dial time")
        self.auto_time.setChecked(
            self.settings.value("automaticDialTime", False, type=bool)
        )
        self.auto_time.setToolTip(
            "Use local mean solar time before 1880 and the location’s Dial time from 1880 onwards."
        )
        form.addRow(self.auto_time)
        self.calendar_mode.currentTextChanged.connect(self.history_changed)
        self.reform_date.dateChanged.connect(self.history_changed)
        self.auto_time.toggled.connect(self.history_changed)
        self.configure_history()
        form.addRow(self.marking_boxes["show_old_czech"])
        form.addRow(self.numerals)
        form.addRow(self.marking_boxes["show_german"])
        self.planets = QCheckBox("Show planets on the zodiac")
        self.planets.setChecked(self.settings.value("showPlanets", False, type=bool))
        self.planets.toggled.connect(self.change_planets)
        self.layer_boxes = {}
        for name, title in (
            ("sun", "Show Sun"),
            ("moon", "Show Moon"),
            ("hand", "Show hand"),
            ("zodiac", "Show zodiac ring"),
            ("show_star", "Show bar with star"),
            ("show_outer_zodiac", "Show outer zodiac ring"),
        ):
            box = QCheckBox(title)
            box.setChecked(self.settings.value("layers/" + name, True, type=bool))
            box.toggled.connect(
                lambda checked, key=name: self.change_layer(key, checked)
            )
            self.layer_boxes[name] = box
        self.small_sun = QCheckBox("Small Sun")
        self.small_sun.setChecked(
            self.settings.value("layers/small_sun", False, type=bool)
        )
        self.small_sun.setEnabled(self.layer_boxes["sun"].isChecked())
        self.small_sun.setStyleSheet("QCheckBox:disabled {color:#869399}")
        self.small_sun.setToolTip("Use the small golden dot even without the analemma.")
        self.small_sun.toggled.connect(
            lambda checked: self.change_layer("small_sun", checked)
        )
        self.layer_boxes["sun"].toggled.connect(self.small_sun.setEnabled)
        self.layer_boxes["hand"].setToolTip(
            "The T-ended counterarm appears only with the standard time ring."
        )
        self.layer_boxes["zodiac"].setToolTip(
            "Hiding the zodiac also hides the star bar, outer zodiac ring and planets."
        )
        self.layer_boxes["show_outer_zodiac"].setToolTip(
            "Tick marks divide each zodiac sign into six equal parts."
        )
        self.face.layers = dials.Layers(
            small_sun=self.small_sun.isChecked(),
            **{key: box.isChecked() for key, box in self.layer_boxes.items()},
        )
        zodiac = self.layer_boxes["zodiac"]
        for dependent in (
            self.layer_boxes["show_star"],
            self.layer_boxes["show_outer_zodiac"],
            self.planets,
        ):
            dependent.setEnabled(zodiac.isChecked())
            dependent.setStyleSheet("QCheckBox:disabled {color:#869399}")
            zodiac.toggled.connect(dependent.setEnabled)
        self.planets.setToolTip(
            "Planets are visible only when the zodiac ring is shown."
        )
        self.analemma = QCheckBox("Show analemma when paused (Sky model)")
        self.analemma.setChecked(self.settings.value("showAnalemma", False, type=bool))
        self.analemma.setToolTip(
            "Trace the Sun at 24-hour intervals for a year. Hide the Sun to see the entire curve."
        )
        self.analemma.toggled.connect(self.change_analemma)
        for name, tip in {
            "show_tropics": "Draw the two tropics and the celestial equator.",
            "show_horizon": "Draw the horizon and shade the area below it where twilight or night is hidden.",
            "show_babylonian": "Divide daylight into twelve unequal hours with curves and numerals.",
            "show_earth": "Draw the central globe and its grid.",
            "show_old_czech": "Show the rotating 24-hour scale that counts from sunset.",
        }.items():
            self.marking_boxes[name].setToolTip(tip)
        self.twilight_bands.setToolTip(
            "Distinguish civil, nautical and astronomical twilight by colour."
        )
        self.layer_boxes["sun"].setToolTip(
            "Show the Sun independently of the golden hand."
        )
        self.layer_boxes["moon"].setToolTip(
            "Show the Moon, its phase and its supporting bar."
        )
        self.layer_boxes["show_star"].setToolTip(
            "Show the star time pointer when the zodiac ring is visible."
        )

        def checks(index, controls):
            layout = QVBoxLayout(self.settings_pages.widget(index))
            layout.setContentsMargins(0, 4, 0, 0)
            layout.setSpacing(10)
            for box in controls:
                layout.addWidget(box)
            layout.addStretch()

        marks = self.marking_boxes
        checks(
            1,
            (
                marks["show_tropics"],
                marks["show_horizon"],
                marks["show_babylonian"],
                marks["show_twilight"],
                self.twilight_bands,
                marks["show_night"],
                marks["show_earth"],
                self.analemma,
            ),
        )
        objects = self.layer_boxes
        checks(
            2,
            (
                objects["hand"],
                objects["sun"],
                self.small_sun,
                objects["moon"],
                objects["zodiac"],
                objects["show_star"],
                objects["show_outer_zodiac"],
                self.planets,
            ),
        )
        self.info_dialog = QDialog(self.preferences)
        self.info_dialog.setWindowTitle("Info bubble sections")
        sections = QVBoxLayout(self.info_dialog)
        sections.setContentsMargins(18, 18, 18, 16)
        sections.setSpacing(12)
        self.info_boxes = {}
        for key, (title, names) in BUBBLE_SECTIONS.items():
            box = QCheckBox(title)
            box.setToolTip(", ".join(names))
            box.setChecked(self.settings.value("desktop/" + key, True, type=bool))
            box.toggled.connect(
                lambda checked, k=key: self.settings.setValue("desktop/" + k, checked)
            )
            self.info_boxes[key] = box
            sections.addWidget(box)
        note = QLabel("The header is always visible.")
        note.setStyleSheet("color:#b4cbd0")
        sections.addWidget(note)
        done = QDialogButtonBox(QDialogButtonBox.Close)
        done.rejected.connect(self.info_dialog.close)
        sections.addWidget(done)
        self.info_button = QPushButton("Info bubble sections")
        self.info_button.setAutoDefault(False)
        self.info_button.clicked.connect(self.info_dialog.exec)
        self.ornament_arrows = QCheckBox("Enable Left/Right keys in ornament mode")
        self.ornament_arrows.setToolTip(
            "Step back or forward by one day and pause playback."
        )
        self.ornament_arrows.setChecked(
            self.settings.value("desktop/dayKeys", False, type=bool)
        )
        self.ornament_arrows.toggled.connect(
            lambda enabled: self.settings.setValue("desktop/dayKeys", enabled)
        )
        self.info_timeout = QSpinBox()
        self.info_timeout.setRange(0, 3600)
        self.info_timeout.setSuffix(" s")
        self.info_timeout.setSpecialValueText("Until dismissed")
        self.info_timeout.setValue(
            self.settings.value("desktop/infoTimeout", 10, type=int)
        )
        self.info_timeout.valueChanged.connect(
            lambda seconds: self.settings.setValue("desktop/infoTimeout", seconds)
        )
        self.info_timeout.setToolTip(
            "Seconds before either bubble (I or M) closes. Set to 0 to keep it open until dismissed."
        )
        general.addRow("Info bubble timeout", self.info_timeout)
        general.addRow(self.ornament_arrows)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.button(QDialogButtonBox.Close).setToolTip(
            "Close Settings and keep your changes (Esc)."
        )
        done.button(QDialogButtonBox.Close).setToolTip(
            "Return to Settings and keep your section choices."
        )
        self.defaults_button = QPushButton("Defaults…")
        self.defaults_button.setAutoDefault(False)
        self.defaults_button.setToolTip(
            "Restore model, calendar, automatic dial time, astrolabe and info bubble sections."
        )
        self.defaults_button.clicked.connect(self.restore_defaults)
        self.profiles_button = QPushButton("Profiles…")
        self.profiles_button.setToolTip(
            "Save, update, load, rename or delete a settings profile."
        )
        self.info_button.setToolTip(
            "Choose which sections appear in the ornament’s info bubble (I)."
        )
        for action in (self.profiles_button, self.defaults_button, self.info_button):
            actions.addWidget(action, 1)
        self.profiles_button.setAutoDefault(False)
        self.profiles_button.clicked.connect(self.show_profiles)
        close.rejected.connect(self.preferences.close)
        self.pending_import = None
        footer = QHBoxLayout()
        self.export_button = QPushButton("Export…")
        self.import_button = QPushButton("Import…")
        for button_widget, tip, handler in (
            (
                self.export_button,
                "Export all data, profiles only, or saved locations and categories.",
                self.export_data,
            ),
            (
                self.import_button,
                "Add or replace saved data from an Orloj ZIP file.",
                self.import_data,
            ),
        ):
            button_widget.setAutoDefault(False)
            button_widget.setToolTip(tip)
            button_widget.clicked.connect(handler)
            footer.addWidget(button_widget)
        footer.addStretch()
        footer.addWidget(close)
        panes.addLayout(footer)
        self.settings_button = button("⚙", self.show_settings, "Settings (S)")
        self.settings_button.setAccessibleName("Settings")
        self.settings_button.setStyleSheet(
            "QPushButton {font: 23px 'DejaVu Sans'; padding: 1px 9px}"
        )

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
            ("H", self.home_button.click),
            ("Space", self.pause),
            ("D", self.choose),
            ("E", self.choose_eclipse),
            ("L", self.choose_location),
            ("F", self.choose_feast),
            ("Right", lambda: self.step(1)),
            ("Left", lambda: self.step(-1)),
            ("F11", self.full),
            ("T", self.toggle_text),
            ("G", self.cycle_gothic),
            ("Ctrl+G", self.choose_gear_date),
            ("O", self.toggle_desktop),
            ("S", self.show_settings),
            ("A", self.cycle_layout),
            ("Escape", self.normal),
            ("Ctrl+Q", self.close),
            ("F1", self.show_help),
            ("V", self.cycle_view),
        ]:
            QShortcut(QKeySequence(key), self, activated=fn)
        self.resize(1120, 720)
        if self.settings.contains("geometry"):
            self.restoreGeometry(self.settings.value("geometry"))
        self.change(0)
        for control in (self.model, self.calendar_mode):
            control.currentIndexChanged.connect(self.check_profile)
        self.numerals.toggled.connect(self.check_profile)
        self.reform_date.dateChanged.connect(self.check_profile)
        for box in (
            self.auto_time,
            self.small_sun,
            self.planets,
            self.twilight_bands,
            self.analemma,
            *self.layer_boxes.values(),
            *self.marking_boxes.values(),
            *self.info_boxes.values(),
        ):
            box.toggled.connect(self.check_profile)
        self.profile_shortcut = self.make_profile_shortcut(self)
        self.refresh_profiles(startup=True)

    def remember_profile(self):
        name = self.profile_picker.currentText()
        if name:
            self.settings.setValue("selectedProfile", name)
        else:
            self.settings.remove("selectedProfile")

    def check_profile(self):
        picker = self.profile_picker
        if (
            not picker.signalsBlocked()
            and picker.currentIndex() >= 0
            and self.current_profile() != self.profile_values[picker.currentData()]
        ):
            picker.setCurrentIndex(-1)

    def restore_selection(self, rows, name, *, startup=False):
        selected_id = next((r["id"] for r in rows if r["name"] == name), None)
        self.fill_profiles(rows, selected_id, startup=startup)

    def fill_profiles(self, rows, selected_id, *, startup=False):
        picker = self.profile_picker
        self.profile_values.clear()
        with QSignalBlocker(picker):
            picker.clear()
            for row in rows:
                try:
                    value = Profile.decode(row["settings"])
                except (ValueError, TypeError):
                    # Damaged entries remain accessible through Profiles… for repair.
                    continue
                self.profile_values[row["id"]] = value
                picker.addItem(row["name"], row["id"])
            picker.setCurrentIndex(
                picker.findData(selected_id) if selected_id is not None else -1
            )
        available = picker.count() > 0
        self.profile_header.setRowVisible(picker, available)
        self.profile_shortcut.setEnabled(available)
        if self.ornament:
            self.ornament.profile_shortcut.setEnabled(available)
        if startup and picker.currentIndex() >= 0:
            # The model is normally session-only. Restore it only for a matching profile.
            saved = self.profile_values[picker.currentData()]
            if replace(self.current_profile(), model=saved.model) == saved:
                self.model.setCurrentText(saved.model)
        self.check_profile()
        self.remember_profile()

    def pick_profile(self, index):
        if index >= 0:
            with QSignalBlocker(self.profile_picker):
                self.apply_profile(
                    self.profile_values[self.profile_picker.itemData(index)]
                )
            self.check_profile()
        self.remember_profile()

    def restore_defaults(self):
        if (
            QMessageBox.question(
                self.preferences,
                "Restore defaults",
                "Restore the model, calendar, automatic dial time, astrolabe and info bubble sections, "
                "including the shared gear start date and custom reform date?\n\n"
                "Window mode, view dials, arrangement, ornament arrow keys and info bubble timeout will stay unchanged.",
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            != QMessageBox.Yes
        ):
            return

        self.apply_profile(Profile(gear_date=self.default_gear_date.isoformat()))

    def current_profile(self):
        return Profile(
            model=self.model.currentText(),
            gear_date=self.gear_date.isoformat(),
            calendar=self.calendar_mode.currentText(),
            reform_date=self.reform_date.date().toPython().isoformat(),
            automatic_time=self.auto_time.isChecked(),
            numerals="Gothic" if self.numerals.isChecked() else "Arabic",
            small_sun=self.small_sun.isChecked(),
            planets=self.planets.isChecked(),
            twilight=self.twilight_bands.isChecked(),
            analemma=self.analemma.isChecked(),
            **{name: box.isChecked() for name, box in self.layer_boxes.items()},
            **{name: box.isChecked() for name, box in self.info_boxes.items()},
            **{name: box.isChecked() for name, box in self.marking_boxes.items()},
        )

    def apply_profile(self, profile):
        with self.settings.transaction():
            self._apply_profile(profile)

    def _apply_profile(self, profile):
        self.gear_date = date.fromisoformat(profile.gear_date)
        self.settings.setValue("gearDate", profile.gear_date)
        self.model.setCurrentText(profile.model)
        # Keep the existing calendar active until all related controls agree.
        with QSignalBlocker(self.calendar_mode), QSignalBlocker(
            self.reform_date
        ), QSignalBlocker(self.auto_time):
            self.calendar_mode.setCurrentText(profile.calendar)
            self.reform_date.setDate(date.fromisoformat(profile.reform_date))
            self.auto_time.setChecked(profile.automatic_time)
        self.numerals.setChecked(profile.numerals == "Gothic")
        self.analemma.setChecked(profile.analemma)
        self.planets.setChecked(profile.planets)
        self.twilight_bands.setChecked(profile.twilight)
        self.small_sun.setChecked(profile.small_sun)
        for name, box in self.layer_boxes.items():
            box.setChecked(getattr(profile, name))
        for name, box in self.marking_boxes.items():
            box.setChecked(getattr(profile, name))
        for name, box in self.info_boxes.items():
            box.setChecked(getattr(profile, name))
        self.history_changed()
        self.check_profile()

    def make_profile_shortcut(self, owner):
        shortcut = QShortcut(QKeySequence("P"), owner, activated=self.choose_profile)
        shortcut.setAutoRepeat(False)
        shortcut.setEnabled(bool(self.profile_picker.count()))
        return shortcut

    def choose_profile(self):
        picker = self.profile_picker
        if not picker.count():
            return
        original = self.current_profile()
        index = picker.currentIndex()
        owner = self.ornament or self
        dialog = QDialog(owner)
        dialog.setWindowTitle("Profiles · Pražský orloj")
        dialog.setStyleSheet(self.styleSheet())
        layout = QVBoxLayout(dialog)
        items = QListWidget()
        items.setAccessibleName("Profiles")
        items.setStyleSheet(
            "QListWidget {background:#0b141c; border:1px solid #536069}"
            "QListWidget::item {padding:5px}"
            "QListWidget::item:selected {background:#865032;color:white}"
        )
        items.addItems([picker.itemText(i) for i in range(picker.count())])
        layout.addWidget(items)
        items.setCurrentRow(max(index, 0))
        items.setFocus()
        items.currentRowChanged.connect(picker.setCurrentIndex)
        items.itemDoubleClicked.connect(dialog.accept)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            picker.setCurrentIndex(items.currentRow())
        elif picker.currentIndex() != index:
            # An unnamed combination cannot be restored by selecting a row.
            if index < 0:
                self.apply_profile(original)
            picker.setCurrentIndex(index)
        dialog.deleteLater()
        owner.activateWindow()

    def show_profiles(self):
        try:
            dialog = ProfilesDialog(
                self.preferences, self.store, self.current_profile()
            )
            selected_id = self.profile_picker.currentData()
            if selected_id is not None:
                dialog.reload(selected_id)
            if dialog.exec():
                selected_id = dialog.rows[dialog.items.currentRow()]["id"]
                self.apply_profile(dialog.selected)
            elif dialog.saved_id is not None:
                selected_id = dialog.saved_id
            self.fill_profiles(dialog.rows, selected_id)
            dialog.deleteLater()
        except (sqlite3.Error, OSError, ValueError, TypeError, KeyError) as exc:
            QMessageBox.warning(self.preferences, "Cannot open profiles", str(exc))

    def update_gear_button(self):
        stamp = self.calendar.label(self.gear_date).text()
        self.gear_button.setText(f"Start date · {stamp}…")

    def configure_history(self):
        mode = self.calendar_mode.currentText()
        self.calendar = chronology.Calendar(
            self.place, mode, self.reform_date.date().toPython()
        )
        self.mode_form.setRowVisible(self.reform_date, mode == "Custom reform")
        self.reform_note.setText(self.calendar.transition())
        self.update_gear_button()
        self.standard_place = replace(self.place, mode=0)
        self.solar_place = replace(self.place, mode=2)

    def history_changed(self):
        self.settings.setValue("calendarMode", self.calendar_mode.currentText())
        self.settings.setValue(
            "firstGregorian", self.reform_date.date().toPython().isoformat()
        )
        self.settings.setValue("automaticDialTime", self.auto_time.isChecked())
        self.configure_history()
        self.refresh()

    def dial_place(self, day):
        if self.auto_time.isChecked() and day < self.calendar.standard_from:
            return self.solar_place
        return self.place

    def dial_now(self):
        t = self.place.wall(self.now())
        dial = self.dial_place(t.date())
        return dial, dial.wall(t)

    def select_window_mode(self, index):
        if index != int(self.ornament is not None):
            self.preferences.accept()

    def export_data(self):
        scope = backup_dialog.choose_export(self.preferences)
        if not scope:
            return
        filename = {
            backups.ALL: "Orloj-data.zip",
            backups.PROFILES: "Orloj-profiles.zip",
            backups.LOCATIONS: "Orloj-locations.zip",
        }[scope]
        path, _ = QFileDialog.getSaveFileName(
            self.preferences,
            "Export Orloj data",
            os.path.join(backup_directory(), filename),
            "ZIP archives (*.zip)",
        )
        if not path:
            return
        target = Path(path)
        if target.suffix.lower() != ".zip":
            target = Path(path + ".zip")
            if (
                target.exists()
                and QMessageBox.question(
                    self.preferences,
                    "Replace backup?",
                    f"Replace {target.name}?",
                    QMessageBox.Yes | QMessageBox.Cancel,
                    QMessageBox.Cancel,
                )
                != QMessageBox.Yes
            ):
                return
        try:
            if self.preferences.isVisible():
                self.settings.setValue("settings/position", self.preferences.pos())
            if self.help_window:
                self.help_window.save_position()
            backups.write_backup(target, self.settings, self.store, scope)
        except Exception as exc:
            QMessageBox.warning(self.preferences, "Export failed", str(exc))

    def import_data(self):
        path, _ = QFileDialog.getOpenFileName(
            self.preferences,
            "Import Orloj data",
            backup_directory(),
            "ZIP archives (*.zip)",
        )
        if not path:
            return
        try:
            backup = backups.read_backup(path)
        except Exception as exc:
            QMessageBox.warning(self.preferences, "Cannot read Orloj backup", str(exc))
            return
        try:
            self.pending_import = backup_dialog.choose_import(
                self.preferences, self, backup
            )
        except Exception as exc:
            QMessageBox.warning(self.preferences, "Cannot prepare import", str(exc))
        finally:
            if self.pending_import is None:
                backup.stage.db.close()
        if self.pending_import is None:
            return
        # Applying a window mode can destroy the owner of the modal dialog.
        self.preferences.accept()

    def finish_import(self):
        backup, self.pending_import = self.pending_import, None
        try:
            with closing(backup.stage.db):
                backups.restore(self, self.store, backup)
        except Exception as exc:
            QMessageBox.warning(self.ornament or self, "Import failed", str(exc))
            return
        QMessageBox.information(
            self.ornament or self,
            "Import complete",
            "The selected data has been imported.",
        )

    def refresh_profiles(self, *, startup=False):
        try:
            rows = self.store.profiles()
        except sqlite3.Error as exc:
            print(f"Orloj: cannot list profiles: {exc}", file=sys.stderr)
            return
        if startup:
            self.restore_selection(
                rows, self.settings.value("selectedProfile", "", type=str), startup=True
            )
        else:
            self.fill_profiles(rows, self.profile_picker.currentData())

    def restore_position(self, window, key):
        pos = self.settings.value(key)
        if pos is None:
            return
        # A removed monitor or changed resolution can strand the title bar.
        screen = QApplication.screenAt(pos)
        if screen and screen.availableGeometry().adjusted(0, 0, -80, -24).contains(pos):
            window.move(pos)
        else:
            area = (self.ornament or self).screen().availableGeometry()
            size = window.sizeHint() if isinstance(window, QDialog) else window.size()
            window.move(
                area.x() + max(0, (area.width() - size.width()) // 2),
                area.y() + max(0, (area.height() - size.height()) // 2),
            )

    def show_settings(self):
        self.refresh_profiles()
        owner = self.ornament or self
        dialog = self.preferences
        self.window_mode.setCurrentIndex(int(self.ornament is not None))
        if owner is not self:
            dialog.setParent(owner, dialog.windowFlags())
            dialog.setStyleSheet(self.styleSheet())
        # Reparenting for ornament mode resets the window position.
        self.restore_position(dialog, "settings/position")
        result = dialog.exec()
        self.settings.setValue("settings/position", dialog.pos())
        # The ornament is destroyed when returning to the standard window.
        if owner is not self:
            dialog.setParent(self, dialog.windowFlags())
            dialog.setStyleSheet("")
        if self.pending_import is not None:
            self.finish_import()
        elif result and self.window_mode.currentIndex() != int(
            self.ornament is not None
        ):
            self.toggle_desktop()
        else:
            owner.activateWindow()

    def quit_clock(self):
        (self.ornament or self).close()

    def show_help(self):
        owner = self.ornament or self
        if self.help_window is None:
            self.help_window = HelpWindow(self)
            area = owner.screen().availableGeometry()
            self.help_window.resize(
                min(850, int(area.width() * 0.92)), min(680, int(area.height() * 0.85))
            )
            self.help_window.move(area.center() - self.help_window.rect().center())
        window = self.help_window
        if not window.isVisible():
            window.prepare_geometry(self)
        # A transient relationship keeps Help visible over full-screen X11 windows.
        window.winId()
        window.windowHandle().setTransientParent(
            self.windowHandle() if self.isFullScreen() else None
        )
        if not window.isVisible():
            window.open_saved()
        elif window.isMinimized():
            window.setWindowState(window.windowState() & ~Qt.WindowMinimized)
        window.raise_()
        window.activateWindow()

    def cycle_layout(self):
        self.arrangement.setCurrentIndex(1 - self.arrangement.currentIndex())

    def cycle_view(self):
        self.view.setCurrentIndex((self.view.currentIndex() + 1) % 3)

    def cycle_gothic(self):
        self.numerals.click()

    def layout_changed(self):
        self.settings.setValue("layout", self.arrangement.currentIndex() + 1)
        self.settings.setValue("view", self.view.currentIndex())
        self.face.horizontal = self.arrangement.currentIndex() == 0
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
        elapsed = (time.monotonic() - self.start) * self.speed
        # A long delay at the fastest rate could exceed datetime.max.
        limit = datetime(3001, 2, 1, tzinfo=CET)
        if elapsed >= (limit - self.anchor).total_seconds():
            return limit
        return self.anchor + timedelta(seconds=elapsed)

    def eventFilter(self, obj, event):
        # The spin box editor consumes Space before the window shortcut.
        if (
            obj is self.factor
            and event.type() == QEvent.KeyPress
            and event.key() == Qt.Key_Space
        ):
            self.factor.interpretText()
            self.pause()
            return True
        return super().eventFilter(obj, event)

    def change_factor(self, n):
        i = self.rate.currentIndex()
        if callable(RATES[self.rate.itemText(i)]):
            self.rate.setItemData(i, n)
            self.change(i)

    def change(self, i):
        self.now_button.setEnabled(i != 0)
        if i != 1:
            self.previous = i
        self.anchor = self.now()
        self.start = time.monotonic()
        rate = RATES[self.rate.itemText(i)]
        custom = callable(rate)
        self.factor.setVisible(custom)
        if custom:
            n = self.rate.itemData(i)
            with QSignalBlocker(self.factor):
                self.factor.setValue(n)
            self.speed = rate(n)
        else:
            self.speed = rate
        self.timer.start(1000 if i < 3 else 50)
        self.refresh()

    def freeze(self, t):
        self.rate.setCurrentIndex(1)
        self.anchor = t.astimezone(CET)
        self.refresh()

    def step(self, d):
        self.freeze(self.now() + timedelta(days=d))

    def pause(self):
        if self.ornament is not None and self.speed is None:
            return
        if self.speed == 0:
            self.rate.setCurrentIndex(self.previous or 2)
        else:
            self.rate.setCurrentIndex(1)

    previous = 0

    def live(self):
        self.rate.setCurrentIndex(0)
        self.refresh()

    def choose_playback(self):
        dialog = QDialog(self.ornament or self)
        dialog.setWindowTitle("Playback rate · Pražský orloj")
        dialog.setStyleSheet(self.styleSheet())
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        layout.setSizeConstraint(QVBoxLayout.SetFixedSize)
        row = QHBoxLayout()
        layout.addLayout(row)
        mode = QComboBox()
        mode.setAccessibleName("Playback mode")
        for i in range(self.rate.count()):
            mode.addItem(self.rate.itemText(i), self.rate.itemData(i))
        mode.setCurrentIndex(self.rate.currentIndex())
        row.addWidget(mode)
        factor = QSpinBox()
        factor.setAccessibleName("N")
        factor.setRange(self.factor.minimum(), self.factor.maximum())
        factor.setPrefix(self.factor.prefix())
        row.addWidget(factor)

        def select_mode(i):
            n = mode.itemData(i)
            factor.setVisible(n is not None)
            if n is not None:
                with QSignalBlocker(factor):
                    factor.setValue(n)

        mode.currentIndexChanged.connect(select_mode)
        factor.valueChanged.connect(lambda n: mode.setItemData(mode.currentIndex(), n))
        select_mode(mode.currentIndex())
        arrows = QCheckBox("Enable Left/Right keys")
        arrows.setToolTip(self.ornament_arrows.toolTip())
        arrows.setChecked(self.ornament_arrows.isChecked())
        layout.addWidget(arrows)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            self.ornament_arrows.setChecked(arrows.isChecked())
            i = mode.currentIndex()
            if mode.itemData(i) is not None:
                factor.interpretText()
                self.rate.setItemData(i, factor.value())
            if i != self.rate.currentIndex():
                self.rate.setCurrentIndex(i)
            elif mode.itemData(i) is not None:
                self.factor.setValue(factor.value())
        dialog.deleteLater()
        if self.ornament:
            self.ornament.activateWindow()

    def choose_eclipse(self):
        from eclipse_dialog import EclipseDialog

        dialog = EclipseDialog(self)
        self.restore_position(dialog, "eclipses/position")
        dialog.exec()
        self.settings.setValue("eclipses/position", dialog.pos())
        dialog.deleteLater()

    def choose_location(self):
        try:
            dialog = LocationDialog(self.ornament or self, self.place)
        except (sqlite3.Error, OSError, ValueError, TypeError, KeyError) as exc:
            QMessageBox.warning(
                self.ornament or self,
                "Cannot open locations",
                f"Check the locations directory and any legacy custom.json file.\n{exc}",
            )
            return
        if dialog.exec():
            self.set_place(dialog.place)
        dialog.deleteLater()

    def refresh_home_button(self):
        self.home_button.setToolTip(f"Return to {self.home.name} (H)")
        self.home_button.setEnabled(self.place != self.home)

    def set_home(self, place):
        self.home = place
        self.settings.setValue("home", place.encode())
        self.refresh_home_button()

    def set_place(self, place):
        if self.place.dial_latitude != place.dial_latitude:
            self.face.set_backdrop(place, self.twilight_bands.isChecked())
        self.place = place
        self.configure_history()
        self.refresh_home_button()
        self.settings.setValue("observer", place.encode())
        self.refresh()
        if self.ornament:
            self.ornament.fit()

    def choose_gear_date(self):

        dialog = QDialog(self.preferences if self.preferences.isVisible() else self)
        dialog.setWindowTitle("Gear models · Start date")
        layout = QVBoxLayout(dialog)
        hint = QLabel(
            "Both gear models start with the Sky positions of the zodiac and Moon and the Sky lunar phase at midnight on this date, in dial time."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        field = QDateEdit()
        field.setDisplayFormat("dd.MM.yyyy")
        layout.addWidget(field)
        status = QLabel()
        status.setWordWrap(True)
        layout.addWidget(status)
        default_label = QLabel()
        layout.addWidget(default_label)

        shortcuts = QHBoxLayout()
        layout.addLayout(shortcuts)
        set_default = QPushButton("Set default")
        use_default = QPushButton("Use default")
        dial_date = QPushButton("Dial date")
        for button in (set_default, use_default, dial_date):
            button.setAutoDefault(False)
            shortcuts.addWidget(button)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        actions.addStretch()
        cancel = QPushButton("Cancel")
        cancel.setAutoDefault(False)
        ok = QPushButton("OK")
        ok.setDefault(True)
        ok.setMinimumWidth(cancel.sizeHint().width())
        actions.addWidget(cancel)
        actions.addWidget(ok)

        dates = chronology.DateField(
            field,
            self.calendar,
            status,
            ok,
            lambda day: self.dial_place(day).clock,
        )

        def show_date(day):
            dates.set(day)
            set_default.setEnabled(ok.isEnabled())

        def set_default_day(day):
            nonlocal default_day
            default_day = day
            default_label.setText("Default: " + self.calendar.label(day).text())

        default_day = self.default_gear_date
        set_default_day(default_day)
        show_date(self.gear_date)
        field.dateChanged.connect(lambda: set_default.setEnabled(ok.isEnabled()))
        set_default.clicked.connect(lambda: set_default_day(field.date().toPython()))
        use_default.clicked.connect(lambda: show_date(default_day))
        dial_date.clicked.connect(lambda: show_date(self.face.s.time.date()))
        ok.clicked.connect(dialog.accept)
        cancel.clicked.connect(dialog.reject)
        if dialog.exec():
            self.default_gear_date = default_day
            self.settings.setValue("defaultGearDate", default_day.isoformat())
            self.gear_date = field.date().toPython()
            self.update_gear_button()
            self.check_profile()
            self.settings.setValue("gearDate", self.gear_date.isoformat())
            self.refresh()
        dialog.deleteLater()

    def pick_feast(self, parent, instant):
        dialog = FeastDialog(parent, instant, self)
        try:
            if dialog.exec() and dialog.results.currentRow() >= 0:
                return dialog.selected_time()
        finally:
            dialog.deleteLater()

    def choose_feast(self):
        chosen = self.pick_feast(self, self.dial_now()[1])
        if chosen is not None:
            self.freeze(chosen)

    def choose(self):
        dialog = QDialog(self.ornament or self)
        dialog.setWindowTitle(f"Date and time · {self.place.name}")
        layout = QVBoxLayout(dialog)
        _, t = self.dial_now()

        class DialDateEdit(QDateTimeEdit):
            def keyPressEvent(self, event):
                # Qt's spin editor can consume letter shortcuts while editing.
                if event.key() == Qt.Key_F and not event.modifiers():
                    event.accept()
                    from_feast()
                    return
                super().keyPressEvent(event)

        edit = DialDateEdit()
        from PySide6.QtCore import QTime

        edit.setDisplayFormat("dd.MM.yyyy   HH:mm:ss")
        layout.addWidget(edit)
        status = QLabel()
        layout.addWidget(status)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        dates = chronology.DateField(
            edit,
            self.calendar,
            status,
            buttons.button(QDialogButtonBox.Ok),
            lambda day: self.dial_place(day).clock,
        )
        dates.set(t.date())
        edit.setTime(QTime(t.hour, t.minute, t.second))

        def selected():
            day = edit.date().toPython()
            return datetime.combine(
                day, edit.time().toPython(), tzinfo=self.dial_place(day).clock
            )

        def from_feast():
            edit.interpretText()
            if not buttons.button(QDialogButtonBox.Ok).isEnabled():
                return
            chosen = self.pick_feast(dialog, selected())
            if chosen is not None:
                dates.set(chosen.date())

        feast = buttons.addButton("Feast…", QDialogButtonBox.ActionRole)
        feast.setAutoDefault(False)
        feast.clicked.connect(from_feast)
        QShortcut(QKeySequence("F"), dialog, activated=from_feast)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            self.freeze(selected())
        dialog.deleteLater()
        if self.ornament:
            self.ornament.activateWindow()

    def full(self):
        if self.isFullScreen():
            self.normal()
        else:
            for w in self.bar, self.info, self.head:
                w.hide()
            self.showFullScreen()

    def change_marking(self, name, enabled):
        self.settings.setValue("layers/" + name, enabled)
        self.face.markings = replace(self.face.markings, **{name: enabled})
        self.twilight_bands.setEnabled(self.face.markings.show_twilight)
        self.face.set_backdrop(self.place, self.twilight_bands.isChecked())

    def change_twilight(self, enabled):
        self.settings.setValue("twilightBands", enabled)
        self.face.set_backdrop(self.place, enabled)

    def change_layer(self, name, enabled):
        self.face.layers = replace(self.face.layers, **{name: enabled})
        self.settings.setValue("layers/" + name, enabled)
        if name == "zodiac":
            self.refresh()
        else:
            self.face.update()

    def change_analemma(self, enabled):
        self.settings.setValue("showAnalemma", enabled)
        self.refresh()

    def change_planets(self, enabled):
        self.settings.setValue("showPlanets", enabled)
        self.refresh()

    def change_numerals(self, gothic):
        self.face.gothic = gothic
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

    def time_text(self, dial, zone, seconds=False):
        local = dial.astimezone(zone)
        text = local.strftime("%H:%M:%S %Z" if seconds else "%H:%M %Z")
        if local.date() != dial.date():
            return f"{self.calendar.label(local.date()).text(short=True)} {text}"
        return text

    def season_rows(self, year):
        for i, instant in enumerate(seasons(year)):
            place = self.dial_place(self.place.wall(instant).date())
            local = place.wall(instant)
            # Round in dial time (LMT can include offset seconds). Cross any
            # clock change on the UTC timeline before converting back.
            seconds = local.second + local.microsecond / 1e6
            rounded = place.wall(
                instant + timedelta(seconds=(60 if seconds >= 30 else 0) - seconds)
            )
            day = self.calendar.label(rounded.date())
            kind = "Equinox" if i % 2 == 0 else "Solstice"
            stamp = f"{day.day:02}.{day.month:02}. {rounded:%H:%M}"
            yield kind, stamp, rounded.tzname(), day.julian

    def refresh(self):
        dial, t = self.dial_now()
        calendar = self.calendar
        if not calendar.first <= t.date() <= calendar.last:
            early = t.date() < calendar.first
            day = calendar.first if early else calendar.last
            clock = self.dial_place(day).clock
            self.freeze(
                datetime.combine(
                    day,
                    (
                        datetime.min.time()
                        if early
                        else datetime.max.time().replace(microsecond=0)
                    ),
                    tzinfo=clock,
                )
            )
            return
        s = state(
            t,
            self.model.currentText(),
            dial,
            self.gear_date,
            self.dial_place(self.gear_date),
            show_planets=self.face.layers.zodiac and self.planets.isChecked(),
        )
        self.active_place = dial
        self.face.plate_day = calendar.label(t.date())
        self.date_text = self.face.plate_day.text()
        self.face.s = s
        self.face.trajectory = (
            analemma(t, dial)
            if self.speed == 0
            and self.analemma.isChecked()
            and self.model.currentText() == SKY
            else ()
        )
        self.face.gothic = self.numerals.isChecked()
        self.face.horizontal = self.arrangement.currentIndex() == 0
        self.face.mode = self.view.currentIndex()
        self.face.update()
        self.location_text = ", ".join(
            filter(None, (self.place.name, self.place.country))
        )
        self.head.setText(
            f"PRAŽSKÝ ORLOJ\n{self.location_text}     ·     {self.date_text}     ·     {t:%H:%M:%S %Z}"
        )
        self.feast = entry(self.face.plate_day)
        self.civil_text = self.time_text(t, ZoneInfo(self.place.zone))
        self.rise_text = s.rise.strftime("%H:%M") if s.rise else "—"
        self.set_text = s.setting.strftime("%H:%M") if s.setting else "—"
        self.polar = polar_status(t.date(), dial) if not (s.rise or s.setting) else ""
        events = (
            self.polar
            or f"Sunrise   {self.rise_text}     •     Sunset   {self.set_text}"
        )
        self.daylight_text = f"Civil time   {self.civil_text}     •     {events}"
        self.season_events = tuple(self.season_rows(self.face.plate_day.year))
        self.season_entries = tuple(
            f"{kind} {stamp}"
            + ("" if julian == self.face.plate_day.julian else " J" if julian else " G")
            for kind, stamp, zone, julian in self.season_events
        )
        self.season_text = "   •   ".join(self.season_entries)
        self.info.setText(
            f"{self.daylight_text}     •     {self.feast}\n{self.season_text}"
        )

        if self.ornament:
            self.ornament.update_text()
            if self.ornament.bubble.isVisible():
                self.ornament.bubble.refresh()

    def closeEvent(self, event):
        if self.help_window:
            self.help_window.close()
        self.settings.setValue("desktop/active", False)
        if not self.isFullScreen():
            self.settings.setValue("geometry", self.saveGeometry())
        event.accept()


def instance_lock_path():
    if sys.platform.startswith("linux"):
        return Path("/run/user") / str(os.getuid()) / "orloj-instance.lock"
    root = QStandardPaths.writableLocation(QStandardPaths.RuntimeLocation)
    if not root:
        raise OSError("No user runtime directory available")
    return Path(root) / "orloj-instance.lock"


def instance_lock():
    """Share one runtime lock across installations for this user."""
    path = instance_lock_path()
    lock = QLockFile(str(path))
    # Ornaments can run for weeks. Only a dead owner makes the lock stale.
    lock.setStaleLockTime(0)
    if lock.tryLock(0):
        return lock
    if lock.error() == QLockFile.LockFailedError:
        return None
    raise OSError(f"Cannot lock {path} ({lock.error().name})")


def main():
    try:
        lock = instance_lock()
    except OSError as exc:
        print(f"Orloj: {exc}", file=sys.stderr)
        return 1
    if lock is None:
        return 0
    app = QApplication(sys.argv)
    try:
        clock = Clock()
    except (sqlite3.Error, OSError, ValueError, TypeError) as exc:
        QMessageBox.critical(None, "Cannot load Orloj data", f"{DATABASE}\n{exc}")
        lock.unlock()
        return 1
    if "--desktop" in sys.argv or (
        "--window" not in sys.argv
        and clock.settings.value("desktop/active", False, type=bool)
    ):
        clock.toggle_desktop()
    else:
        clock.show()
    try:
        return app.exec()
    finally:
        clock.store.db.close()
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
