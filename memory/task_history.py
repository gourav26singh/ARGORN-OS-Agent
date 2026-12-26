"""
AURIC - Task History
Tracks all executed tasks for auditing, learning, and replay.
"""

import json

from database.models import Task
from memory.database import Database


class TaskHistory:
    """Records and retrieves task execution history from the database."""

    def __init__(self, db: Database = None):
        self.db = db or Database()

    def add(
        self,
        intent: str,
        action: str,
        params: dict | str,
        success: bool,
        result: dict | str,
    ) -> int:
        """
        Record a task execution.

        Args:
            intent:  The user's intent (e.g. "open_app").
            action:  The concrete action executed.
            params:  Parameters dict (serialised to JSON for storage).
            success: Whether the task succeeded.
            result:  Result dict or message (serialised to JSON).

        Returns:
            Row id of the inserted record.
        """
        with self.db.session() as session:
            task = Task(user_id=self.db.settings.user_id, intent=intent, action=action,
                        params=json.dumps(params) if isinstance(params, dict) else str(params),
                        success=bool(success), result=json.dumps(result) if isinstance(result, dict) else str(result))
            session.add(task)
            session.flush()
            return task.id

    def get_recent(self, limit: int = 20) -> list[dict]:
        """Return the most recent *limit* task records, newest first."""
        with self.db.session() as session:
            return self._deserialise([self._row(task) for task in session.query(Task).order_by(Task.id.desc()).limit(limit).all()])

    def get_by_intent(self, intent: str) -> list[dict]:
        """Return all task records for the given intent."""
        with self.db.session() as session:
            return self._deserialise([self._row(task) for task in session.query(Task).filter(Task.intent == intent).order_by(Task.id.desc()).all()])

    def log_task(self, task_type, params, status, result):
        return self.add(task_type, task_type, params, status == "success", result)

    @staticmethod
    def _row(task):
        return {"id": task.id, "timestamp": task.timestamp, "intent": task.intent, "action": task.action, "params": task.params, "success": task.success, "result": task.result}

    # ------------------------------------------------------------------
    # Helper
    # ------------------------------------------------------------------

    @staticmethod
    def _deserialise(rows: list[dict]) -> list[dict]:
        """Attempt to parse JSON fields back to Python objects."""
        for row in rows:
            for field in ("params", "result"):
                raw = row.get(field)
                if raw:
                    try:
                        row[field] = json.loads(raw)
                    except (json.JSONDecodeError, TypeError):
                        pass
            row["success"] = bool(row.get("success"))
        return rows
