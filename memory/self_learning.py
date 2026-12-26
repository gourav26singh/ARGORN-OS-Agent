"""
memory/self_learning.py
Lightweight local SQLite self-learning loop for ARGORN.
Records command outcomes, learns successful resolutions/aliases,
and prevents repeating failed routes.
"""

import json
import logging
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger("ARGORN.SelfLearning")


class SelfLearner:
    """Persistent local learning store for command routing and error recovery."""

    def __init__(self, db_path: Optional[Path] = None):
        if db_path is None:
            try:
                import config
                db_path = Path(config.MEMORY_DIR) / "argorn_learning.db"
            except Exception:
                db_path = Path("memory") / "argorn_learning.db"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS command_experiences (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    normalized_text TEXT NOT NULL,
                    raw_text TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    action TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    success INTEGER NOT NULL,
                    error_message TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS learned_mappings (
                    normalized_text TEXT PRIMARY KEY,
                    intent TEXT NOT NULL,
                    action TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    success_count INTEGER DEFAULT 1,
                    fail_count INTEGER DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def normalize_key(text: str) -> str:
        clean = re.sub(r"[^\w\s.\\:/-]", " ", (text or "").strip().lower())
        return re.sub(r"\s+", " ", clean).strip()

    def record_outcome(
        self,
        raw_text: str,
        intent: str,
        action: str,
        params: Dict[str, Any],
        success: bool,
        error_message: str = "",
    ) -> None:
        """Record an execution outcome and update learned mappings."""
        key = self.normalize_key(raw_text)
        if not key or action in {"reason", "chat", "none"}:
            return
        now = datetime.now(timezone.utc).isoformat()
        params_json = json.dumps(params or {}, ensure_ascii=False)
        try:
            with closing(self._connect()) as conn:
                conn.execute(
                    """
                    INSERT INTO command_experiences
                    (normalized_text, raw_text, intent, action, params_json, success, error_message, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (key, raw_text, intent, action, params_json, 1 if success else 0, error_message[:300], now),
                )
                if success:
                    conn.execute(
                        """
                        INSERT INTO learned_mappings (normalized_text, intent, action, params_json, success_count, fail_count, updated_at)
                        VALUES (?, ?, ?, ?, 1, 0, ?)
                        ON CONFLICT(normalized_text) DO UPDATE SET
                            intent = excluded.intent,
                            action = excluded.action,
                            params_json = excluded.params_json,
                            success_count = learned_mappings.success_count + 1,
                            updated_at = excluded.updated_at
                        """,
                        (key, intent, action, params_json, now),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE learned_mappings
                        SET fail_count = fail_count + 1, updated_at = ?
                        WHERE normalized_text = ? AND action = ?
                        """,
                        (now, key, action),
                    )
                conn.commit()
        except Exception as exc:
            logger.debug("SelfLearner.record_outcome skipped: %s", exc)

    def lookup(self, text: str) -> Optional[Dict[str, Any]]:
        """Return a previously proven plan if success_count > fail_count."""
        key = self.normalize_key(text)
        if not key:
            return None
        try:
            with closing(self._connect()) as conn:
                row = conn.execute(
                    """
                    SELECT intent, action, params_json, success_count, fail_count
                    FROM learned_mappings
                    WHERE normalized_text = ?
                    """,
                    (key,),
                ).fetchone()
            if row and row["success_count"] > row["fail_count"]:
                return {
                    "intent": row["intent"],
                    "action": row["action"],
                    "params": json.loads(row["params_json"]),
                    "success_count": row["success_count"],
                }
        except Exception as exc:
            logger.debug("SelfLearner.lookup failed: %s", exc)
        return None

    def get_stats(self) -> Dict[str, int]:
        try:
            with closing(self._connect()) as conn:
                total = conn.execute("SELECT COUNT(*) FROM command_experiences").fetchone()[0]
                learned = conn.execute("SELECT COUNT(*) FROM learned_mappings WHERE success_count > fail_count").fetchone()[0]
                return {"experiences": total, "learned_rules": learned}
        except Exception:
            return {"experiences": 0, "learned_rules": 0}
