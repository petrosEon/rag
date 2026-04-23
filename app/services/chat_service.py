from __future__ import annotations

from openai import OpenAI
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import RetrievedChunk, UserScopedVectorStore
from app.schemas.chat import ChatResponse, SourceChunk, ToolCallRecord
from app.services.session_service import SessionService
from app.tools.user_tools import get_recent_user_activity, get_user_profile


SYSTEM_PROMPT = """You are a retrieval-first assistant for a website demo.
You may only answer using:
- retrieved context scoped to the current user
- explicit tool outputs scoped to the current user
- the current user message

Rules:
- Never invent facts.
- If the evidence is insufficient, say you do not know based on the available user data.
- Keep answers concise and useful.
- Never mention or infer data about other users.
- When possible, rely on retrieved context before tool data.
"""


class ChatService:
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
        self.session_service = SessionService(db)
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is not configured")
        self.client = OpenAI(api_key=settings.openai_api_key)

    def chat(self, *, user_id: str, message: str, session_id: str | None, debug: bool) -> ChatResponse:
        session = self.session_service.get_or_create_session(user_id=user_id, session_id=session_id)
        self.session_service.add_message(session_id=session.id, user_id=user_id, role="user", content=message)

        query_embedding = self.embedding_service.embed_query(message)
        retrieved = self.vector_store.search(
            user_id=user_id,
            query_embedding=query_embedding,
            limit=self.settings.top_k,
        )

        tool_calls = self._maybe_run_tools(user_id=user_id, message=message)
        history = self.session_service.get_recent_messages(
            session_id=session.id,
            limit=self.settings.history_window,
        )
        prompt = self._build_prompt(message=message, history=history, retrieved=retrieved, tool_calls=tool_calls)
        answer = self._generate_answer(prompt)
        self.session_service.add_message(session_id=session.id, user_id=user_id, role="assistant", content=answer)

        return ChatResponse(
            session_id=session.id,
            answer=answer,
            sources=[self._to_source(chunk) for chunk in retrieved],
            tool_calls=tool_calls,
            debug=(
                {
                    "retrieved_count": len(retrieved),
                    "history_count": len(history),
                }
                if debug
                else None
            ),
        )

    def _maybe_run_tools(self, *, user_id: str, message: str) -> list[ToolCallRecord]:
        lowered = message.lower()
        results: list[ToolCallRecord] = []

        if any(term in lowered for term in ["profile", "company", "plan", "account"]):
            payload = get_user_profile(self.db, user_id)
            results.append(ToolCallRecord(name="get_user_profile", used=True, payload=payload))

        if any(term in lowered for term in ["recent", "activity", "last", "did i", "what have i"]):
            payload = get_recent_user_activity(self.db, user_id)
            results.append(ToolCallRecord(name="get_recent_user_activity", used=True, payload=payload))

        return results

    def _build_prompt(
        self,
        *,
        message: str,
        history: list,
        retrieved: list[RetrievedChunk],
        tool_calls: list[ToolCallRecord],
    ) -> str:
        history_text = "\n".join(f"{item.role}: {item.content}" for item in history)
        context_text = "\n\n".join(
            f"[Doc: {chunk.document_title} | Chunk: {chunk.chunk_index} | Score: {chunk.score:.4f}]\n{chunk.content}"
            for chunk in retrieved
        )
        tool_text = "\n".join(f"{tool.name}: {tool.payload}" for tool in tool_calls) or "No tools used."

        return (
            f"{SYSTEM_PROMPT}\n\n"
            f"Conversation History:\n{history_text or 'No prior messages.'}\n\n"
            f"Retrieved Context:\n{context_text or 'No retrieved context.'}\n\n"
            f"Tool Output:\n{tool_text}\n\n"
            f"User Question:\n{message}\n"
        )

    def _generate_answer(self, prompt: str) -> str:
        response = self.client.responses.create(
            model=self.settings.openai_chat_model,
            input=prompt,
        )
        return response.output_text.strip()

    @staticmethod
    def _to_source(chunk: RetrievedChunk) -> SourceChunk:
        return SourceChunk(
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            document_title=chunk.document_title,
            source=chunk.source,
            chunk_index=chunk.chunk_index,
            score=chunk.score,
            content=chunk.content,
        )
