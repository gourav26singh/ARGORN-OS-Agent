"""
AURIC Status Card Component
Shows a status indicator (title + glowing status dot + value).
"""

from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QLabel
from PySide6.QtCore import Qt

class StatusCard(QFrame):
    """
    Status indicator card widget with glowing dot and status value.
    status can be: 'online', 'offline', 'warning'
    """
    STATUS_COLORS = {
        "online": "#00ff88",   # Green
        "offline": "#ff4757",  # Red
        "warning": "#ff9500",  # Yellow / Orange
    }

    def __init__(self, title: str, status: str = "offline", value: str = "Disconnected", parent=None):
        super().__init__(parent)
        self.setObjectName("glowCard")
        self._title = title
        self._status = status.lower()
        self._value = value

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        # Top row: Title and glowing status dot
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self.title_label = QLabel(self._title)
        self.title_label.setObjectName("sectionHeader")
        top_row.addWidget(self.title_label)
        top_row.addStretch()

        self.dot_label = QLabel()
        self.dot_label.setFixedSize(10, 10)
        self._update_dot()
        top_row.addWidget(self.dot_label)

        layout.addLayout(top_row)

        # Value label
        self.value_label = QLabel(self._value)
        self.value_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #e8f4fd;")
        layout.addWidget(self.value_label)

    def _update_dot(self):
        color = self.STATUS_COLORS.get(self._status, "#7a9bb5")
        self.dot_label.setStyleSheet(
            f"background-color: {color}; border-radius: 5px; border: 1px solid {color};"
        )

    def update_status(self, status: str, value: str = None):
        """Update card status indicator and display value."""
        self._status = status.lower()
        if value is not None:
            self._value = value
            self.value_label.setText(value)
        self._update_dot()
