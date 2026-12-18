"""Location browser and observer editor."""

import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo, available_timezones
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QListWidget,
    QPushButton,
    QMessageBox,
    QDialogButtonBox,
)
from places import (
    CITIES,
    HOME,
    CUSTOM,
    MODES,
    Place,
    load_custom,
    store_custom,
    offset_label,
)


def key(text):
    return "".join(
        c
        for c in unicodedata.normalize(
            "NFD",
            text.casefold().translate(
                str.maketrans(
                    {"ø": "o", "ł": "l", "æ": "ae", "ð": "d", "þ": "th", "ı": "i"}
                )
            ),
        )
        if not unicodedata.combining(c)
    )


def coordinate(text, latitude):
    s = text.strip().upper().replace(",", ".").replace("−", "-")
    direction = s[-1:] or "?"
    if direction in "NSEW":
        if direction not in ("NS" if latitude else "EW") or s.startswith(("-", "+")):
            raise ValueError("Use either a sign or a matching compass direction.")
        s = s[:-1].strip()
    parts = re.fullmatch(
        r'([+-]?\d+(?:\.\d+)?)\s*(?:°|\s)?\s*(?:(\d+(?:\.\d+)?)\s*(?:[′\x27]|\s)?\s*(?:(\d+(?:\.\d+)?)\s*["″]?)?)?',
        s,
    )
    if not parts:
        raise ValueError("Enter decimal degrees or degrees, minutes and seconds.")
    d, m, sec = parts.groups()
    if (m and "." in d) or (sec and "." in m):
        raise ValueError("Use fractions only on the last coordinate component.")
    m, sec = float(m or 0), float(sec or 0)
    if max(m, sec) >= 60:
        raise ValueError("Minutes and seconds must be less than 60.")
    v = abs(float(d)) + m / 60 + sec / 3600
    if v > (90 if latitude else 180):
        raise ValueError("Latitude must be within ±90° and longitude within ±180°.")
    return -v if d.startswith("-") or direction in "SW" else v


