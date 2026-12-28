"""Choose backup contents and review individual changes before committing."""

import base64
import re
from PySide6.QtCore import Qt, QByteArray
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QCheckBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QWidget,
)
import backups
from places import BUILTIN_CATEGORIES, MODES, PROJECTIONS, offset_label


class CancelImport(Exception):
    pass


def label(text):
    item = QLabel()
    item.setTextFormat(Qt.PlainText)
    item.setText(text)
    item.setWordWrap(True)
    return item


class ScopeDialog(QDialog):
    def __init__(self, parent, backup=None):
        super().__init__(parent)
        self.backup = backup
        if backup:
            db = backup.stage.db
            self.counts = {
                table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for table in ("profiles", "categories")
            }
            self.counts["locations"] = db.execute(
                "SELECT count(*) FROM locations WHERE custom_key IS NOT NULL"
            ).fetchone()[0]
        self.setWindowTitle("Import Orloj data" if backup else "Export Orloj data")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        self.scope = QComboBox()
        for code, title in backups.SCOPES.items():
            if not backup or backup.scope in (backups.ALL, code):
                self.scope.addItem(title, code)
        layout.addWidget(label("Contents"))
        layout.addWidget(self.scope)
        self.details = label("")
        layout.addWidget(self.details)
        if backup:
            self.mode = QComboBox()
            self.mode.addItem("Replace existing data", False)
            self.mode.addItem("Add to existing data", True)
            layout.addWidget(label("Import mode"))
            layout.addWidget(self.mode)
            self.mode.currentIndexChanged.connect(self.explain)
        self.note = label("")
        self.note.setStyleSheet("color:#ffdc95")
        layout.addWidget(self.note)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.action = QPushButton()
        self.action.clicked.connect(self.accept)
        buttons.addWidget(self.action)
        layout.addLayout(buttons)
        if backup:
            cancel.setDefault(True)
        else:
            self.action.setDefault(True)
        self.scope.currentIndexChanged.connect(self.choose_scope)
        self.choose_scope()

    def choose_scope(self):
        scope = self.scope.currentData()
        if self.backup:
            self.mode.setCurrentIndex(int(scope != backups.ALL))
        self.explain()

    def explain(self):
        scope = self.scope.currentData()
        parts = []
        if scope == backups.ALL:
            parts.append("Basic settings, including home and current location")
        if scope != backups.LOCATIONS:
            parts.append(
                f"Named profiles ({self.counts['profiles']})"
                if self.backup
                else "Named profiles"
            )
        if scope != backups.PROFILES:
            parts.append(
                (
                    f"Saved locations ({self.counts['locations']}), custom categories ({self.counts['categories']})"
                    if self.backup
                    else "Saved locations and custom categories"
                )
                + ", favourites, notes and changes to catalogue cities"
            )
        self.details.setText("\n".join("•  " + p for p in parts))
        if not self.backup:
            self.note.setText(
                "The ZIP is unencrypted. Share it only with people you trust."
            )
            self.action.setText("Choose file…")
        elif self.mode.currentData():
            self.note.setText(
                "Keep entries missing from the file. Review conflicts individually or apply one decision to all remaining conflicts."
            )
            self.action.setText("Add…")
        else:
            warning = {
                backups.ALL: "Replace all saved settings, profiles and location data.",
                backups.PROFILES: "Replace all named profiles. Locations and basic settings stay unchanged.",
                backups.LOCATIONS: "Replace saved locations, categories and catalogue changes. Profiles and basic settings stay unchanged.",
            }[scope]
            self.note.setText(
                warning
                + " Missing entries in the selected data will be removed. This cannot be undone."
            )
            self.action.setText("Replace")


NAMES = {
    "observer": "Current location",
    "lat": "Latitude",
    "lon": "Longitude",
    "elevation": "Altitude",
    "minutes": "Standard offset",
    "zone": "Time zone",
    "mode": "Dial time",
    "override": "Custom offset",
    "favorite": "Favourite",
    "groups": "Predefined categories",
    "view": "Dials",
    "layout": "Arrangement",
    "geometry": "Main window",
    "horizontal": "Maximised horizontally",
    "vertical": "Maximised vertically",
    "automatic_time": "Automatic dial time",
    "show_old_czech": "Show Old Czech time ring",
    "show_tropics": "Show tropics and equator",
    "dayKeys": "Enable Left/Right keys",
    "show_babylonian": "Show Babylonian hours",
    "show_earth": "Show Earth",
    "zodiac": "Show zodiac ring",
    "small_sun": "Small Sun",
    "infoTimeout": "Bubble timeout",
    "show_german": "Show standard time ring",
    "gothic": "Gothic numerals",
    "twilight": "Three twilight shades",
    "desktop": "Ornament",
    "active": "Enabled",
    "every": "All workspaces",
    "below": "Keep below",
    "firstGregorian": "First Gregorian date",
    "show_star": "Show bar with star",
}


