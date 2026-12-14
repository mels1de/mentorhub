"""Ports: what business code needs from the outside world, independent of any vendor.

Adapters implement these with explicit timeouts and raise `IntegrationError` subclasses;
tests use in-memory fakes. Vendor SDK types never cross this boundary.
"""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Literal, Protocol

from pydantic import BaseModel

# --- object storage (S3 / RustFS / R2) -------------------------------------------------


@dataclass(frozen=True)
class PresignedUpload:
    url: str
    # The browser must send exactly these headers, or the signature check fails.
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ObjectPreview:
    size: int
    etag: str
    head: bytes


class ObjectStorage(Protocol):
    async def presign_upload(
        self, key: str, *, content_type: str, content_length: int, expires_in: timedelta
    ) -> PresignedUpload: ...

    async def presign_download(self, key: str, *, expires_in: timedelta) -> str: ...

    async def put(self, key: str, data: bytes, *, content_type: str) -> None: ...

    async def preview(self, key: str, *, length: int) -> ObjectPreview | None:
        """Size, version and first `length` bytes; None if there is no such object."""
        ...

    async def copy(self, source: str, target: str, *, etag: str, content_type: str) -> bool:
        """Copy that exact version; False if the source is gone or has changed since."""
        ...

    async def delete(self, key: str) -> None: ...


# --- email ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str
    html: str | None = None


class EmailSender(Protocol):
    async def send(self, message: EmailMessage) -> None: ...


# --- captcha (reCAPTCHA v3 / Turnstile) ------------------------------------------------


@dataclass(frozen=True)
class CaptchaResult:
    success: bool
    # reCAPTCHA v3 only; Turnstile gives a plain pass/fail.
    score: float | None = None
    # None: the provider did not say (Turnstile test keys).
    action: str | None = None


class CaptchaVerifier(Protocol):
    async def verify(self, token: str) -> CaptchaResult: ...


# --- geocoding -----------------------------------------------------------------------


@dataclass(frozen=True)
class GeoPoint:
    lat: float
    lng: float


@dataclass(frozen=True)
class Place:
    label: str
    point: GeoPoint
    city: str
    country: str | None = None


class Geocoder(Protocol):
    async def search(self, query: str, *, limit: int) -> list[Place]: ...


# --- LLM & embeddings ----------------------------------------------------------------


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Generated[T]:
    value: T
    usage: TokenUsage


class LLMClient(Protocol):
    @property
    def model(self) -> str: ...

    async def generate[T: BaseModel](
        self, messages: Sequence[ChatMessage], *, system: str, schema: type[T], max_tokens: int
    ) -> Generated[T]:
        """One answer that matches `schema`; IntegrationError if the model can't produce it."""
        ...

    def stream(
        self, messages: Sequence[ChatMessage], *, system: str, max_tokens: int
    ) -> AsyncIterator[str | TokenUsage]:
        """Pieces of text as they are written, then the usage as the last item."""
        ...


# Retrieval models embed documents and search queries differently.
type EmbeddingKind = Literal["document", "query"]


class EmbeddingClient(Protocol):
    @property
    def model(self) -> str: ...

    async def embed(self, texts: Sequence[str], *, kind: EmbeddingKind) -> list[list[float]]: ...
