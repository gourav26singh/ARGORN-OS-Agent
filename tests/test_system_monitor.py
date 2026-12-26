"""
Tests for operations/system_monitor.py
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from operations.system_monitor import SystemMonitor


def test_get_cpu_usage():
    monitor = SystemMonitor()
    cpu = monitor.get_cpu_usage()
    assert isinstance(cpu, dict)
    assert "percent" in cpu
    assert "count" in cpu
    assert "frequency" in cpu
    assert 0.0 <= cpu["percent"] <= 100.0
    assert cpu["count"] >= 1


def test_get_ram_usage():
    monitor = SystemMonitor()
    ram = monitor.get_ram_usage()
    assert isinstance(ram, dict)
    assert "total_gb" in ram
    assert "used_gb" in ram
    assert "free_gb" in ram
    assert "percent" in ram
    assert ram["total_gb"] > 0
    assert 0.0 <= ram["percent"] <= 100.0


def test_get_disk_usage():
    monitor = SystemMonitor()
    disk = monitor.get_disk_usage("C:\\")
    assert isinstance(disk, dict)
    assert "total_gb" in disk
    assert "used_gb" in disk
    assert "free_gb" in disk
    assert "percent" in disk
    assert disk["total_gb"] > 0
    assert 0.0 <= disk["percent"] <= 100.0


def test_get_system_info():
    monitor = SystemMonitor()
    info = monitor.get_system_info()
    assert isinstance(info, dict)
    assert "os" in info
    assert "hostname" in info
    assert "uptime_hours" in info
    assert info["uptime_hours"] >= 0


def test_format_status_message():
    monitor = SystemMonitor()
    status = monitor.get_full_status()
    message = monitor.format_status_message(status)
    assert isinstance(message, str)
    assert "AURIC SYSTEM STATUS REPORT" in message
    assert "CPU" in message
    assert "RAM" in message
