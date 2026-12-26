"""
ARGORN Command Center Dashboard Page
Futuristic 3-column AI Command Center combining:
- Left: System Services & Status grid cards (Image 2 style)
- Center: Animated Voice Orb centerpiece (Image 3 style) + live transcript + bottom dock
- Right: Live System Metrics, Quick Directives, and Live Activity Feed
"""

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QFrame,
    QGridLayout, QLineEdit
)
from PySide6.QtCore import Qt, Signal

from desktop.components.status_card import StatusCard
from desktop.components.system_metrics import SystemMetricsWidget
from desktop.components.activity_feed import ActivityFeedWidget
from desktop.components.voice_orb import VoiceOrbWidget


class CommandCenterPage(QWidget):
    """Central Command Center page with Voice Orb hub."""

    quick_command_triggered = Signal(str)
    voice_toggle_requested = Signal()
    navigate_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(16)

        # ── LEFT COLUMN: System Services Cards (Image 2 style) ───────
        left_panel = QWidget()
        left_panel.setFixedWidth(290)
        left_col = QVBoxLayout(left_panel)
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(10)

        lbl_status_header = QLabel("SYSTEM SERVICES")
        lbl_status_header.setObjectName("sectionHeader")
        left_col.addWidget(lbl_status_header)

        self.card_ai_core = StatusCard("AI CORE", "online", "Active / Ready")
        self.card_ml_model = StatusCard("INTENT ROUTER", "online", "Lightweight rules + local model")
        self.card_memory = StatusCard("MEMORY STORE", "warning", "Database status pending")
        self.card_voice = StatusCard("VOICE CONTROLLER", "warning", "Initializing...")
        self.card_provider = StatusCard("AI PROVIDER", "online", "Groq / Gemini")

        for card in (
            self.card_ai_core,
            self.card_ml_model,
            self.card_memory,
            self.card_voice,
            self.card_provider,
        ):
            left_col.addWidget(card)

        # Voice Wake / Stop Cheat-Sheet Card
        voice_hint_card = QFrame()
        voice_hint_card.setObjectName("glowCard")
        vh_layout = QVBoxLayout(voice_hint_card)
        vh_layout.setContentsMargins(12, 10, 12, 10)
        vh_layout.setSpacing(4)
        vh_title = QLabel("VOICE DIRECTIVES")
        vh_title.setObjectName("sectionHeader")
        vh_layout.addWidget(vh_title)
        vh_body = QLabel(
            "• Wake: \"Wake-up ARGORN\" / \"ARGORN jaago\" / \"Utho ARGORN\"\n"
            "• Stop: \"Stop ARGORN\" / \"Ruk jao ARGORN\""
        )
        vh_body.setWordWrap(True)
        vh_body.setStyleSheet("font-size: 11px; color: #7a9bb5; line-height: 1.35;")
        vh_layout.addWidget(vh_body)
        left_col.addWidget(voice_hint_card)

        left_col.addStretch()
        main_layout.addWidget(left_panel)

        # ── CENTER COLUMN: Image 3 Voice Orb + Transcript + Dock ─────
        center_col = QVBoxLayout()
        center_col.setSpacing(10)

        # Subtle Hero Header
        hero_header = QVBoxLayout()
        hero_header.setSpacing(2)
        logo_title = QLabel("A R G O R N")
        logo_title.setObjectName("title")
        logo_title.setAlignment(Qt.AlignCenter)
        hero_header.addWidget(logo_title)

        subtitle = QLabel("Autonomous Reasoning, Guidance, Orchestration & Response Network")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignCenter)
        hero_header.addWidget(subtitle)
        center_col.addLayout(hero_header)

        # Centerpiece Voice Orb (Image 3 design inside Image 2 layout)
        self.voice_orb = VoiceOrbWidget()
        self.voice_orb.clicked.connect(self.voice_toggle_requested.emit)
        center_col.addWidget(self.voice_orb, 1)

        # Live Transcript / Prompt Text
        self.voice_transcript_label = QLabel("Say \"Wake-up ARGORN\" or click the orb to speak...")
        self.voice_transcript_label.setAlignment(Qt.AlignCenter)
        self.voice_transcript_label.setWordWrap(True)
        self.voice_transcript_label.setStyleSheet(
            "font-size: 13px; color: #00d4ff; font-style: italic; padding: 0 12px;"
        )
        center_col.addWidget(self.voice_transcript_label)

        # Voice State Headline ("Listening..." / "Ready")
        self.voice_state_label = QLabel("Ready")
        self.voice_state_label.setAlignment(Qt.AlignCenter)
        self.voice_state_label.setStyleSheet(
            "font-size: 20px; font-weight: 600; color: #e8f4fd; letter-spacing: 1px;"
        )
        center_col.addWidget(self.voice_state_label)

        # Quick Inline Command Input Bar
        quick_input_frame = QFrame()
        quick_input_frame.setObjectName("glowCard")
        qi_layout = QHBoxLayout(quick_input_frame)
        qi_layout.setContentsMargins(10, 6, 10, 6)
        qi_layout.setSpacing(8)

        self.quick_input = QLineEdit()
        self.quick_input.setPlaceholderText("Type a command for ARGORN and press Enter...")
        self.quick_input.setStyleSheet(
            "background: transparent; border: none; color: #e8f4fd; font-size: 13px; padding: 4px;"
        )
        self.quick_input.returnPressed.connect(self._submit_quick_input)
        qi_layout.addWidget(self.quick_input, 1)

        qi_send = QPushButton("Send")
        qi_send.setObjectName("primary")
        qi_send.setFixedWidth(74)
        qi_send.clicked.connect(self._submit_quick_input)
        qi_layout.addWidget(qi_send)
        center_col.addWidget(quick_input_frame)

        # Bottom Floating Dock (Image 2 style)
        dock_container = QHBoxLayout()
        dock_container.addStretch()
        dock_frame = QFrame()
        dock_frame.setStyleSheet(
            "QFrame { background-color: #131933; border: 1px solid #22305a; border-radius: 16px; }"
        )
        dock_layout = QHBoxLayout(dock_frame)
        dock_layout.setContentsMargins(14, 6, 14, 6)
        dock_layout.setSpacing(14)

        dock_items = [
            ("⚡", "Command Center", 0),
            ("💬", "AI Chat", 1),
            ("🤖", "Agent Skills", 2),
            ("🧠", "Memory Store", 4),
            ("⚙", "Settings", 6),
        ]
        for icon, tip, idx in dock_items:
            btn = QPushButton(icon)
            btn.setToolTip(tip)
            btn.setFixedSize(36, 36)
            btn.setStyleSheet(
                "QPushButton { background-color: transparent; border: none; border-radius: 10px; font-size: 16px; padding: 0; }"
                "QPushButton:hover { background-color: #1e2a4a; border: 1px solid #00d4ff; }"
            )
            btn.clicked.connect(lambda _, page_idx=idx: self.navigate_requested.emit(page_idx))
            dock_layout.addWidget(btn)

        dock_container.addWidget(dock_frame)
        dock_container.addStretch()
        center_col.addLayout(dock_container)

        main_layout.addLayout(center_col, 2)

        # ── RIGHT COLUMN: Metrics, Quick Directives & Activity Feed ──
        right_panel = QWidget()
        right_panel.setFixedWidth(300)
        right_col = QVBoxLayout(right_panel)
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(12)

        # System Metrics Gauge
        self.metrics_widget = SystemMetricsWidget()
        right_col.addWidget(self.metrics_widget)

        # Quick Commands Frame
        quick_frame = QFrame()
        quick_frame.setObjectName("glowCard")
        quick_layout = QVBoxLayout(quick_frame)
        quick_layout.setContentsMargins(12, 12, 12, 12)
        quick_layout.setSpacing(6)

        lbl_quick = QLabel("QUICK DIRECTIVES")
        lbl_quick.setObjectName("sectionHeader")
        quick_layout.addWidget(lbl_quick)

        quick_commands = [
            ("⚡ System Status", "System Status"),
            ("🧠 Check RAM", "Check RAM"),
            ("🖥 Check CPU", "Check CPU"),
            ("🌐 Open Chrome", "Open Chrome"),
            ("⏱ What time is it?", "What time is it?"),
        ]

        for label_text, cmd_text in quick_commands:
            btn = QPushButton(label_text)
            btn.setObjectName("quickCmd")
            btn.clicked.connect(lambda _, c=cmd_text: self.quick_command_triggered.emit(c))
            quick_layout.addWidget(btn)

        right_col.addWidget(quick_frame)

        # Live Activity Feed Widget
        self.activity_feed = ActivityFeedWidget()
        right_col.addWidget(self.activity_feed, 1)

        main_layout.addWidget(right_panel)

    def _submit_quick_input(self):
        text = self.quick_input.text().strip()
        if not text:
            return
        self.quick_input.clear()
        self.voice_transcript_label.setText(f"\"{text}\"")
        self.quick_command_triggered.emit(text)

    def set_voice_state(self, state: str, transcript: str | None = None):
        """Update the center Voice Orb animation and status text."""
        self.voice_orb.set_state(state)
        labels = {
            "idle": "Ready — Click Orb to Speak",
            "listening": "Listening...",
            "speaking": "Speaking... (Say 'Stop' or 'Ruk jao' to pause)",
            "processing": "Thinking...",
            "standby": "Standby — Say 'ARGORN' to resume",
            "error": "Microphone Unavailable",
        }
        self.voice_state_label.setText(labels.get(state, "Ready"))
        if transcript:
            self.voice_transcript_label.setText(f"\"{transcript}\"")

    def set_response_preview(self, response_text: str):
        """Show ARGORN's latest reply directly on the Command Center."""
        if not response_text:
            return
        preview = response_text.strip().replace("\n", " ")
        if len(preview) > 160:
            preview = preview[:157] + "..."
        self.voice_transcript_label.setText(f"ARGORN: {preview}")

    def log_activity(self, text: str, activity_type: str = "info"):
        """Convenience method to push activity to the live feed."""
        self.activity_feed.add_activity(text, activity_type=activity_type)

    def update_service_status(self, service: str, status: str, value: str = None):
        """Update any status card dynamically."""
        lookup = {
            "ai_core": self.card_ai_core,
            "ml_model": self.card_ml_model,
            "memory": self.card_memory,
            "voice": self.card_voice,
            "provider": self.card_provider,
        }
        card = lookup.get(service.lower())
        if card:
            card.update_status(status, value)