def caption(name):
    if name in NAMES:
        return NAMES[name]
    return re.sub(r"(?<=[a-z])([A-Z])", r" \1", name.replace("_", " ")).capitalize()


def display_value(name, value):
    if value is None:
        return "Not set"
    if type(value) is bool:
        return "On" if value else "Off"
    if name == "geometry":
        widget = QWidget()
        widget.restoreGeometry(QByteArray(base64.b64decode(value)))
        r = widget.normalGeometry()
        return f"{r.width()} × {r.height()} at ({r.x()}, {r.y()})" + (
            " · maximised" if widget.isMaximized() else ""
        )
    if name == "position":
        return f"({value[0]}, {value[1]})"
    if name == "groups":
        return ", ".join(BUILTIN_CATEGORIES[x] for x in value) or "None"
    if name == "categories":
        return ", ".join(value) or "None"
    if name == "minutes":
        return offset_label(value)
    if name == "elevation":
        return f"{value} m"
    if name in ("lat", "lon"):
        return f"{value}°"
    if name == "infoTimeout":
        return f"{value} s" if value else "Unlimited"
    choices = {
        "mode": MODES,
        "projection": PROJECTIONS,
        "layout": ("", "Horizontal", "Vertical"),
        "view": ("Both dials", "Astrolabe", "Calendar"),
    }
    if name in choices:
        return choices[name][value]
    return str(value) or "(empty)"


def differences(old, new, prefix=""):
    for k in dict.fromkeys([*old, *new]):
        a, b = old.get(k), new.get(k)
        if a == b:
            continue
        name = k.split("/")[-1]
        title = prefix + (
            ""
            if k in ("place", "settings")
            else " · ".join(caption(part) for part in k.split("/") if part != "layers")
        )
        if isinstance(a, dict) or isinstance(b, dict):
            yield from differences(a or {}, b or {}, title + " · " if title else "")
        else:
            yield title, display_value(name, a), display_value(name, b)


class ConflictDialog(QDialog):
    def __init__(self, parent, title, old, new):
        super().__init__(parent)
        self.setWindowTitle("Review imported changes")
        layout = QVBoxLayout(self)
        heading = label(title)
        heading.setStyleSheet("color:#ffdc95;font:bold 17px 'DejaVu Serif'")
        layout.addWidget(heading)
        layout.addWidget(
            label(
                "Choose which version to keep. All changes below are handled together."
            )
        )
        rows = list(differences(old, new))
        self.table = table = QTableWidget(len(rows), 3)
        table.setHorizontalHeaderLabels(["Setting", "Current", "Imported"])
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.NoSelection)
        table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        table.setStyleSheet("""
            QTableWidget {gridline-color:#41515b;border:1px solid #41515b}
            QHeaderView::section {padding:6px; background:#20303b;color:#ffdc95;border:0}
        """)
        for i, row in enumerate(rows):
            for j, text in enumerate(row):
                cell = QTableWidgetItem(text)
                table.setItem(i, j, cell)
        table.horizontalHeader().sectionResized.connect(table.resizeRowsToContents)
        layout.addWidget(table)
        self.apply_remaining = QCheckBox(
            "Apply this decision to all remaining conflicts"
        )
        self.apply_remaining.setToolTip(
            "Use the same choice for every later conflict in this import, "
            "including other types of entries. New entries are still added."
        )
        layout.addWidget(self.apply_remaining)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        for text, code in (
            ("Cancel import", 0),
            ("Keep current", 1),
            ("Use imported", 2),
        ):
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, c=code: self.done(c))
            buttons.addWidget(button)
            if code == 0:
                buttons.addStretch()
            if code == 1:
                button.setDefault(True)
        self.resize(820, min(575, 235 + len(rows) * 40))

    def showEvent(self, event):
        super().showEvent(event)
        self.table.resizeRowsToContents()


def choose_export(parent):
    dialog = ScopeDialog(parent)
    try:
        return dialog.scope.currentData() if dialog.exec() else None
    finally:
        dialog.deleteLater()


def choose_import(parent, clock, backup):
    remaining = None

    def confirm(title, old, new):
        nonlocal remaining
        if remaining is not None:
            return remaining
        dialog = ConflictDialog(parent, title, old, new)
        try:
            choice = dialog.exec()
            if not choice:
                raise CancelImport()
            use_imported = choice == 2
            if dialog.apply_remaining.isChecked():
                remaining = use_imported
            return use_imported
        finally:
            dialog.deleteLater()

    dialog = ScopeDialog(parent, backup)
    try:
        if dialog.exec():
            return backups.prepare(
                clock,
                backup,
                dialog.scope.currentData(),
                dialog.mode.currentData(),
                confirm,
            )
    except CancelImport:
        return None
    finally:
        dialog.deleteLater()
