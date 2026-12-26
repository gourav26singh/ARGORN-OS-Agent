"""
AURIC - System Monitor
Provides real-time CPU, RAM, disk, and system information using psutil.
"""

import os
import platform
import socket
import sys
import time
from datetime import datetime

import psutil


class SystemMonitor:
    """Monitors system resources and provides AURIC-formatted status reports."""

    def get_cpu_usage(self) -> dict:
        """Return current CPU usage statistics."""
        freq = psutil.cpu_freq()
        return {
            "percent": psutil.cpu_percent(interval=0.5),
            "count": psutil.cpu_count(logical=True),
            "frequency": round(freq.current, 2) if freq else 0.0,
        }

    def get_ram_usage(self) -> dict:
        """Return current RAM usage statistics in GB."""
        mem = psutil.virtual_memory()
        gb = 1024 ** 3
        return {
            "total_gb": round(mem.total / gb, 2),
            "used_gb": round(mem.used / gb, 2),
            "free_gb": round(mem.available / gb, 2),
            "percent": mem.percent,
        }

    def get_disk_usage(self, path: str = "C:\\") -> dict:
        """Return disk usage for the given path in GB."""
        disk = psutil.disk_usage(path)
        gb = 1024 ** 3
        return {
            "total_gb": round(disk.total / gb, 2),
            "used_gb": round(disk.used / gb, 2),
            "free_gb": round(disk.free / gb, 2),
            "percent": disk.percent,
        }

    def get_system_info(self) -> dict:
        """Return general system information."""
        boot_time = psutil.boot_time()
        uptime_seconds = time.time() - boot_time
        uptime_hours = uptime_seconds / 3600
        return {
            "os": platform.system(),
            "os_version": platform.version(),
            "hostname": socket.gethostname(),
            "python_version": sys.version.split()[0],
            "uptime_hours": round(uptime_hours, 2),
            "boot_time": datetime.fromtimestamp(boot_time).strftime("%Y-%m-%d %H:%M:%S"),
        }

    def get_full_status(self) -> dict:
        """Combine all system metrics into one status dict."""
        return {
            "cpu": self.get_cpu_usage(),
            "ram": self.get_ram_usage(),
            "disk": self.get_disk_usage(),
            "system": self.get_system_info(),
            "timestamp": datetime.now().isoformat(),
        }

    def format_status_message(self, status: dict) -> str:
        """Return a human-readable AURIC-personality status message."""
        cpu = status.get("cpu", {})
        ram = status.get("ram", {})
        disk = status.get("disk", {})
        sys_info = status.get("system", {})

        lines = [
            "⚡ ARGORN SYSTEM STATUS REPORT",
            "━" * 36,
            f"🖥  CPU      : {cpu.get('percent', 0):.1f}% load  |  "
            f"{cpu.get('count', 0)} cores  |  {cpu.get('frequency', 0):.0f} MHz",
            f"🧠 RAM      : {ram.get('used_gb', 0):.2f} GB used / "
            f"{ram.get('total_gb', 0):.2f} GB total  ({ram.get('percent', 0):.1f}%)",
            f"💾 Disk (C:): {disk.get('used_gb', 0):.1f} GB used / "
            f"{disk.get('total_gb', 0):.1f} GB total  ({disk.get('percent', 0):.1f}%)",
            f"🌐 Host     : {sys_info.get('hostname', 'unknown')}",
            f"🐍 Python   : {sys_info.get('python_version', 'unknown')}",
            f"⏱  Uptime   : {sys_info.get('uptime_hours', 0):.1f} hours",
        ]

        # Add advisory messages
        if ram.get("percent", 0) > 85:
            lines.append("⚠️  WARNING: Memory usage is critically high!")
        if cpu.get("percent", 0) > 90:
            lines.append("⚠️  WARNING: CPU is under heavy load.")
        if disk.get("percent", 0) > 90:
            lines.append("⚠️  WARNING: Disk space is running low.")

        return "\n".join(lines)
