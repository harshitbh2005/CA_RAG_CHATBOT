from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

    app_name: str = "ArthaCA — Indian Tax & Advisory RAG"
    debug: bool = False

    # LLM Providers
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    # Qdrant Vector Store
    qdrant_mode: Literal["local", "remote"] = "local"
    qdrant_local_path: str = str(BACKEND_DIR / "local_data" / "qdrant")
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "indian_tax_kb"

    # Embeddings & Reranker
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    sparse_model: str = "Qdrant/bm25"
    reranker_model: str = "ms-marco-MiniLM-L-12-v2"
    use_reranker: bool = True

    # Database
    database_url: str = f"sqlite+aiosqlite:///{(BACKEND_DIR / 'local_data' / 'ca_chatbot.db').as_posix()}"

    # Storage & Defaults
    upload_dir: str = str(BACKEND_DIR / "local_data" / "uploads")
    sample_docs_dir: str = str(ROOT_DIR / "data" / "sample_docs")
    default_tax_year: str = "AY 2025-26"
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
