"""Builds the configured AI providers and vector store.

Other modules must call these functions through the module
(``from app.rag import factory; factory.get_llm_provider()``) so tests and
alternative deployments can substitute implementations.
"""

from functools import lru_cache
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings
from app.core.exceptions import ProviderNotConfiguredError
from app.rag.chroma_store import ChromaVectorStore
from app.rag.embeddings import EmbeddingProvider, OpenAICompatibleEmbeddings
from app.rag.llm import LLMProvider, OpenAICompatibleLLM
from app.rag.vector_store import VectorStore


@lru_cache
def get_embedding_provider() -> EmbeddingProvider:
    settings = get_settings()
    key = settings.resolved_embedding_api_key
    if key is None or not key.get_secret_value():
        raise ProviderNotConfiguredError(
            "The AI embedding service is not configured. Please contact the administrator."
        )
    return OpenAICompatibleEmbeddings(
        base_url=settings.resolved_embedding_base_url,
        api_key=key.get_secret_value(),
        model=settings.embedding_model,
        batch_size=settings.embedding_batch_size,
        timeout=settings.ai_request_timeout_seconds,
        max_retries=settings.ai_max_retries,
    )


@lru_cache
def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    key = settings.llm_api_key
    if key is None or not key.get_secret_value():
        raise ProviderNotConfiguredError(
            "The AI language model is not configured. Please contact the administrator."
        )
    return OpenAICompatibleLLM(
        base_url=settings.llm_base_url,
        api_key=key.get_secret_value(),
        model=settings.llm_model,
        timeout=settings.ai_request_timeout_seconds,
        max_retries=settings.ai_max_retries,
    )


@lru_cache
def get_vector_store() -> VectorStore:
    settings = get_settings()
    path = Path(settings.vector_store_path)
    if not path.is_absolute():
        path = BACKEND_DIR / path
    return ChromaVectorStore(path=str(path), embedding_model=settings.embedding_model)


def reset_factory_caches() -> None:
    get_embedding_provider.cache_clear()
    get_llm_provider.cache_clear()
    get_vector_store.cache_clear()
