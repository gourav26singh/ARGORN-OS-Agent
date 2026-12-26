"""
AURIC Agents & Skills Registry Page
Displays available agent capabilities, tools, and execution subsystems.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame, QGridLayout
)
from PySide6.QtCore import Qt

class CapabilityCard(QFrame):
    """Card displaying a specific agent skill/subsystem."""
    def __init__(self, name: str, category: str, description: str, status: str = "Active", parent=None):
        super().__init__(parent)
        self.setObjectName("glowCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title_lbl = QLabel(name)
        title_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #00d4ff;")
        header.addWidget(title_lbl)
        header.addStretch()

        status_lbl = QLabel(status)
        status_lbl.setStyleSheet(
            "font-size: 10px; font-weight: bold; color: #00ff88; "
            "background: #152238; border: 1px solid #00ff88; border-radius: 4px; padding: 2px 6px;"
        )
        header.addWidget(status_lbl)
        layout.addLayout(header)

        cat_lbl = QLabel(f"CATEGORY: {category.upper()}")
        cat_lbl.setStyleSheet("font-size: 10px; font-weight: bold; color: #7a9bb5;")
        layout.addWidget(cat_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setStyleSheet("font-size: 12px; color: #e8f4fd;")
        desc_lbl.setWordWrap(True)
        layout.addWidget(desc_lbl)


class AgentsPage(QWidget):
    """
    Subsystem & Tool registry overview.
    """
    def __init__(self, executor=None, parent=None):
        super().__init__(parent)
        self.executor = executor
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        title = QLabel("ARGORN SUBSYSTEMS & AGENT CAPABILITIES")
        title.setObjectName("sectionHeader")
        main_layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        grid = QGridLayout(container)
        grid.setSpacing(12)

        executor = self.executor
        if executor is None:
            from operations.task_executor import TaskExecutor
            executor = TaskExecutor()
        descriptions = {
            "open_app": "Launch a pre-approved Windows application through the registered application controller.",
            "close_app": "Close a pre-approved Windows application.",
            "system_status": "Read live CPU, RAM, disk, OS, and uptime metrics.",
            "check_cpu": "Read live CPU utilization and frequency.",
            "check_ram": "Read live RAM utilization.",
            "check_disk": "Read disk capacity for the selected drive.",
            "get_time": "Return the current local date and time.",
        }
        capabilities = [
            (item["name"].replace("_", " ").title(), "Registered Tool",
             descriptions.get(item["name"], f"Validated parameters: {', '.join(item['parameters']) or 'none'}"),
             "Registered" if item["registered"] else "Unavailable")
            for item in executor.tool_manifest()
        ]

        row, col = 0, 0
        for name, cat, desc, stat in capabilities:
            card = CapabilityCard(name, cat, desc, stat)
            grid.addWidget(card, row, col)
            col += 1
            if col > 1:
                col = 0
                row += 1

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)
