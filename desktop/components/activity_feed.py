"""
AURIC Activity Feed Component
Scrollable feed showing color-coded real-time events and action logs.
"""

from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame
)
from PySide6.QtCore import Qt

class ActivityItem(QFrame):
    """Individual activity row."""
    COLOR_MAP = {
        "info": "#00d4ff",     # Cyan
        "success": "#00ff88",  # Green
        "warning": "#ff9500",  # Yellow / Orange
        "error": "#ff4757",    # Red
    }

    ICON_MAP = {
        "info": "ℹ",
        "success": "✓",
        "warning": "⚠",
        "error": "✗",
    }

    def __init__(self, text: str, activity_type: str = "info", timestamp: str = None, parent=None):
        super().__init__(parent)
        self.activity_type = activity_type.lower()
        if not timestamp:
            timestamp = datetime.now().strftime("%H:%M:%S")
        self.timestamp = timestamp

        self._init_ui(text)

    def _init_ui(self, text: str):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(8)

        color = self.COLOR_MAP.get(self.activity_type, "#00d4ff")
        icon = self.ICON_MAP.get(self.activity_type, "•")

        # Type indicator / Icon
        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 13px;")
        layout.addWidget(icon_lbl)

        # Message
        msg_lbl = QLabel(text)
        msg_lbl.setStyleSheet("color: #e8f4fd; font-size: 12px;")
        msg_lbl.setWordWrap(True)
        layout.addWidget(msg_lbl, 1)

        # Time
        time_lbl = QLabel(self.timestamp)
        time_lbl.setStyleSheet("color: #7a9bb5; font-size: 10px;")
        layout.addWidget(time_lbl)

        self.setStyleSheet(f"""
            QFrame {{
                background-color: #0d1117;
                border-left: 2px solid {color};
                border-radius: 4px;
            }}
        """)


class ActivityFeedWidget(QFrame):
    """
    Scrollable activity log widget displaying up to 50 recent events.
    """
    MAX_ITEMS = 50

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("glowCard")
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(8)

        title = QLabel("LIVE ACTIVITY FEED")
        title.setObjectName("sectionHeader")
        main_layout.addWidget(title)

        # Scroll area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.feed_layout = QVBoxLayout(self.container)
        self.feed_layout.setContentsMargins(0, 0, 0, 0)
        self.feed_layout.setSpacing(6)
        self.feed_layout.addStretch()

        self.scroll_area.setWidget(self.container)
        main_layout.addWidget(self.scroll_area, 1)

    def add_activity(self, text: str, activity_type: str = "info"):
        """
        Add a new activity entry.
        activity_type: 'info', 'success', 'warning', 'error'
        """
        item = ActivityItem(text, activity_type=activity_type)
        # Insert before bottom stretch
        self.feed_layout.insertWidget(self.feed_layout.count() - 1, item)

        # Enforce max items
        # count includes stretch (+1)
        while self.feed_layout.count() > self.MAX_ITEMS + 1:
            child = self.feed_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        # Scroll to bottom
        from PySide6.QtCore import QTimer
        QTimer.singleShot(40, lambda: self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()
        ))
