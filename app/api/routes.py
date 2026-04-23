from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.models import ChatMessage, ChatSession, User
from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import UserScopedVectorStore
from app.schemas.chat import ChatRequest, ChatResponse, SessionDetailResponse
from app.schemas.documents import IngestTextRequest, IngestTextResponse
from app.schemas.health import HealthResponse
from app.schemas.seed import SeedResponse
from app.services.chat_service import ChatService
from app.services.ingestion_service import IngestionService
from app.services.seed_service import SeedService
from app.services.session_service import SessionOwnershipError

router = APIRouter()


def build_embedding_service(settings: Settings = Depends(get_settings)) -> EmbeddingService:
    return EmbeddingService(settings)


def build_vector_store(settings: Settings = Depends(get_settings)) -> UserScopedVectorStore:
    return UserScopedVectorStore(settings)


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(status="ok", app_name=settings.app_name)


@router.post("/seed-demo-data", response_model=SeedResponse)
def seed_demo_data(
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> SeedResponse:
    try:
        vector_store = UserScopedVectorStore(settings)
        vector_store.delete_all()
        vector_store.ensure_collection()

        ingestion_service = IngestionService(
            db=db,
            settings=settings,
            embedding_service=EmbeddingService(settings),
            vector_store=vector_store,
        )
        service = SeedService(db, ingestion_service)
        users_created, documents_indexed = service.reset_and_seed()
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    db.commit()
    return SeedResponse(users_created=users_created, documents_indexed=documents_indexed)


@router.post("/ingest/text", response_model=IngestTextResponse)
def ingest_text(
    payload: IngestTextRequest,
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> IngestTextResponse:
    try:
        vector_store = UserScopedVectorStore(settings)
        vector_store.ensure_collection()
        service = IngestionService(
            db=db,
            settings=settings,
            embedding_service=EmbeddingService(settings),
            vector_store=vector_store,
        )
        document, chunk_count = service.ingest_text(
            user_id=payload.user_id,
            title=payload.title,
            content=payload.content,
            source=payload.source,
        )
    except ValueError as exc:
        status_code = 404 if str(exc) == "user not found" else 500
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc

    db.commit()
    return IngestTextResponse(document_id=document.id, chunk_count=chunk_count)


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    db: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    try:
        vector_store = UserScopedVectorStore(settings)
        vector_store.ensure_collection()
        service = ChatService(
            db=db,
            settings=settings,
            embedding_service=EmbeddingService(settings),
            vector_store=vector_store,
        )
        response = service.chat(
            user_id=payload.user_id,
            message=payload.message,
            session_id=payload.session_id,
            debug=payload.debug,
        )
    except SessionOwnershipError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    db.commit()
    return response


@router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
def get_session(
    session_id: str,
    user_id: str = Query(...),
    db: Session = Depends(get_db_session),
) -> SessionDetailResponse:
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="session not found")
    if session.user_id != user_id:
        raise HTTPException(status_code=403, detail="session does not belong to user")

    messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id, ChatMessage.user_id == user_id)
            .order_by(ChatMessage.created_at.asc())
        ).all()
    )
    return SessionDetailResponse(session=session, messages=messages)


@router.get("/debug/search")
def debug_search(
    user_id: str,
    query: str,
    limit: int = Query(default=5, ge=1, le=20),
    settings: Settings = Depends(get_settings),
) -> dict:
    try:
        vector_store = UserScopedVectorStore(settings)
        vector_store.ensure_collection()
        embedding_service = EmbeddingService(settings)
        results = vector_store.search(
            user_id=user_id,
            query_embedding=embedding_service.embed_query(query),
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {
        "items": [
            {
                "chunk_id": item.chunk_id,
                "document_id": item.document_id,
                "document_title": item.document_title,
                "score": item.score,
                "content": item.content,
            }
            for item in results
        ]
    }


@router.get("/users")
def list_users(db: Session = Depends(get_db_session)) -> dict:
    rows = list(db.scalars(select(User).order_by(User.email)).all())
    return {
        "items": [
            {
                "id": row.id,
                "name": row.name,
                "email": row.email,
            }
            for row in rows
        ]
    }
