"""Named snapshots of the settings controlled by Defaults."""

import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

import chronology
from model import DEFAULT_GEAR_DATE, MEDIEVAL, MODELS
from places import HOME, key, upgrade_layers


@dataclass(frozen=True)
class Profile:
    model: str = "Sky"
    gear_date: str = DEFAULT_GEAR_DATE.isoformat()
    calendar: str = "Automatic"
    reform_date: str = "1582-10-15"
    automatic_time: bool = False
    numerals: str = "Gothic"
    sun: bool = True
    small_sun: bool = False
    moon: bool = True
    hand: bool = True
    zodiac: bool = True
    planets: bool = False
    twilight: bool = False
    analemma: bool = False
    info_location: bool = True
    info_time: bool = True
    info_clocks: bool = True
    info_light: bool = True
    info_seasons: bool = True
    info_mode: bool = True
    show_babylonian: bool = True
    show_horizon: bool = True
    show_tropics: bool = True
    show_old_czech: bool = True
    show_german: bool = True
    show_earth: bool = True
    show_twilight: bool = True
    show_star: bool = True
    show_outer_zodiac: bool = True
    show_night: bool = True

    def encode(self):
        return json.dumps(asdict(self))

    @classmethod
    def decode(cls, text):
        data = json.loads(text)
        if isinstance(data, dict):
            upgrade_layers(data)
            if data.get("model") == "Gears":
                data["model"] = MEDIEVAL
        defaults = asdict(cls())
        if not isinstance(data, dict) or any(
            k not in defaults or type(v) is not type(defaults[k])
            for k, v in data.items()
        ):
            raise ValueError("Invalid profile settings.")
        profile = cls(**data)
        if (
            profile.model not in MODELS
            or profile.calendar not in chronology.MODES
            or profile.numerals not in ("Gothic", "Arabic")
            or not date(1401, 1, 1)
            <= date.fromisoformat(profile.reform_date)
            <= date(3000, 12, 31)
            or not date(1400, 1, 1)
            <= date.fromisoformat(profile.gear_date)
            <= chronology.Calendar(HOME, "Julian").last
        ):
            raise ValueError("Unsupported profile settings.")
        return profile


class ProfilesDialog(QDialog):
    def __init__(self, parent, store, current):
        super().__init__(parent)
        self.store = store
        self.current = current
        self.saved_id = None
        self.selected = None
        self.setWindowTitle("Settings profiles · Pražský orloj")
        self.resize(490, 355)
        layout = QVBoxLayout(self)
        hint = QLabel("Profiles include the same settings as Defaults…")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.items = QListWidget()
        self.items.setStyleSheet(
            "QListWidget::item {padding:4px} QListWidget::item:selected {background:#865032;color:white}"
        )
        layout.addWidget(self.items)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#b4cbd0")
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.save = QPushButton("Save current…")
        self.update_button = QPushButton("Update profile")
        self.update_button.setToolTip(
            "Replace the selected profile with the current settings."
        )
        self.rename = QPushButton("Rename…")
        self.delete = QPushButton("Delete…")
        for button in (self.save, self.update_button, self.rename, self.delete):
            actions.addWidget(button)
            button.setAutoDefault(False)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.load = buttons.addButton("Load", QDialogButtonBox.AcceptRole)
        self.load.setDefault(True)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.load_profile)
        layout.addWidget(buttons)
        self.items.currentRowChanged.connect(self.selection)
        self.items.itemDoubleClicked.connect(self.load_profile)
        self.save.clicked.connect(self.save_current)
        self.update_button.clicked.connect(self.update_profile)
        self.rename.clicked.connect(self.rename_profile)
        self.delete.clicked.connect(self.delete_profile)
        self.reload()

    def reload(self, ident=None):
        self.items.clear()
        self.rows = self.store.profiles()
        self.items.addItems([r["name"] for r in self.rows])
        index = next((i for i, r in enumerate(self.rows) if r["id"] == ident), 0)
        if self.rows:
            self.items.setCurrentRow(index)
        else:
            self.selection(-1)

    def selection(self, i):
        self.selected = None
        for button in (self.update_button, self.rename, self.delete):
            button.setEnabled(i >= 0)
        if i < 0:
            self.status.setText("Choose Save current… to create your first profile.")
        else:
            try:
                p = Profile.decode(self.rows[i]["settings"])
                self.selected = p
                parts = [
                    label
                    for label, enabled in (
                        ("Small Sun" if p.small_sun else "Sun", p.sun),
                        ("Moon", p.moon),
                        ("Hand", p.hand),
                        ("Zodiac", p.zodiac),
                        ("Planets", p.planets and p.zodiac),
                        ("Babylonian hours", p.show_babylonian),
                        ("Star bar", p.zodiac and p.show_star),
                        ("Outer zodiac ring", p.zodiac and p.show_outer_zodiac),
                        ("Earth", p.show_earth),
                        ("Horizon", p.show_horizon),
                        ("Twilight", p.show_twilight),
                        ("Night", p.show_night),
                        ("Twilight shades", p.twilight and p.show_twilight),
                        ("Tropics and equator", p.show_tropics),
                        ("Old Czech time ring", p.show_old_czech),
                        ("Standard time ring", p.show_german),
                        ("Analemma when paused", p.analemma and p.model == "Sky"),
                    )
                    if enabled
                ]
                layers = "  ·  ".join(parts) or "Bare dial"
                self.status.setText(
                    f"{p.model}  ·  {p.calendar} calendar  ·  {p.numerals} numerals\n{layers}"
                )
            except ValueError as exc:
                self.status.setText(f"Cannot load profile. {exc}")
        self.load.setEnabled(self.selected is not None)

    def load_profile(self):
        if self.selected is not None:
            self.accept()

    def ask_name(self, title, initial=""):
        name, ok = QInputDialog.getText(
            self, title, "Profile name", QLineEdit.Normal, initial
        )
        if ok:
            name = name.strip()
            if key(name):
                return name
            self.status.setText("Enter a non-empty profile name.")

    def confirm(self, title, text):
        return (
            QMessageBox.question(
                self,
                title,
                text,
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            == QMessageBox.Yes
        )

    def save_current(self):
        name = self.ask_name("Save current settings")
        if not name:
            return
        match = next((r for r in self.rows if r["normalized"] == key(name)), None)
        self.write_profile(name, match)

    def update_profile(self):
        index = self.items.currentRow()
        if index >= 0:
            row = self.rows[index]
            self.write_profile(row["name"], row)

    def write_profile(self, name, match):
        if match and not self.confirm(
            "Replace profile", f"Replace the settings in “{match['name']}”?"
        ):
            return
        if match:
            name = match["name"]
        try:
            ident = self.store.save_profile(
                name, self.current.encode(), match["id"] if match else None
            )
            self.saved_id = ident
            self.reload(ident)
            self.status.setText(f"Saved “{name}”.")
        except sqlite3.Error as exc:
            self.status.setText(str(exc))

    def rename_profile(self):
        row = self.rows[self.items.currentRow()]
        name = self.ask_name("Rename profile", row["name"])
        if name:
            try:
                self.store.save_profile(name, row["settings"], row["id"])
                self.reload(row["id"])
            except sqlite3.IntegrityError:
                self.status.setText("That profile name is already in use.")
            except sqlite3.Error as exc:
                self.status.setText(str(exc))

    def delete_profile(self):
        row = self.rows[self.items.currentRow()]
        if self.confirm("Delete profile", f"Delete “{row['name']}”?"):
            try:
                self.store.delete_profile(row["id"])
                self.reload()
            except sqlite3.Error as exc:
                self.status.setText(str(exc))
