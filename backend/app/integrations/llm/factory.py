import anthropic
import httpx

from app.core.config import Settings
from app.integrations.llm.anthropic import TIMEOUT, AnthropicLLM
from app.integrations.llm.ollama import OllamaEmbeddings, OllamaLLM
from app.integrations.ports import EmbeddingClient, LLMClient


def create_llm(settings: Settings, http: httpx.AsyncClient) -> LLMClient | None:
    if settings.llm_provider == "ollama":
        return OllamaLLM(
            http, settings.ollama_url, settings.ollama_model, threads=settings.ollama_threads
        )
    if settings.llm_provider == "anthropic":
        key = settings.anthropic_api_key.get_secret_value()
        client = anthropic.AsyncAnthropic(api_key=key, timeout=TIMEOUT)
        return AnthropicLLM(client, settings.anthropic_model)
    return None


def create_embeddings(settings: Settings, http: httpx.AsyncClient) -> EmbeddingClient | None:
    """Always local: Anthropic has no embeddings API, and the vectors must come from one model."""
    if not settings.embeddings_enabled:
        return None
    return OllamaEmbeddings(
        http, settings.ollama_url, settings.embedding_model, threads=settings.ollama_threads
    )
