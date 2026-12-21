"""Location browser and observer editor."""

import re
import sqlite3
from zoneinfo import available_timezones
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QComboBox,
    QCheckBox,
    QSpinBox,
    QListWidget,
    QListWidgetItem,
    QInputDialog,
    QPushButton,
    QMessageBox,
    QDialogButtonBox,
)
from list_navigation import connect_search_arrows
from places import (
    Store,
    DATABASE,
    MODES,
    PROJECTIONS,
    Place,
    GROUPS,
    key,
    offset_label,
    standard_minutes,
)


def zone_order(name):
    """Keep GMT families in their alphabetical positions, with offsets west to east."""
    match = re.fullmatch(r"((?:Etc/)?GMT)([+-]?[0-9]+)", name)
    if not match:
        return (name, 0, 0, 0)
    prefix, suffix = match.groups()
    return (prefix, 1, -int(suffix), {"+0": 0, "0": 1, "-0": 2}.get(suffix, 0))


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


class Categories(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.store = parent.store
        self.ident = parent.ident
        self.setWindowTitle("Categories")
        self.resize(500, 400)
        box = QVBoxLayout(self)
        heading = QLabel(
            "Check categories for " + parent.original.name
            if self.ident
            else "Select a location to assign categories."
        )
        heading.setTextFormat(Qt.PlainText)
        box.addWidget(heading)
        self.items = QListWidget()
        box.addWidget(self.items)
        row = QHBoxLayout()
        box.addLayout(row)
        self.new = QPushButton("New…")
        self.rename = QPushButton("Rename…")
        self.delete = QPushButton("Delete")
        for b in self.new, self.rename, self.delete:
            b.setAutoDefault(False)
            row.addWidget(b)
        self.new.clicked.connect(lambda: self.edit(False))
        self.rename.clicked.connect(lambda: self.edit(True))
        self.delete.clicked.connect(self.drop)
        self.items.currentRowChanged.connect(self.buttons)
        self.items.itemChanged.connect(self.assign)
        self.hint = QLabel(
            "Only custom categories can be renamed or deleted. Empty them before deletion."
        )
        self.hint.setWordWrap(True)
        box.addWidget(self.hint)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.accept)
        box.addWidget(close)
        self.reload(parent.category.currentData())

    def reload(self, cid=None):
        with QSignalBlocker(self.items):
            self.items.clear()
            self.rows = self.store.categories(
                self.ident
            ) + self.store.builtin_categories(self.ident)
            selected = 0
            for i, r in enumerate(self.rows):
                item = QListWidgetItem(f"{r['name']}  ({r['size']})", self.items)
                if self.ident:
                    item.setCheckState(Qt.Checked if r["checked"] else Qt.Unchecked)
                if r["id"] == cid:
                    selected = i
            self.items.setCurrentRow(selected)
        self.buttons()

    def buttons(self):
        i = self.items.currentRow()
        custom = i >= 0 and isinstance(self.rows[i]["id"], int)
        self.rename.setEnabled(custom)
        self.delete.setEnabled(custom and self.rows[i]["size"] == 0)

    def assign(self, item):
        cid = self.rows[self.items.row(item)]["id"]
        try:
            self.store.assign(self.ident, cid, item.checkState() == Qt.Checked)
        except sqlite3.Error as exc:
            self.hint.setText(str(exc))
        self.reload(cid)

    def edit(self, rename):
        r = self.rows[self.items.currentRow()] if rename else None
        name, ok = QInputDialog.getText(
            self,
            "Rename category" if rename else "New category",
            "Name",
            text=r["name"] if r else "",
        )
        if ok:
            try:
                self.reload(self.store.category(name, r["id"] if r else None))
            except sqlite3.IntegrityError:
                self.hint.setText("That category already exists.")
            except (ValueError, sqlite3.Error) as exc:
                self.hint.setText(str(exc))

    def drop(self):
        row = self.rows[self.items.currentRow()]
        if row["size"]:
            return
        if (
            QMessageBox.question(self, "Delete category", f"Delete {row['name']}?")
            == QMessageBox.Yes
        ):
            try:
                self.store.remove_category(row["id"])
            except sqlite3.Error as exc:
                self.hint.setText(str(exc))
            self.reload()


