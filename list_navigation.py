"""Keyboard navigation shared by searchable lists."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut


def connect_search_arrows(search, results):
    def move(step):
        if not results.count():
            return
        row = results.currentRow()
        target = max(0, min(row + step, results.count() - 1))
        results.setCurrentRow(target)
        results.setFocus()

    for key, step in (("Up", -1), ("Down", 1)):
        shortcut = QShortcut(QKeySequence(key), search)
        shortcut.setContext(Qt.WidgetShortcut)
        shortcut.activated.connect(lambda delta=step: move(delta))
