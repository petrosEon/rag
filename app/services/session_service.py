from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChatMessage, ChatSession


class SessionOwnershipError(ValueError):
    pass


class SessionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create_session(self, *, user_id: str, session_id: str | None) -> ChatSession:
        if session_id:
            session = self.db.get(ChatSession, session_id)
            if not session:
                raise SessionOwnershipError("session not found")
            if session.user_id != user_id:
                raise SessionOwnershipError("session does not belong to user")
            return session

        session = ChatSession(user_id=user_id)
        self.db.add(session)
        self.db.flush()
        return session

    def add_message(self, *, session_id: str, user_id: str, role: str, content: str) -> ChatMessage:
        message = ChatMessage(session_id=session_id, user_id=user_id, role=role, content=content)
        self.db.add(message)
        self.db.flush()
        return message

    def get_recent_messages(self, *, session_id: str, limit: int) -> list[ChatMessage]:
        return list(
            self.db.scalars(
                select(ChatMessage)
                .where(ChatMessage.session_id == session_id)
                .order_by(ChatMessage.created_at.desc())
                .limit(limit)
            ).all()
        )[::-1]
