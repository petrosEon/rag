from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ChatRequest(BaseModel):
    user_id: str
    message: str = Field(min_length=1)
    session_id: str | None = None
    debug: bool = False


class SourceChunk(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    source: str
    chunk_index: int
    score: float
    content: str


class ToolCallRecord(BaseModel):
    name: str
    used: bool
    payload: dict


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sources: list[SourceChunk]
    tool_calls: list[ToolCallRecord] = []
    debug: dict | None = None


class SessionRead(ORMModel):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime


class MessageRead(ORMModel):
    id: str
    session_id: str
    user_id: str
    role: str
    content: str
    created_at: datetime


class SessionDetailResponse(BaseModel):
    session: SessionRead
    messages: list[MessageRead]
