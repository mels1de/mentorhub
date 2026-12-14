import json
from collections.abc import AsyncIterator, Sequence
from dataclasses import asdict
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import ChatMessage, EmbeddingKind, Generated, TokenUsage

# The read timeout is the longest silence: a CPU may need a minute to read a long prompt.
TIMEOUT = httpx.Timeout(120.0, connect=3.0)
CONTEXT_TOKENS = 8192
UNAVAILABLE = "The AI model is unavailable right now. Please try again later."
EMBED_BATCH = 32

# The task prefixes embeddinggemma was trained with; without them retrieval gets worse.
PREFIXES: dict[EmbeddingKind, str] = {
    "query": "task: search result | query: ",
    "document": "title: none | text: ",
}


def _check(response: httpx.Response) -> None:
    if response.status_code == 429 or response.status_code >= 500:
        raise IntegrationUnavailableError(UNAVAILABLE)
    if response.status_code == 404:
        # Ollama answers 404 for a model that is not pulled yet: `make ai-models`.
        raise IntegrationUnavailableError("The AI model is not installed on the server.")
    if response.is_error:
        raise IntegrationError("The AI model refused the request.")


def _threads(count: int | None) -> dict[str, int]:
    return {} if count is None else {"num_thread": count}


def _usage(data: dict[str, Any]) -> TokenUsage:
    return TokenUsage(
        input_tokens=data.get("prompt_eval_count", 0), output_tokens=data.get("eval_count", 0)
    )


class OllamaLLM:
    def __init__(
        self, http: httpx.AsyncClient, base_url: str, model: str, *, threads: int | None = None
    ) -> None:
        self.http = http
        self.url = f"{base_url.rstrip('/')}/api/chat"
        self._model = model
        self.options = _threads(threads)

    @property
    def model(self) -> str:
        return self._model

    async def generate[T: BaseModel](
        self, messages: Sequence[ChatMessage], *, system: str, schema: type[T], max_tokens: int
    ) -> Generated[T]:
        body = self._body(messages, system=system, max_tokens=max_tokens, temperature=0.2)
        try:
            response = await self.http.post(
                self.url,
                json=body | {"stream": False, "format": schema.model_json_schema()},
                timeout=TIMEOUT,
            )
        except httpx.HTTPError as exc:
            raise IntegrationUnavailableError(UNAVAILABLE) from exc
        _check(response)
        try:
            data = response.json()
            # The grammar guarantees JSON syntax, not lengths or our own validators.
            value = schema.model_validate_json(data["message"]["content"])
        except (ValueError, KeyError, ValidationError) as exc:
            raise IntegrationError("The AI model gave an unusable answer.") from exc
        return Generated(value=value, usage=_usage(data))

    async def stream(
        self, messages: Sequence[ChatMessage], *, system: str, max_tokens: int
    ) -> AsyncIterator[str | TokenUsage]:
        body = self._body(messages, system=system, max_tokens=max_tokens, temperature=0.3)
        try:
            async with self.http.stream(
                "POST", self.url, json=body | {"stream": True}, timeout=TIMEOUT
            ) as response:
                _check(response)
                async for line in response.aiter_lines():
                    data = json.loads(line)
                    if "error" in data:
                        raise IntegrationUnavailableError(UNAVAILABLE)
                    if text := data["message"]["content"]:
                        yield text
                    if data.get("done"):
                        yield _usage(data)
        except httpx.HTTPError as exc:
            raise IntegrationUnavailableError(UNAVAILABLE) from exc
        except (ValueError, KeyError) as exc:
            raise IntegrationError("The AI model gave an unusable answer.") from exc

    def _body(
        self,
        messages: Sequence[ChatMessage],
        *,
        system: str,
        max_tokens: int,
        temperature: float,
    ) -> dict[str, Any]:
        return {
            "model": self._model,
            # Reasoning first would take a small model on a CPU minutes per answer.
            "think": False,
            "messages": [{"role": "system", "content": system}, *map(asdict, messages)],
            "options": {
                # Ollama silently cuts the start of a prompt longer than num_ctx.
                "num_ctx": CONTEXT_TOKENS,
                "num_predict": max_tokens,
                "temperature": temperature,
                **self.options,
            },
        }


class OllamaEmbeddings:
    def __init__(
        self, http: httpx.AsyncClient, base_url: str, model: str, *, threads: int | None = None
    ) -> None:
        self.http = http
        self.url = f"{base_url.rstrip('/')}/api/embed"
        self._model = model
        self.options = _threads(threads)

    @property
    def model(self) -> str:
        return self._model

    async def embed(self, texts: Sequence[str], *, kind: EmbeddingKind) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBED_BATCH):
            batch = [PREFIXES[kind] + text for text in texts[start : start + EMBED_BATCH]]
            try:
                response = await self.http.post(
                    self.url,
                    json={"model": self._model, "input": batch, "options": self.options},
                    timeout=TIMEOUT,
                )
            except httpx.HTTPError as exc:
                raise IntegrationUnavailableError(UNAVAILABLE) from exc
            _check(response)
            try:
                vectors += response.json()["embeddings"]
            except (ValueError, KeyError, TypeError) as exc:
                raise IntegrationError("The AI model gave an unusable answer.") from exc
        if len(vectors) != len(texts):
            raise IntegrationError("The AI model gave an unusable answer.")
        return vectors
