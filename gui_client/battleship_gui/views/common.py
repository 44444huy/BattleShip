from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QTableWidgetItem, QVBoxLayout


def label(text, role=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    if role:
        widget.setProperty("role", role)
    return widget


def button(text, action, primary=False):
    widget = QPushButton(text)
    widget.setProperty("primary", primary)
    widget.clicked.connect(action)
    return widget


def section(widget, title, description):
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(25, 17, 25, 20)
    layout.setSpacing(12)
    layout.addWidget(label(title, "title"))
    layout.addWidget(label(description, "muted"))
    return layout


def fill_table(table, rows):
    if getattr(table, "displayed_rows", None) == rows:
        return
    table.displayed_rows = list(rows)
    selected = table.currentRow()
    anchor = table.item(selected, 0).text() if selected >= 0 and table.item(selected, 0) else None
    table.clearSelection()
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            table.setItem(r, c, QTableWidgetItem(str(cell)))
        if anchor is not None and str(row[0]) == anchor:
            table.selectRow(r)
