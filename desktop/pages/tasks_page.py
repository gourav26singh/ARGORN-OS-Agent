"""
AURIC Tasks Execution History Page
Displays background actions, automated directives, and task results.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit
)
from PySide6.QtCore import Qt
from desktop.workers.database_worker import DatabaseWorker

class TasksPage(QWidget):
    """
    Displays historical tasks and actions executed by AURIC.
    """
    def __init__(self, db=None, parent=None):
        super().__init__(parent)
        self.db = db
        self._loader = DatabaseWorker(self)
        self._loader.settled.connect(lambda: self.refresh_btn.setEnabled(True))
        self._init_ui()
        self.load_tasks()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header bar
        header_layout = QHBoxLayout()
        title = QLabel("TASK EXECUTION HISTORY")
        title.setObjectName("sectionHeader")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter tasks...")
        self.search_box.setFixedWidth(220)
        self.search_box.textChanged.connect(self._on_search)
        header_layout.addWidget(self.search_box)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.load_tasks)
        header_layout.addWidget(self.refresh_btn)

        layout.addLayout(header_layout)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["ID", "Timestamp", "Intent", "Action", "Status", "Result Details"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        layout.addWidget(self.table, 1)

    def set_db(self, db):
        self.db = db
        self.load_tasks()

    def load_tasks(self):
        if self._loader.busy:
            return
        self.table.setRowCount(0)
        if self.db is None:
            self.status_label.setText("MySQL Unavailable. Task history requires a connected database.")
            return
        db = self.db
        self.refresh_btn.setEnabled(False)
        self.status_label.setText("Loading tasks...")
        self._loader.start(lambda: self._fetch_tasks(db), self._show_tasks, self._show_error)

    @staticmethod
    def _fetch_tasks(db):
        from memory.task_history import TaskHistory
        return TaskHistory(db).get_recent(limit=100)

    def _show_error(self, message):
        self.status_label.setText("MySQL Unavailable. " + message)

    def _show_tasks(self, records):
        self.status_label.setText("" if records else "No tasks recorded.")
        for row_idx, r in enumerate(records):
            self.table.insertRow(row_idx)
            self.table.setItem(row_idx, 0, QTableWidgetItem(str(r.get("id", ""))))
            self.table.setItem(row_idx, 1, QTableWidgetItem(str(r.get("timestamp", ""))[:19]))
            self.table.setItem(row_idx, 2, QTableWidgetItem(str(r.get("intent", ""))))
            self.table.setItem(row_idx, 3, QTableWidgetItem(str(r.get("action", ""))))

            success = bool(r.get("success", 0))
            status_item = QTableWidgetItem("SUCCESS" if success else "FAILED")
            status_item.setForeground(Qt.green if success else Qt.red)
            self.table.setItem(row_idx, 4, status_item)

            self.table.setItem(row_idx, 5, QTableWidgetItem(str(r.get("result", ""))))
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
