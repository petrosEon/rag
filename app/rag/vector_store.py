from __future__ import annotations

import uuid
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.http import models as qdrant_models

from app.core.config import Settings


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_title: str
    source: str
    chunk_index: int
    score: float
    content: str
    metadata: dict


class UserScopedVectorStore:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = QdrantClient(url=settings.qdrant_url)
        self.collection_name = settings.qdrant_collection

    def ensure_collection(self) -> None:
        collections = {item.name for item in self.client.get_collections().collections}
        if self.collection_name in collections:
            return

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=qdrant_models.VectorParams(
                size=self.settings.embedding_dimension,
                distance=qdrant_models.Distance.COSINE,
            ),
        )
        self.client.create_payload_index(
            collection_name=self.collection_name,
            field_name="user_id",
            field_schema=qdrant_models.PayloadSchemaType.KEYWORD,
        )

    def upsert_chunks(
        self,
        *,
        user_id: str,
        document_id: str,
        document_title: str,
        source: str,
        chunks: list[str],
        embeddings: list[list[float]],
        metadata: dict | None = None,
    ) -> None:
        payloads = []
        points = []
        for index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
            chunk_id = str(uuid.uuid4())
            payload = {
                "chunk_id": chunk_id,
                "user_id": user_id,
                "document_id": document_id,
                "document_title": document_title,
                "source": source,
                "chunk_index": index,
                "content": chunk,
                "metadata": metadata or {},
            }
            payloads.append(payload)
            points.append(
                qdrant_models.PointStruct(
                    id=chunk_id,
                    vector=embedding,
                    payload=payload,
                )
            )

        if points:
            self.client.upsert(collection_name=self.collection_name, points=points)

    def search(self, *, user_id: str, query_embedding: list[float], limit: int) -> list[RetrievedChunk]:
        hits = self.client.query_points(
            collection_name=self.collection_name,
            query=query_embedding,
            limit=limit,
            with_payload=True,
            query_filter=qdrant_models.Filter(
                must=[
                    qdrant_models.FieldCondition(
                        key="user_id",
                        match=qdrant_models.MatchValue(value=user_id),
                    )
                ]
            ),
        ).points

        return [
            RetrievedChunk(
                chunk_id=str(hit.payload["chunk_id"]),
                document_id=str(hit.payload["document_id"]),
                document_title=str(hit.payload["document_title"]),
                source=str(hit.payload["source"]),
                chunk_index=int(hit.payload["chunk_index"]),
                score=float(hit.score or 0.0),
                content=str(hit.payload["content"]),
                metadata=dict(hit.payload.get("metadata", {})),
            )
            for hit in hits
        ]

    def delete_all(self) -> None:
        collections = {item.name for item in self.client.get_collections().collections}
        if self.collection_name in collections:
            self.client.delete_collection(self.collection_name)
