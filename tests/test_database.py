"""
Tests for memory/database.py and memory modules
"""

import os
import sys
import tempfile
import os
import pytest
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.connection import Database
from database.settings import DatabaseSettings
from memory.conversation_memory import ConversationMemory
from memory.user_preferences import UserPreferences
from memory.task_history import TaskHistory
from security.activity_logger import ActivityLogger


def test_database_and_all_tables():
    if not os.getenv("DB_PASSWORD"):
        pytest.skip("Set DB_PASSWORD and configure DB_TEST_NAME for MySQL integration tests")
    settings = DatabaseSettings.from_env()
    settings = DatabaseSettings(host=settings.host, port=settings.port,
                                name=os.getenv("DB_TEST_NAME", settings.name), user=settings.user,
                                password=settings.password, connect_timeout=settings.connect_timeout,
                                pool_size=1, max_overflow=0, user_id=settings.user_id)
    db = Database(settings)
    db.setup_schema()

    # 1. ConversationMemory
    cm = ConversationMemory(db)
    conv_id = cm.add_exchange(
        user_input="How is the system running?", response="All systems operational.",
        intent="system_status", confidence=0.98,
    )
    assert conv_id > 0
    recent_convs = cm.get_recent(5)
    assert len(recent_convs) == 1
    assert recent_convs[0]["intent"] == "system_status"
    assert recent_convs[0]["confidence"] == 0.98

    search_res = cm.search("operational")
    assert len(search_res) == 1

    # 2. UserPreferences
    up = UserPreferences(db)
    assert up.set("theme", "cyberpunk") is True
    assert up.get("theme") == "cyberpunk"
    assert up.set("theme", "dark") is True
    assert up.get("theme") == "dark"
    assert up.get_all().get("theme") == "dark"
    assert up.delete("theme") is True
    assert up.get("theme") is None

    # 3. TaskHistory
    th = TaskHistory(db)
    task_id = th.add("open_app", "open_app", {"app_name": "notepad"}, True, {"success": True, "message": "Launched notepad"})
    assert task_id > 0
    recent_tasks = th.get_recent(5)
    assert len(recent_tasks) == 1
    assert recent_tasks[0]["success"] is True
    assert recent_tasks[0]["params"]["app_name"] == "notepad"

    # 4. ActivityLogger
    al = ActivityLogger(db)
    al.log("AUTH_CHECK", "Verified user credentials")
    activities = al.get_recent_activity(10)
    assert len(activities) == 1
    assert activities[0]["event_type"] == "AUTH_CHECK"
    assert "Verified user credentials" in activities[0]["details"]

    db.close()
