"""
AURIC Activity History Page
Displays system audit trail and activity events stored in MySQL.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit
)
from PySide6.QtCore import Qt
from desktop.workers.database_worker import DatabaseWorker

class ActivityPage(QWidget):
    """
    Displays audit and activity logs from the shared database.
    """
    def __init__(self, db=None, parent=None):
        super().__init__(parent)
        self.db = db
        self._loader = DatabaseWorker(self)
        self._loader.settled.connect(lambda: self.refresh_btn.setEnabled(True))
        self._init_ui()
        self.load_activity()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header bar
        header_layout = QHBoxLayout()
        title = QLabel("SYSTEM ACTIVITY LOGS")
        title.setObjectName("sectionHeader")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter events...")
        self.search_box.setFixedWidth(220)
        self.search_box.textChanged.connect(self._on_search)
        header_layout.addWidget(self.search_box)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.load_activity)
        header_layout.addWidget(self.refresh_btn)

        layout.addLayout(header_layout)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["ID", "Timestamp", "Event Type", "Details"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        layout.addWidget(self.table, 1)

    def set_db(self, db):
        self.db = db
        self.load_activity()

    def load_activity(self):
        if self._loader.busy:
            return
        self.table.setRowCount(0)
        if self.db is None:
            self.status_label.setText("MySQL Unavailable. Activity history requires a connected database.")
            return
        db = self.db
        self.refresh_btn.setEnabled(False)
        self.status_label.setText("Loading activity...")
        self._loader.start(lambda: self._fetch_activity(db), self._show_activity, self._show_error)

    @staticmethod
    def _fetch_activity(db):
        from security.activity_logger import ActivityLogger
        return ActivityLogger(db).get_recent_activity(limit=100)

    def _show_error(self, message):
        self.status_label.setText("MySQL Unavailable. " + message)

    def _show_activity(self, records):
        self.status_label.setText("" if records else "No activity recorded.")
        for row_idx, r in enumerate(records):
            self.table.insertRow(row_idx)
            self.table.setItem(row_idx, 0, QTableWidgetItem(str(r.get("id", ""))))
            self.table.setItem(row_idx, 1, QTableWidgetItem(str(r.get("timestamp", ""))[:19]))
            
            event_type = str(r.get("event_type", "INFO"))
            type_item = QTableWidgetItem(event_type)
            if event_type.upper() in ("ERROR", "SECURITY_VIOLATION"):
                type_item.setForeground(Qt.red)
            elif event_type.upper() in ("WARNING",):
                type_item.setForeground(Qt.yellow)
            else:
                type_item.setForeground(Qt.cyan)
            self.table.setItem(row_idx, 2, type_item)
            
            self.table.setItem(row_idx, 3, QTableWidgetItem(str(r.get("details", ""))))
        self._on_search(self.search_box.text())

    def _on_search(self, text: str):
        query = text.strip().lower()
        for row in range(self.table.rowCount()):
            match = False
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item and query in item.text().lower():
                    match = True
                    break
            self.table.setRowHidden(row, not match)
