from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class IngestTextRequest(BaseModel):
    user_id: str
    title: str
    content: str = Field(min_length=1)
    source: str = "manual"


class IngestTextResponse(BaseModel):
    document_id: str
    chunk_count: int


class DocumentRead(ORMModel):
    id: str
    user_id: str
    title: str
    source: str
    raw_text: str
    created_at: datetime
