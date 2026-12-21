"""Centralised, environment-driven application settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = BACKEND_DIR / "data" / "supportpilot.db"
DEFAULT_UPLOAD_DIR = BACKEND_DIR / "data" / "uploads"
DEFAULT_VECTOR_STORE_DIR = BACKEND_DIR / "data" / "chroma_db"


class Settings(BaseSettings):
    """Application settings loaded from environment variables / ``backend/.env``.

    Secrets (Firebase credentials, API keys) are never given defaults here.
    """

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SupportPilot AI"
    environment: str = "development"
    log_level: str = "INFO"
    # Interactive API docs (/docs). Defaults to on in development, off in production.
    enable_docs: bool | None = None

    # SQLite by default (existing dev database). Use a PostgreSQL URL such as
    # ``postgresql+psycopg://user:pass@host:5432/supportpilot`` in production.
    database_url: str = f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"

    # Apply pending Alembic migrations automatically when the API starts.
    auto_migrate: bool = True

    # Comma separated list of allowed browser origins.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- Document uploads & ingestion -----------------------------------
    upload_dir: str = str(DEFAULT_UPLOAD_DIR)
    max_upload_size_mb: int = 10
    # Chunking is measured in characters.
    chunk_size: int = 1000
    chunk_overlap: int = 200

    # --- AI providers (any OpenAI-compatible API) -----------------------
    # Works with OpenAI, Groq, Together, Ollama, vLLM, LM Studio, ... by
    # pointing the base URL at the provider. No keys are ever defaulted.
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr | None = None
    llm_model: str = "gpt-4o-mini"

    embedding_base_url: str | None = None  # falls back to LLM_BASE_URL
    embedding_api_key: SecretStr | None = None  # falls back to LLM_API_KEY
    embedding_model: str = "text-embedding-3-small"
    embedding_batch_size: int = 64

    ai_request_timeout_seconds: float = 60.0
    ai_max_retries: int = 2

    # --- Vector store (ChromaDB, persisted on local disk) ----------------
    vector_store_path: str = str(DEFAULT_VECTOR_STORE_DIR)

    # --- Retrieval --------------------------------------------------------
    retrieval_top_k: int = 5
    # Minimum cosine similarity (0-1) for a chunk to count as relevant.
    retrieval_similarity_threshold: float = 0.3
    # Upper bound on characters of retrieved context placed in the prompt.
    max_context_chars: int = 6000

    # --- Customer chat ----------------------------------------------------
    # How many previous messages are sent to the LLM as conversation context.
    chat_history_messages: int = 10
    max_messages_per_conversation: int = 200

    # --- Support team ------------------------------------------------------
    team_invite_expiry_days: int = 7
    max_team_members_per_business: int = 25

    # --- Rate limiting (in-memory, per API process) -----------------------
    rate_limit_enabled: bool = True
    # Only enable behind a trusted reverse proxy that sets X-Forwarded-For.
    trust_proxy_headers: bool = False
    rate_limit_new_conversations_per_minute: int = 10  # per client IP
    rate_limit_messages_per_minute: int = 20  # per conversation
    rate_limit_requests_per_minute: int = 120  # per client IP, public chat
    rate_limit_preview_per_minute: int = 20  # per signed-in user
    rate_limit_invite_accept_per_minute: int = 10  # per signed-in user

    @model_validator(mode="after")
    def _validate_ai_settings(self) -> "Settings":
        if not 1 <= self.retrieval_top_k <= 20:
            raise ValueError("RETRIEVAL_TOP_K must be between 1 and 20")
        if not 0.0 <= self.retrieval_similarity_threshold <= 1.0:
            raise ValueError("RETRIEVAL_SIMILARITY_THRESHOLD must be between 0 and 1")
        if self.embedding_batch_size < 1:
            raise ValueError("EMBEDDING_BATCH_SIZE must be at least 1")
        if self.chat_history_messages < 0:
            raise ValueError("CHAT_HISTORY_MESSAGES must not be negative")
        if self.team_invite_expiry_days < 1:
            raise ValueError("TEAM_INVITE_EXPIRY_DAYS must be at least 1")
        if self.max_team_members_per_business < 1:
            raise ValueError("MAX_TEAM_MEMBERS_PER_BUSINESS must be at least 1")
        if self.max_messages_per_conversation < 2:
            raise ValueError("MAX_MESSAGES_PER_CONVERSATION must be at least 2")
        return self

    @model_validator(mode="after")
    def _validate_ingestion_settings(self) -> "Settings":
        if self.max_upload_size_mb < 1:
            raise ValueError("MAX_UPLOAD_SIZE_MB must be at least 1")
        if self.chunk_size < 100:
            raise ValueError("CHUNK_SIZE must be at least 100 characters")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be >= 0 and smaller than CHUNK_SIZE")
        return self

    @field_validator("database_url")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("DATABASE_URL must not be empty")
        return value.strip()

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def docs_enabled(self) -> bool:
        return self.enable_docs if self.enable_docs is not None else not self.is_production

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def resolved_embedding_base_url(self) -> str:
        return (self.embedding_base_url or self.llm_base_url).rstrip("/")

    @property
    def resolved_embedding_api_key(self) -> SecretStr | None:
        return self.embedding_api_key or self.llm_api_key

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
