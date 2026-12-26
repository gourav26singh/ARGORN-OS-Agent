"""
AURIC Chat Widget Component
Interactive conversation UI with custom message bubbles and input controls.
"""

from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QScrollArea, QFrame, QLabel, QSizePolicy, QApplication
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent

class MessageBubble(QFrame):
    """Individual styled chat bubble."""
    def __init__(self, text: str, sender: str = "auric", timestamp: str = None, parent=None):
        super().__init__(parent)
        self.sender = sender.lower()
        if not timestamp:
            timestamp = datetime.now().strftime("%H:%M")
        self.timestamp = timestamp

        self._init_ui(text)

    def _init_ui(self, text: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        # Header: Sender label & timestamp
        header_layout = QHBoxLayout()
        header_layout.setSpacing(6)

        sender_title = "ARGORN" if self.sender == "auric" else "BOSS"
        sender_color = "#00d4ff" if self.sender == "auric" else "#00ff88"

        lbl_sender = QLabel(sender_title)
        lbl_sender.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {sender_color};")
        header_layout.addWidget(lbl_sender)

        lbl_time = QLabel(self.timestamp)
        lbl_time.setStyleSheet("font-size: 10px; color: #7a9bb5;")
        header_layout.addWidget(lbl_time)
        header_layout.addStretch()

        layout.addLayout(header_layout)

        # Message text
        msg_label = QLabel(text)
        msg_label.setWordWrap(True)
        msg_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        msg_label.setStyleSheet("font-size: 13px; color: #e8f4fd; line-height: 1.4;")
        layout.addWidget(msg_label)

        # Bubble container styling
        if self.sender == "auric":
            self.setStyleSheet("""
                QFrame {
                    background-color: #1a1f2e;
                    border: 1px solid #1e3a5f;
                    border-left: 3px solid #00d4ff;
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame {
                    background-color: #152238;
                    border: 1px solid #0066ff;
                    border-right: 3px solid #00ff88;
                    border-radius: 8px;
                }
            """)


class ChatWidget(QWidget):
    """
    Chat Widget containing scrollable conversation history and input box.
    """
    message_sent = Signal(str)
    voice_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(10)

        # Conversation scroll area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        self.messages_container = QWidget()
        self.messages_container.setStyleSheet("background: transparent;")
        self.messages_layout = QVBoxLayout(self.messages_container)
        self.messages_layout.setContentsMargins(10, 10, 10, 10)
        self.messages_layout.setSpacing(12)
        self.messages_layout.addStretch()

        self.scroll_area.setWidget(self.messages_container)
        main_layout.addWidget(self.scroll_area, 1)

        # Input Area Bar
        input_container = QFrame()
        input_container.setObjectName("glowCard")
        input_layout = QHBoxLayout(input_container)
        input_layout.setContentsMargins(8, 8, 8, 8)
        input_layout.setSpacing(8)

        self.voice_btn = QPushButton("🎙")
        self.voice_btn.setObjectName("voiceBtn")
        self.voice_btn.setToolTip("Toggle Voice Input")
        self.voice_btn.clicked.connect(self._on_voice_clicked)
        input_layout.addWidget(self.voice_btn)

        self.input_edit = QTextEdit()
        self.input_edit.setPlaceholderText("Ask ARGORN anything or give a command (Ctrl+Enter to send)...")
        self.input_edit.setFixedHeight(48)
        self.input_edit.setStyleSheet("""
            QTextEdit {
                background-color: #0d1117;
                border: 1px solid #1e3a5f;
                border-radius: 6px;
                padding: 6px 10px;
                color: #e8f4fd;
            }
            QTextEdit:focus {
                border: 1px solid #00d4ff;
            }
        """)
        # Catch key event on input_edit
        self.input_edit.installEventFilter(self)
        input_layout.addWidget(self.input_edit, 1)

        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("sendBtn")
        self.send_btn.clicked.connect(self._send_message)
        input_layout.addWidget(self.send_btn)

        main_layout.addWidget(input_container)
        self.processing_label = QLabel("")
        self.processing_label.setStyleSheet("color: #7a9bb5; font-size: 11px; padding-left: 8px;")
        main_layout.addWidget(self.processing_label)

    def eventFilter(self, obj, event):
        if obj == self.input_edit and event.type() == event.Type.KeyPress:
            key_event = event
            if key_event.key() in (Qt.Key_Return, Qt.Key_Enter):
                if key_event.modifiers() & Qt.ControlModifier:
                    self._send_message()
                    return True
                elif not (key_event.modifiers() & Qt.ShiftModifier):
                    self._send_message()
                    return True
        return super().eventFilter(obj, event)

    def add_user_message(self, text: str):
        """Add a user message bubble and scroll down."""
        bubble = MessageBubble(text, sender="user")
        # Insert before stretch
        self.messages_layout.insertWidget(self.messages_layout.count() - 1, bubble)
        bubble.show()
        QApplication.processEvents()
        self._scroll_to_bottom()

    def add_auric_message(self, text: str):
        """Add an AURIC assistant message bubble and scroll down."""
        bubble = MessageBubble(text, sender="auric")
        self.messages_layout.insertWidget(self.messages_layout.count() - 1, bubble)
        bubble.show()
        QApplication.processEvents()
        self._scroll_to_bottom()

    def _send_message(self):
        text = self.input_edit.toPlainText().strip()
        if not text:
            return
        self.input_edit.clear()
        self.add_user_message(text)
        self.message_sent.emit(text)

    def set_processing(self, active: bool, message: str = "ARGORN is thinking…"):
        # CommandWorker serializes requests and AURICApp has a bounded queue.
        # Keep composition available while a command runs so users can submit
        # the next request instead of being trapped by the busy state.
        self.send_btn.setEnabled(True)
        self.input_edit.setEnabled(True)
        self.processing_label.setText(f"{message} New commands will be queued." if active else "")

    def set_voice_state(self, state: str):
        labels = {"idle": "🎙", "listening": "■", "processing": "…", "speaking": "🔊", "error": "!"}
        self.voice_btn.setText(labels.get(state, "🎙"))
        action = "stop speech" if state == "speaking" else "toggle listening"
        self.voice_btn.setToolTip(f"Voice: {state.title()} — click to {action}")

    def _on_voice_clicked(self):
        self.voice_requested.emit()

    def _scroll_to_bottom(self):
        # Allow layout to adjust before scrolling
        from PySide6.QtCore import QTimer
        QTimer.singleShot(50, lambda: self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()
        ))