class LocationNotes(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.store = parent.store
        self.ident = parent.ident
        row = self.store.record(self.ident)
        self.setWindowTitle("Notes · " + row["name"])
        self.resize(490, 300)
        layout = QVBoxLayout(self)
        heading = QLabel()
        heading.setTextFormat(Qt.PlainText)
        heading.setWordWrap(True)
        heading.setText(
            " · ".join(filter(None, [row["name"], row["region"], row["country"]]))
        )
        layout.addWidget(heading)
        self.text = QPlainTextEdit()
        self.text.setStyleSheet(
            "background:#20303b; border:1px solid #536069; padding:6px; border-radius:4px"
        )
        self.text.setPlaceholderText("Add notes about this location…")
        self.text.setTabChangesFocus(True)
        self.text.setPlainText(row["notes"])
        layout.addWidget(self.text)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setShortcut("Ctrl+S")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.text.setFocus()

    def accept(self):
        try:
            self.store.set_notes(self.ident, self.text.toPlainText().rstrip())
        except (sqlite3.Error, ValueError) as exc:
            QMessageBox.warning(self, "Could not save notes", str(exc))
            return
        super().accept()


class LocationDialog(QDialog):
    def __init__(self, parent, current, path=DATABASE):
        super().__init__(parent)
        self.store = Store(path)
        self.finished.connect(lambda: self.store.db.close())
        self.clock = getattr(parent, "clock", parent)
        self.initial = current
        self.ident = None
        self.original = current
        self.setWindowTitle("Location · Pražský orloj")
        self.resize(800, 560)
        self.setStyleSheet(self.clock.styleSheet())
        self.setCursor(Qt.ArrowCursor)
        self.setMinimumWidth(660)
        root = QVBoxLayout(self)
        body = QHBoxLayout()
        root.addLayout(body, 1)
        left = QVBoxLayout()
        body.addLayout(left, 1)
        self.category = QComboBox()
        self.groups()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search city, country, state or notes…")
        self.search.setClearButtonEnabled(True)
        self.list = QListWidget()
        for w in self.category, self.search, self.list:
            left.addWidget(w)
        manage = QHBoxLayout()
        left.addLayout(manage)
        self.favorite = QPushButton("☆ Favorite")
        self.favorite.setCheckable(True)
        self.favorite.clicked.connect(self.toggle_favorite)
        self.categories = QPushButton("Categories…")
        self.categories.clicked.connect(self.manage)
        self.notes = QPushButton("Notes…")
        self.notes.clicked.connect(self.edit_notes)
        for b in self.favorite, self.categories, self.notes:
            b.setAutoDefault(False)
            manage.addWidget(b)
        right = QVBoxLayout()
        body.addLayout(right, 1)
        form = QFormLayout()
        right.addLayout(form)
        self.name = QLineEdit()
        self.name.setMaxLength(60)
        self.country = QComboBox()
        self.country.setEditable(True)
        self.country.setInsertPolicy(QComboBox.NoInsert)
        self.country.addItems(["", *self.store.countries()])
        self.country.lineEdit().setPlaceholderText("Optional")
        self.country.lineEdit().setClearButtonEnabled(True)
        self.country.completer().setFilterMode(Qt.MatchContains)
        self.lat = QLineEdit()
        self.lon = QLineEdit()
        self.height_m = QSpinBox()
        self.height_m.setRange(-500, 9000)
        self.height_m.setSuffix(" m")
        self.zone = QComboBox()
        self.zone.setEditable(True)
        self.zone.setInsertPolicy(QComboBox.NoInsert)
        self.zone.addItems(sorted(available_timezones(), key=zone_order))
        self.zone.completer().setFilterMode(Qt.MatchContains)
        self.override = QCheckBox("Override standard offset")
        self.offset = QComboBox()
        self.offset.setEnabled(False)
        for m in range(-720, 841, 15):
            self.offset.addItem(offset_label(m), m)
        self.mode = QComboBox()
        self.mode.addItems(MODES)
        self.projection = QComboBox()
        self.projection.addItems(PROJECTIONS)
        self.projection.setToolTip(
            "Automatic uses Southern south of the equator and Northern elsewhere."
        )
        for label, w in [
            ("Name", self.name),
            ("Country", self.country),
            ("Latitude", self.lat),
            ("Longitude", self.lon),
            ("Elevation", self.height_m),
            ("Time zone", self.zone),
            ("Standard offset", self.offset),
            ("", self.override),
            ("Dial time", self.mode),
            ("Projection", self.projection),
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
        self.return_home = buttons.addButton(
            "Return to home location", QDialogButtonBox.ResetRole
        )
        self.return_home.setToolTip(self.clock.home.name)
        self.return_home.clicked.connect(self.reset_home)
        self.make_home = buttons.addButton("Set as home", QDialogButtonBox.ActionRole)
        self.make_home.setToolTip(
            "Save the current fields as your home location immediately"
        )
        self.make_home.clicked.connect(self.set_home)
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self.category.currentIndexChanged.connect(self.change_category)
        self.search.textChanged.connect(self.filter)
        self.list.currentRowChanged.connect(self.pick)
        self.list.itemDoubleClicked.connect(self.apply)
        self.zone.currentTextChanged.connect(self.zone_changed)
        self.mode.currentIndexChanged.connect(self.offset_controls)
        self.override.toggled.connect(self.offset_controls)
        self.reload(prefer=current, detached=(current, None))
        connect_search_arrows(self.search, self.list)
        self.search.setFocus()
        self.setStyleSheet(
            self.styleSheet()
            + " QPushButton:disabled {color:#869399} QListWidget::item {padding:3px} QListWidget::item:selected {background:#865032;color:white}"
        )

    def set_home(self):
        place = self.read()
        if place:
            self.clock.set_home(place)
            self.return_home.setToolTip(place.name)
            self.status.setText(f"Home location saved: {place.name}.")

    def reset_home(self):
        self.search.clear()
        self.category.setCurrentIndex(0)
        home = self.clock.home
        self.reload(prefer=home, detached=(home, None))

    def offset_controls(self):
        standard = self.mode.currentIndex() == 0
        self.override.setEnabled(standard)
        self.offset.setEnabled(standard and self.override.isChecked())
        self.zone_changed(self.zone.currentText())

    def zone_changed(self, name):
        if self.override.isChecked():
            return
        try:
            minutes = standard_minutes(name.strip())
        except (ValueError, KeyError):
            return
        self.offset.setCurrentIndex(self.offset.findData(minutes))

    def groups(self):
        active = self.category.currentData()
        with QSignalBlocker(self.category):
            self.category.clear()
            for code, title in GROUPS.items():
                self.category.addItem(title, code)
            for row in self.store.categories():
                self.category.addItem(row["name"], row["id"])
            self.category.setCurrentIndex(max(0, self.category.findData(active)))

    def manage(self):
        dlg = Categories(self)
        dlg.exec()
        dlg.deleteLater()
        self.groups()
        self.refresh_membership()

    def edit_notes(self):
        if LocationNotes(self).exec():
            # Keep the editor on this record even if the old note was the search match.
            row = self.store.record(self.ident)
            self.reload(self.ident, keep=True, detached=(self.original, row))

    def toggle_favorite(self, on):
        try:
            self.store.favorite(self.ident, on)
        except sqlite3.Error as exc:
            self.favorite.setChecked(not on)
            self.status.setText(str(exc))
            return
        self.refresh_membership()

    def refresh_membership(self):
        # A newly saved location can be outside the current filter.
        detached = None
        if self.list.currentRow() < 0 and self.ident is not None:
            detached = (self.original, self.store.record(self.ident))
        self.reload(
            self.ident, fallback=self.list.currentRow(), keep=True, detached=detached
        )

    def change_category(self):
        self.reload(prefer=self.ident, keep=True)

    def filter(self):
        self.reload()

    def reload(self, prefer=None, fallback=None, keep=False, detached=None):
        words = key(self.search.text()).split()
        query = " ".join(words)
        group = self.category.currentData()
        results = []
        for p, r in self.store.rows(group):
            label = " · ".join(filter(None, [p.name, r["region"], r["country"]]))
            rank = 0
            if query:
                haystack = key(" ".join([label, r["aliases"], r["code"], r["notes"]]))
                if not all(word in haystack for word in words):
                    continue
                names = [key(p.name), *key(r["aliases"]).split("|")]
                if query not in names:
                    rank = 1 if any(n.startswith(query) for n in names) else 2
            results.append((rank, label, p, r))
        self.matches = []
        selected = -1
        with QSignalBlocker(self.list):
            self.list.clear()
            for _, label, p, r in sorted(results, key=lambda row: row[0]):
                if prefer == r["id"] or prefer == p:
                    selected = len(self.matches)
                self.list.addItem(
                    ("★  " if r["favorite"] else "")
                    + label
                    + ("  ✎" if r["notes"] else "")
                )
                self.matches.append((p, r))
            if selected < 0 and self.matches and detached is None:
                selected = min(max(0, fallback or 0), len(self.matches) - 1)
            self.list.setCurrentRow(selected)
        if selected >= 0:
            p, r = self.matches[selected]
            self.fill(p, r, keep and self.ident == r["id"])
        elif detached:
            self.fill(*detached, keep=keep)
        else:
            self.fill(self.initial, None)
            self.name.clear()
            self.country.clearEditText()
            self.status.setText(
                "No matches. Clear the search or choose another category."
            )

    def pick(self, i):
        if i >= 0:
            self.fill(*self.matches[i])

    def fill(self, p, r=None, keep=False):
        self.status.clear()
        self.ident = r["id"] if r else None
        self.original = p
        saved = bool(r and r["custom_key"])
        self.update_button.setEnabled(saved)
        self.remove.setEnabled(saved)
        self.notes.setEnabled(bool(r))
        self.notes.setToolTip(
            "View or edit notes for " + p.name
            if r
            else "Save the location first to add notes"
        )
        self.favorite.setEnabled(bool(r))
        favorite = bool(r and r["favorite"])
        self.favorite.setChecked(favorite)
        self.favorite.setText("★ Favorite" if favorite else "☆ Favorite")
        if keep:
            return
        self.name.setText(p.name)
        self.country.setCurrentText(p.country)
        self.lat.setText(f"{p.lat:.10f}".rstrip("0").rstrip("."))
        self.lon.setText(f"{p.lon:.10f}".rstrip("0").rstrip("."))
        self.height_m.setValue(p.elevation)
        self.zone.setCurrentText(p.zone)
        self.override.setChecked(p.override)
        self.offset.setCurrentIndex(self.offset.findData(p.minutes))
        self.mode.setCurrentIndex(p.mode)
        self.projection.setCurrentIndex(p.projection)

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
                self.projection.currentIndex(),
                self.override.isChecked(),
                country=self.country.currentText().strip(),
            )
        except (ValueError, KeyError, TypeError) as exc:
            self.status.setText(str(exc))

    def apply(self):
        self.place = self.read()
        if self.place:
            self.accept()

    def write(self, action):
        p = self.original if action == "delete" else self.read()
        if not p:
            return
        i = self.list.currentRow()
        try:
            if action == "delete":
                if (
                    QMessageBox.question(
                        self,
                        "Delete location",
                        f"Delete {p.name} and its notes from saved locations?",
                    )
                    != QMessageBox.Yes
                ):
                    return
                self.store.delete(self.ident)
                self.reload(fallback=i)
                self.status.setText(
                    "Deleted."
                    if self.matches
                    else "Deleted. No locations match this filter."
                )
            else:
                ident = self.store.save(p, self.ident if action == "update" else None)
                row = self.store.record(ident)
                if self.country.findText(p.country) < 0:
                    self.country.addItem(p.country)
                self.reload(ident, detached=(p, row))
                self.status.setText(
                    "Saved. Press OK to use this location."
                    if self.list.currentRow() >= 0
                    else "Saved outside this filter. Press OK to use this location."
                )
        except sqlite3.IntegrityError:
            self.status.setText(
                "That name is already saved. Use Update or choose a new name."
            )
        except (ValueError, sqlite3.Error) as exc:
            self.status.setText(str(exc))
