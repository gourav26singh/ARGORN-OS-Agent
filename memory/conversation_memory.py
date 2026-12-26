"""
AURIC - Conversation Memory
Stores and retrieves conversation exchanges from the database.
"""

from database.models import Conversation, Message
from memory.database import Database


class ConversationMemory:
    """Manages conversation history stored in MySQL."""

    def __init__(self, db: Database = None):
        self.db = db or Database()

    def add_exchange(
        self,
        user_input: str,
        response: str,
        intent: str = None,
        confidence: float = None,
    ) -> int:
        """
        Persist a user/AURIC exchange.

        Returns:
            The row id of the inserted record.
        """
        with self.db.session() as session:
            conversation = Conversation(user_id=self.db.settings.user_id)
            session.add(conversation)
            session.flush()
            session.add_all([
                Message(conversation_id=conversation.id, role="user", content=user_input),
                Message(conversation_id=conversation.id, role="assistant", content=response, intent=intent, confidence=confidence),
            ])
            return conversation.id

    def get_recent(self, limit: int = 10) -> list[dict]:
        """Return the most recent *limit* exchanges, newest first."""
        with self.db.session() as session:
            rows = session.query(Conversation, Message).join(Message, Message.conversation_id == Conversation.id).filter(Message.role == "assistant").order_by(Conversation.id.desc()).limit(limit).all()
            return [self._row(conversation, message) for conversation, message in rows]

    def get_all(self) -> list[dict]:
        """Return all conversation exchanges, oldest first."""
        with self.db.session() as session:
            rows = session.query(Conversation, Message).join(Message, Message.conversation_id == Conversation.id).filter(Message.role == "assistant").order_by(Conversation.id.asc()).all()
            return [self._row(conversation, message) for conversation, message in rows]

    def clear_history(self) -> bool:
        """Delete all conversation records."""
        try:
            with self.db.session() as session:
                session.query(Message).delete()
                session.query(Conversation).delete()
            return True
        except Exception:
            return False

    def search(self, query: str) -> list[dict]:
        """Search exchanges where user_input or response contains *query*."""
        needle = f"%{query}%"
        with self.db.session() as session:
            rows = session.query(Conversation, Message).join(Message, Message.conversation_id == Conversation.id).filter(Message.content.like(needle), Message.role == "assistant").order_by(Conversation.id.desc()).all()
            return [self._row(conversation, message) for conversation, message in rows]

    @staticmethod
    def _row(conversation, assistant):
        user = None
        for message in conversation.messages if hasattr(conversation, "messages") else []:
            if message.role == "user":
                user = message.content
        return {"id": conversation.id, "timestamp": conversation.created_at, "user_input": user or "", "auric_response": assistant.content, "intent": assistant.intent, "confidence": assistant.confidence}