class LocationDialog(QDialog):
    def __init__(self, parent, current, path=CUSTOM):
        super().__init__(parent)
        self.path = path
        self.setWindowTitle("Location · Pražský orloj")
        self.resize(800, 475)
        self.setStyleSheet(getattr(parent, "clock", parent).styleSheet())
        self.setCursor(Qt.ArrowCursor)
        self.setMinimumWidth(660)
        root = QVBoxLayout(self)
        body = QHBoxLayout()
        root.addLayout(body, 1)
        left = QVBoxLayout()
        body.addLayout(left, 1)
        self.category = QComboBox()
        for code, title in [
            ("", "All locations"),
            ("custom", "Saved locations"),
            ("czech", "Czech cities"),
            ("europe", "European capitals"),
            ("world", "World capitals and seats of government"),
            ("state", "US state capitals"),
            ("other", "Other locations"),
        ]:
            self.category.addItem(title, code)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search city, country or state…")
        self.search.setClearButtonEnabled(True)
        self.list = QListWidget()
        for w in self.category, self.search, self.list:
            left.addWidget(w)
        right = QVBoxLayout()
        body.addLayout(right, 1)
        form = QFormLayout()
        right.addLayout(form)
        self.name = QLineEdit()
        self.name.setMaxLength(60)
        self.lat = QLineEdit()
        self.lon = QLineEdit()
        self.height_m = QSpinBox()
        self.height_m.setRange(-500, 9000)
        self.height_m.setSuffix(" m")
        self.zone = QComboBox()
        self.zone.setEditable(True)
        self.zone.setInsertPolicy(QComboBox.NoInsert)
        self.zone.addItems(sorted(available_timezones()))
        self.zone.completer().setFilterMode(Qt.MatchContains)
        self.offset = QComboBox()
        for m in range(-720, 841, 15):
            self.offset.addItem(offset_label(m), m)
        self.mode = QComboBox()
        self.mode.addItems(MODES)
        for label, w in [
            ("Name", self.name),
            ("Latitude", self.lat),
            ("Longitude", self.lon),
            ("Elevation", self.height_m),
            ("Time zone", self.zone),
            ("Standard offset", self.offset),
            ("Dial time", self.mode),
        ]:
            form.addRow(label, w)
        hint = QLabel(
            "North and east are positive. Use decimal degrees or e.g. 50° 5′ 13″ N. The civil clock follows the time zone."
        )
        hint.setWordWrap(True)
        right.addWidget(hint)
        right.addStretch()
        actions = QHBoxLayout()
        right.addLayout(actions)
        self.save = QPushButton("Save new")
        self.update_button = QPushButton("Update")
        self.remove = QPushButton("Delete")
        for b in self.save, self.update_button, self.remove:
            b.setAutoDefault(False)
            actions.addWidget(b)
        self.save.clicked.connect(lambda: self.write("new"))
        self.update_button.clicked.connect(lambda: self.write("update"))
        self.remove.clicked.connect(lambda: self.write("delete"))
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#ffc792")
        root.addWidget(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.addButton(
            "Return to Prague", QDialogButtonBox.ResetRole
        ).clicked.connect(self.reset_home)
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        try:
            self.custom = load_custom(path)
        except (ValueError, TypeError, KeyError, OSError) as exc:
            self.custom = []
            self.save.setEnabled(False)
            self.status.setText(f"Could not read {path.name}. Saving disabled. {exc}")
        self.category.currentIndexChanged.connect(self.filter)
        self.search.textChanged.connect(self.filter)
        self.list.currentRowChanged.connect(self.pick)
        self.list.itemDoubleClicked.connect(self.apply)
        self.zone.currentTextChanged.connect(self.zone_changed)
        self.mode.currentIndexChanged.connect(lambda i: self.offset.setEnabled(i == 0))
        self.filter()
        self.fill(current, current in self.custom)
        down = QShortcut(QKeySequence("Down"), self.search)
        down.setContext(Qt.WidgetShortcut)
        down.activated.connect(self.list.setFocus)
        self.search.setFocus()
        self.setStyleSheet(
            self.styleSheet()
            + " QPushButton:disabled {color:#869399} QListWidget::item {padding:3px} QListWidget::item:selected {background:#865032;color:white}"
        )

    def reset_home(self):
        self.search.clear()
        self.category.setCurrentIndex(0)
        self.list.setCurrentRow(-1)
        self.fill(HOME)

    def zone_changed(self, name):
        try:
            z = ZoneInfo(name)
        except (ValueError, KeyError):
            return
        year = datetime.now().year
        minutes = min(
            int(datetime(year, m, 15, tzinfo=z).utcoffset().total_seconds() / 60)
            for m in range(1, 13)
        )
        if name in ("Africa/Casablanca", "Africa/El_Aaiun"):
            minutes = 60
        self.offset.setCurrentIndex(self.offset.findData(minutes))

    def filter(self):
        words = key(self.search.text()).split()
        group = self.category.currentData()
        self.list.clear()
        self.matches = []
        results = []
        self.update_button.setEnabled(False)
        self.remove.setEnabled(False)
        for p, r in [(p, {"categories": "custom"}) for p in self.custom] + CITIES:
            tags = r["categories"].split(",")
            if group and group not in tags:
                continue
            label = " · ".join(
                filter(None, [p.name, r.get("region"), r.get("country", "Saved")])
            )
            haystack = key(" ".join([label, r.get("aliases", ""), r.get("code", "")]))
            if all(word in haystack for word in words):
                names = [key(p.name), *key(r.get("aliases", "")).split("|")]
                query = " ".join(words)
                rank = (
                    0
                    if query in names
                    else 1 if any(n.startswith(query) for n in names) else 2
                )
                results.append((rank, label, p, "custom" in tags))
        for _, label, p, saved in sorted(results, key=lambda row: row[0]):
            self.list.addItem(label)
            self.matches.append((p, saved))
        if words and self.matches:
            self.list.setCurrentRow(0)
        elif words and self.save.isEnabled():
            self.status.setText(
                "No matches. Clear the search or enter a location on the right."
            )
        elif self.save.isEnabled():
            self.status.clear()

    def pick(self, i):
        if i >= 0:
            self.fill(*self.matches[i])

    def fill(self, p, saved=False):
        if self.save.isEnabled():
            self.status.clear()
        self.original = p if saved else None
        self.update_button.setEnabled(saved)
        self.remove.setEnabled(saved)
        self.name.setText(p.name)
        self.lat.setText(f"{p.lat:.10f}".rstrip("0").rstrip("."))
        self.lon.setText(f"{p.lon:.10f}".rstrip("0").rstrip("."))
        self.height_m.setValue(p.elevation)
        self.zone.setCurrentText(p.zone)
        self.offset.setCurrentIndex(self.offset.findData(p.minutes))
        self.mode.setCurrentIndex(p.mode)

    def read(self):
        try:
            return Place(
                self.name.text().strip(),
                coordinate(self.lat.text(), True),
                coordinate(self.lon.text(), False),
                self.height_m.value(),
                self.zone.currentText().strip(),
                self.offset.currentData(),
                self.mode.currentIndex(),
            )
        except (ValueError, KeyError, TypeError) as exc:
            self.status.setText(str(exc))

    def apply(self):
        self.place = self.read()
        if self.place:
            self.accept()

    def write(self, action):
        items = self.custom.copy()
        p = self.original if action == "delete" else self.read()
        if not p:
            return
        if (
            action == "delete"
            and QMessageBox.question(
                self, "Delete location", f"Delete {p.name} from saved locations?"
            )
            != QMessageBox.Yes
        ):
            return
        if action != "new":
            items.remove(self.original)
        if action != "delete":
            if any(key(x.name) == key(p.name) for x in items):
                self.status.setText(
                    "That name is already saved. Select it and use Update or choose a new name."
                )
                return
            items.append(p)
        items.sort(key=lambda x: key(x.name))
        try:
            store_custom(items, self.path)
        except OSError as exc:
            self.status.setText(str(exc))
            return
        self.custom = items
        self.search.clear()
        self.category.setCurrentIndex(1)
        self.filter()
        if action != "delete":
            self.list.setCurrentRow(items.index(p))
        else:
            self.fill(HOME)
        self.status.setText(
            "Deleted."
            if action == "delete"
            else "Saved. Press OK to use this location."
        )
