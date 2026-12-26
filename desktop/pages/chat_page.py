"""
AURIC AI Chat Page
Dedicated conversational interface for interacting with the AURIC assistant.
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PySide6.QtCore import Signal
from desktop.components.chat_widget import ChatWidget

class ChatPage(QWidget):
    """
    Dedicated AI Chat page embedding ChatWidget.
    """
    user_prompted = Signal(str)
    voice_triggered = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Header bar
        header = QHBoxLayout()
        title = QLabel("ARGORN INTELLIGENCE INTERFACE")
        title.setObjectName("sectionHeader")
        header.addWidget(title)
        header.addStretch()

        clear_btn = QPushButton("Clear Screen")
        clear_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        clear_btn.clicked.connect(self._clear_screen)
        header.addWidget(clear_btn)

        layout.addLayout(header)

        # Chat widget
        self.chat_widget = ChatWidget()
        self.chat_widget.message_sent.connect(self.user_prompted.emit)
        self.chat_widget.voice_requested.connect(self.voice_triggered.emit)
        layout.addWidget(self.chat_widget, 1)

        # Welcome message
        self.chat_widget.add_auric_message(
            "Greetings! I am ARGORN (Autonomous Reasoning, Guidance, Orchestration & Response Network). "
            "How can I assist you with your system, code, or tasks today, Boss?"
        )

    def append_user_message(self, text: str):
        self.chat_widget.add_user_message(text)

    def append_auric_message(self, text: str):
        self.chat_widget.add_auric_message(text)

    def _clear_screen(self):
        # Remove all messages from chat widget
        while self.chat_widget.messages_layout.count() > 1:
            item = self.chat_widget.messages_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.chat_widget.add_auric_message("Screen cleared. Ready for your next command.")
