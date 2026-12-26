"""
AURIC System Metrics Component
Real-time gauges for CPU, RAM, and Disk resources using QProgressBar and QTimer.
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar, QFrame
from PySide6.QtCore import QTimer, Qt

try:
    from operations.system_monitor import SystemMonitor
except ImportError:
    SystemMonitor = None

class SystemMetricsWidget(QFrame):
    """
    Live gauges for CPU, RAM, and Disk storage.
    Periodically refreshes metrics using QTimer.
    """
    def __init__(self, parent=None, update_interval_ms: int = 3000):
        super().__init__(parent)
        self.setObjectName("glowCard")
        self.monitor = SystemMonitor() if SystemMonitor else None
        self.update_interval_ms = update_interval_ms

        self._init_ui()
        self._start_timer()
        self.refresh_metrics()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        # Title
        title_label = QLabel("SYSTEM METRICS")
        title_label.setObjectName("sectionHeader")
        layout.addWidget(title_label)

        # CPU Row
        self.cpu_label = QLabel("CPU: 0%")
        self.cpu_label.setStyleSheet("font-size: 12px; color: #7a9bb5;")
        layout.addWidget(self.cpu_label)

        self.cpu_bar = QProgressBar()
        self.cpu_bar.setObjectName("cpuBar")
        self.cpu_bar.setRange(0, 100)
        self.cpu_bar.setValue(0)
        layout.addWidget(self.cpu_bar)

        # RAM Row
        self.ram_label = QLabel("RAM: 0 / 0 GB (0%)")
        self.ram_label.setStyleSheet("font-size: 12px; color: #7a9bb5;")
        layout.addWidget(self.ram_label)

        self.ram_bar = QProgressBar()
        self.ram_bar.setObjectName("ramBar")
        self.ram_bar.setRange(0, 100)
        self.ram_bar.setValue(0)
        layout.addWidget(self.ram_bar)

        # Disk Row
        self.disk_label = QLabel("Disk: 0 / 0 GB (0%)")
        self.disk_label.setStyleSheet("font-size: 12px; color: #7a9bb5;")
        layout.addWidget(self.disk_label)

        self.disk_bar = QProgressBar()
        self.disk_bar.setObjectName("diskBar")
        self.disk_bar.setRange(0, 100)
        self.disk_bar.setValue(0)
        layout.addWidget(self.disk_bar)

    def _start_timer(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_metrics)
        self.timer.start(self.update_interval_ms)

    def refresh_metrics(self):
        """Fetch latest system statistics and update bars."""
        if not self.monitor:
            try:
                import psutil
                cpu_pct = int(psutil.cpu_percent(interval=None))
                mem = psutil.virtual_memory()
                disk = psutil.disk_usage("C:\\")
                
                self.cpu_bar.setValue(cpu_pct)
                self.cpu_label.setText(f"CPU Load: {cpu_pct}%")

                ram_used_gb = mem.used / (1024**3)
                ram_total_gb = mem.total / (1024**3)
                ram_pct = int(mem.percent)
                self.ram_bar.setValue(ram_pct)
                self.ram_label.setText(f"RAM: {ram_used_gb:.1f} / {ram_total_gb:.1f} GB ({ram_pct}%)")

                disk_used_gb = disk.used / (1024**3)
                disk_total_gb = disk.total / (1024**3)
                disk_pct = int(disk.percent)
                self.disk_bar.setValue(disk_pct)
                self.disk_label.setText(f"Disk (C:): {disk_used_gb:.1f} / {disk_total_gb:.1f} GB ({disk_pct}%)")
            except Exception:
                pass
            return

        try:
            status = self.monitor.get_full_status()
            cpu = status.get("cpu", {})
            ram = status.get("ram", {})
            disk = status.get("disk", {})

            cpu_pct = int(cpu.get("percent", 0))
            self.cpu_bar.setValue(cpu_pct)
            self.cpu_label.setText(f"CPU Load: {cpu_pct}% ({cpu.get('count', 0)} cores)")

            ram_pct = int(ram.get("percent", 0))
            self.ram_bar.setValue(ram_pct)
            self.ram_label.setText(f"RAM: {ram.get('used_gb', 0):.1f} / {ram.get('total_gb', 0):.1f} GB ({ram_pct}%)")

            disk_pct = int(disk.get("percent", 0))
            self.disk_bar.setValue(disk_pct)
            self.disk_label.setText(f"Disk (C:): {disk.get('used_gb', 0):.1f} / {disk.get('total_gb', 0):.1f} GB ({disk_pct}%)")
        except Exception:
            pass
