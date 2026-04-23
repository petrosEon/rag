from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "user-scoped-rag-demo"
    environment: str = "development"
    debug: bool = True
    api_prefix: str = "/api"

    sqlite_url: str = Field(default="sqlite:///./demo.db")
    qdrant_url: str = Field(default="http://localhost:6333")
    qdrant_collection: str = Field(default="user_chunks")
    embedding_dimension: int = Field(default=1536)

    openai_api_key: str | None = None
    openai_chat_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    top_k: int = 5
    chunk_size: int = 800
    chunk_overlap: int = 120
    history_window: int = 6

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
