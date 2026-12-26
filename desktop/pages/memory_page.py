"""
AURIC Memory Page
Displays conversation history stored in MySQL with search, inspection,
and clear history capabilities.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit,
    QMessageBox, QFrame
)
from PySide6.QtCore import QTimer
from desktop.workers.database_worker import DatabaseWorker

class MemoryPage(QWidget):
    """
    Displays saved conversations from the shared memory database.
    """
    def __init__(self, memory=None, parent=None):
        super().__init__(parent)
        self.memory = memory
        self._loader = DatabaseWorker(self)
        self._loader.settled.connect(self._operation_settled)
        self._reload_requested = False
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(250)
        self._search_timer.timeout.connect(self.load_history)
        self._init_ui()
        self.load_history()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header bar
        header_layout = QHBoxLayout()
        title = QLabel("CONVERSATION MEMORY STORE")
        title.setObjectName("sectionHeader")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search memory...")
        self.search_box.setFixedWidth(220)
        self.search_box.textChanged.connect(self._on_search)
        header_layout.addWidget(self.search_box)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.load_history)
        header_layout.addWidget(self.refresh_btn)

        self.clear_btn = QPushButton("Clear History")
        self.clear_btn.setObjectName("danger")
        self.clear_btn.clicked.connect(self._confirm_clear)
        header_layout.addWidget(self.clear_btn)

        layout.addLayout(header_layout)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # Table of conversations
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "Timestamp", "User Prompt", "ARGORN Response", "Intent"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        layout.addWidget(self.table, 1)

    def set_memory(self, memory):
        self.memory = memory
        self.load_history()

    def load_history(self):
        """Fetch and populate records."""
        if self._loader.busy:
            self._reload_requested = True
            return
        self.table.setRowCount(0)
        if self.memory is None:
            self.status_label.setText("MySQL Unavailable. Conversation history requires a connected database.")
            self.clear_btn.setEnabled(False)
            return
        memory = self.memory
        query = self.search_box.text().strip()
        self._set_busy()
        self.status_label.setText("Loading memory...")
        self._loader.start(
            lambda: memory.search(query) if query else memory.get_all(),
            self._show_history, self._show_error,
        )

    def _show_history(self, records):
        self.table.setRowCount(0)
        self.status_label.setText("" if records else "No conversations found.")
        for row_idx, r in enumerate(records):
            self.table.insertRow(row_idx)
            self.table.setItem(row_idx, 0, QTableWidgetItem(str(r.get("id", ""))))
            self.table.setItem(row_idx, 1, QTableWidgetItem(str(r.get("timestamp", ""))[:19]))
            self.table.setItem(row_idx, 2, QTableWidgetItem(str(r.get("user_input", ""))))
            self.table.setItem(row_idx, 3, QTableWidgetItem(str(r.get("auric_response", ""))))
            intent_val = f"{r.get('intent', 'unknown')} ({r.get('confidence', 0.0):.2f})"
            self.table.setItem(row_idx, 4, QTableWidgetItem(intent_val))

    def _on_search(self, text: str):
        self._search_timer.start()

    def _set_busy(self):
        self.refresh_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)

    def _operation_settled(self):
        self.refresh_btn.setEnabled(True)
        self.clear_btn.setEnabled(self.memory is not None)
        if self._reload_requested:
            self._reload_requested = False
            self.load_history()

    def _show_error(self, message):
        self.status_label.setText("MySQL Unavailable. " + message)

    def _confirm_clear(self):
        if self.memory is None or self._loader.busy:
            return
        reply = QMessageBox.question(
            self,
            "Clear Memory History",
            "Are you sure you want to delete all stored conversation history? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self._set_busy()
            self.status_label.setText("Clearing memory...")
            self._loader.start(self.memory.clear_history, self._history_cleared, self._show_error)

    def _history_cleared(self, success):
        if success is False:
            self.status_label.setText("Failed to clear conversation memory. Refresh and try again.")
            return
        self.table.setRowCount(0)
        self.status_label.setText("Conversation memory cleared successfully.")
        self._reload_requested = True
