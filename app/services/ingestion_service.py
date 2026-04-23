from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Document, User
from app.rag.chunking import chunk_text
from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import UserScopedVectorStore


class IngestionService:
    def __init__(
        self,
        *,
        db: Session,
        settings: Settings,
        embedding_service: EmbeddingService,
        vector_store: UserScopedVectorStore,
    ) -> None:
        self.db = db
        self.settings = settings
        self.embedding_service = embedding_service
        self.vector_store = vector_store

    def ingest_text(self, *, user_id: str, title: str, content: str, source: str) -> tuple[Document, int]:
        user = self.db.get(User, user_id)
        if not user:
            raise ValueError("user not found")

        document = Document(user_id=user_id, title=title, source=source, raw_text=content)
        self.db.add(document)
        self.db.flush()

        chunks = chunk_text(content, self.settings.chunk_size, self.settings.chunk_overlap)
        embeddings = self.embedding_service.embed_texts(chunks)
        self.vector_store.upsert_chunks(
            user_id=user_id,
            document_id=document.id,
            document_title=title,
            source=source,
            chunks=chunks,
            embeddings=embeddings,
            metadata={"title": title},
        )
        return document, len(chunks)
