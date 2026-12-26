"""
AURIC Main Window
Houses the responsive dark-themed Command Center interface, sidebar navigation,
top status bar, and stacked page views.
"""

from datetime import datetime
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QStackedWidget, QStatusBar, QFrame
)
from PySide6.QtCore import Qt, QTimer, Signal

from desktop.styles.theme import DARK_THEME
from desktop.pages.command_center import CommandCenterPage
from desktop.pages.chat_page import ChatPage
from desktop.pages.agents_page import AgentsPage
from desktop.pages.tasks_page import TasksPage
from desktop.pages.memory_page import MemoryPage
from desktop.pages.activity_page import ActivityPage
from desktop.pages.settings_page import SettingsPage

class MainWindow(QMainWindow):
    """
    Main application shell for the AURIC desktop system.
    """
    command_requested = Signal(str)
    activity_event = Signal(str, str)
    voice_text_received = Signal(str)
    voice_toggle_requested = Signal()
    voice_state_changed = Signal(str)

    def __init__(self, backend_services=None, parent=None):
        super().__init__(parent)
        self.backend = backend_services or {}
        self.setWindowTitle("ARGORN — Autonomous Reasoning, Guidance, Orchestration & Response Network")
        self.resize(1180, 740)
        self.setMinimumSize(960, 600)

        # Apply application QSS stylesheet
        self.setStyleSheet(DARK_THEME)

        self._init_ui()
        self._start_clock_timer()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ── 1. Top Bar ───────────────────────────────────────────────
        self.topbar = QWidget()
        self.topbar.setObjectName("topbar")
        self.topbar.setFixedHeight(50)
        top_layout = QHBoxLayout(self.topbar)
        top_layout.setContentsMargins(16, 0, 16, 0)
        top_layout.setSpacing(12)

        # Brand Title
        lbl_brand = QLabel("ARGORN // COMMAND CENTER")
        lbl_brand.setObjectName("title")
        lbl_brand.setStyleSheet("font-size: 16px; letter-spacing: 2px;")
        top_layout.addWidget(lbl_brand)

        # User Badge (Image 2 style)
        user_badge = QLabel("●  Boss")
        user_badge.setStyleSheet(
            "font-size: 12px; color: #7a9bb5; padding: 3px 10px; "
            "background-color: #131933; border: 1px solid #22305a; border-radius: 10px;"
        )
        top_layout.addWidget(user_badge)

        top_layout.addStretch()

        # Status Pill
        self.status_pill = QLabel("ONLINE")
        self.status_pill.setObjectName("statusPill")
        top_layout.addWidget(self.status_pill)

        # Clock
        self.clock_label = QLabel(datetime.now().strftime("%Y-%m-%d  %H:%M:%S"))
        self.clock_label.setStyleSheet("font-size: 12px; color: #7a9bb5; font-weight: 500;")
        top_layout.addWidget(self.clock_label)

        root_layout.addWidget(self.topbar)

        # ── 2. Content Area (Sidebar + Stacked Pages) ────────────────
        content_container = QWidget()
        content_layout = QHBoxLayout(content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Left Sidebar
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(200)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(10, 14, 10, 14)
        sidebar_layout.setSpacing(6)

        nav_header = QLabel("NAVIGATION")
        nav_header.setObjectName("sectionHeader")
        nav_header.setStyleSheet("padding-left: 8px; margin-bottom: 6px;")
        sidebar_layout.addWidget(nav_header)

        # Navigation buttons
        self.nav_buttons = []
        nav_items = [
            ("⚡ Command Center", 0),
            ("💬 AI Chat", 1),
            ("🤖 Agent Skills", 2),
            ("📋 Task History", 3),
            ("🧠 Memory Store", 4),
            ("📜 Activity Logs", 5),
            ("⚙ Settings", 6),
        ]

        for text, index in nav_items:
            btn = QPushButton(text)
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _, idx=index: self.navigate_to(idx))
            sidebar_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        sidebar_layout.addStretch()

        # Version tag
        version_lbl = QLabel("ARGORN v0.2.0\nFree & Local Core")
        version_lbl.setStyleSheet("font-size: 10px; color: #7a9bb5; padding-left: 8px;")
        sidebar_layout.addWidget(version_lbl)

        content_layout.addWidget(self.sidebar)

        # Stacked Pages
        self.pages_stack = QStackedWidget()

        # Instantiate Pages
        self.page_cmd = CommandCenterPage()
        self.page_chat = ChatPage()
        executor = getattr(self.backend.get("orchestrator"), "executor", None)
        self.page_agents = AgentsPage(executor=executor)
        self.page_tasks = TasksPage(db=self.backend.get("database"))
        self.page_memory = MemoryPage(memory=self.backend.get("memory"))
        self.page_activity = ActivityPage(db=self.backend.get("database"))
        self.page_settings = SettingsPage()

        self.pages_stack.addWidget(self.page_cmd)       # index 0
        self.pages_stack.addWidget(self.page_chat)      # index 1
        self.pages_stack.addWidget(self.page_agents)    # index 2
        self.pages_stack.addWidget(self.page_tasks)     # index 3
        self.pages_stack.addWidget(self.page_memory)    # index 4
        self.pages_stack.addWidget(self.page_activity)  # index 5
        self.pages_stack.addWidget(self.page_settings)  # index 6

        content_layout.addWidget(self.pages_stack, 1)
        root_layout.addWidget(content_container, 1)

        # ── 3. Status Bar ────────────────────────────────────────────
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.statusBar.showMessage("Ready. Local command routing and hardware monitoring active.")

        # Connect command triggers
        self.page_cmd.quick_command_triggered.connect(lambda text: self._handle_command(text, show_user_message=True))
        self.page_cmd.voice_toggle_requested.connect(self.voice_toggle_requested.emit)
        self.page_cmd.navigate_requested.connect(self.navigate_to)
        self.page_chat.user_prompted.connect(self._handle_command)
        self.page_chat.voice_triggered.connect(self.voice_toggle_requested.emit)
        self.voice_state_changed.connect(self.set_voice_state)
        self.activity_event.connect(self._on_activity_event)

        # Set default page
        self.navigate_to(0)

    def navigate_to(self, index: int):
        """Switch active page and update sidebar button highlight."""
        self.pages_stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            if i == index:
                btn.setProperty("active", "true")
                btn.setChecked(True)
            else:
                btn.setProperty("active", "false")
                btn.setChecked(False)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        # Auto-refresh pages when navigated into
        if index == 3:
            self.page_tasks.load_tasks()
        elif index == 4:
            self.page_memory.load_history()
        elif index == 5:
            self.page_activity.load_activity()

    def _start_clock_timer(self):
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000)

    def _update_clock(self):
        self.clock_label.setText(datetime.now().strftime("%Y-%m-%d  %H:%M:%S"))

    def _handle_command(self, cmd_text: str, show_user_message: bool = False):
        """Emit command requested signal and pass to chat/backend."""
        from core.voice_commands import match_ui_navigation, is_content_generation_request
        if not match_ui_navigation(cmd_text) and is_content_generation_request(cmd_text):
            # Redirect to AI Chat only for content generation / long-form explanations
            self.navigate_to(1)
        if show_user_message:
            self.page_chat.append_user_message(cmd_text)
        self.command_requested.emit(cmd_text)
        self.statusBar.showMessage(f"Processing command: {cmd_text[:40]}...")
        self.page_cmd.log_activity(f"Command received: {cmd_text}", activity_type="info")
        self.page_chat.chat_widget.set_processing(True)

    def post_auric_response(self, response_text: str):
        """Post a response back into the chat page, command center preview, and activity feed."""
        self.page_chat.append_auric_message(response_text)
        self.page_cmd.set_response_preview(response_text)
        self.page_cmd.log_activity("Response generated successfully", activity_type="success")
        self.statusBar.showMessage("Response delivered.")
        self.page_chat.chat_widget.set_processing(False)

    def post_command_error(self, response_text: str):
        self.page_chat.append_auric_message(response_text)
        self.page_chat.chat_widget.set_processing(False)
        self.page_cmd.log_activity("Command failed", activity_type="error")

    def set_voice_state(self, state: str):
        self.page_chat.chat_widget.set_voice_state(state)
        self.page_cmd.set_voice_state(state)

    def _on_activity_event(self, message: str, activity_type: str):
        """Update dashboard widgets through a QObject-bound UI-thread slot."""
        self.page_cmd.log_activity(message, activity_type=activity_type)

    def _on_voice_text(self, text: str):
        self.page_cmd.set_voice_state("processing", transcript=text)
