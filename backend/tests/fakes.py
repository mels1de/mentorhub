"""In-memory implementations of the integration ports for tests."""

import hashlib
import re
import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from pydantic import BaseModel

from app.integrations.ports import (
    CaptchaResult,
    ChatMessage,
    EmailMessage,
    EmbeddingKind,
    Generated,
    ObjectPreview,
    Place,
    PresignedUpload,
    TokenUsage,
)
from app.modules.ai.models import EMBEDDING_DIMENSIONS
from app.modules.bookings.events import BookingEvent


@dataclass
class FakeStorage:
    objects: dict[str, tuple[bytes, str]] = field(default_factory=dict)

    async def presign_upload(
        self, key: str, *, content_type: str, content_length: int, expires_in: timedelta
    ) -> PresignedUpload:
        return PresignedUpload(
            url=f"https://storage.test/{key}?expires={int(expires_in.total_seconds())}",
            headers={"Content-Type": content_type},
        )

    async def presign_download(self, key: str, *, expires_in: timedelta) -> str:
        return f"https://storage.test/{key}?expires={int(expires_in.total_seconds())}"

    async def put(self, key: str, data: bytes, *, content_type: str) -> None:
        self.objects[key] = (data, content_type)

    async def preview(self, key: str, *, length: int) -> ObjectPreview | None:
        if key not in self.objects:
            return None
        data, _ = self.objects[key]
        return ObjectPreview(size=len(data), etag=self._etag(data), head=data[:length])

    async def copy(self, source: str, target: str, *, etag: str, content_type: str) -> bool:
        if source not in self.objects or self._etag(self.objects[source][0]) != etag:
            return False
        self.objects[target] = (self.objects[source][0], content_type)
        return True

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)

    @staticmethod
    def _etag(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()


@dataclass
class FakeEmailSender:
    outbox: list[EmailMessage] = field(default_factory=list)

    async def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)


@dataclass
class FakeCaptcha:
    result: CaptchaResult = field(default_factory=lambda: CaptchaResult(success=True, score=0.9))

    error: Exception | None = None
    tokens: list[str] = field(default_factory=list)

    async def verify(self, token: str) -> CaptchaResult:
        self.tokens.append(token)
        if self.error:
            raise self.error
        return self.result


@dataclass
class FakeGeocoder:
    places: list[Place] = field(default_factory=list)
    queries: list[str] = field(default_factory=list)

    async def search(self, query: str, *, limit: int) -> list[Place]:
        self.queries.append(query)
        return self.places[:limit]


@dataclass
class FakeLLM:
    reply: str = "fake reply"
    # What `generate` returns, as the dict the schema is built from.
    data: dict[str, Any] = field(default_factory=dict)
    error: Exception | None = None
    calls: list[Sequence[ChatMessage]] = field(default_factory=list)
    systems: list[str] = field(default_factory=list)

    @property
    def model(self) -> str:
        return "fake-model"

    async def generate[T: BaseModel](
        self, messages: Sequence[ChatMessage], *, system: str, schema: type[T], max_tokens: int
    ) -> Generated[T]:
        self._record(messages, system)
        if self.error:
            raise self.error
        return Generated(schema.model_validate(self.data), TokenUsage(10, 5))

    async def stream(
        self, messages: Sequence[ChatMessage], *, system: str, max_tokens: int
    ) -> AsyncIterator[str | TokenUsage]:
        self._record(messages, system)
        for word in self.reply.split():
            yield word + " "
        if self.error:
            raise self.error
        yield TokenUsage(10, 5)

    def _record(self, messages: Sequence[ChatMessage], system: str) -> None:
        self.calls.append(messages)
        self.systems.append(system)


@dataclass
class FakeEmbeddings:
    """Bag of words: texts that share words are close, so searches have predictable results."""

    size: int = EMBEDDING_DIMENSIONS
    texts: list[str] = field(default_factory=list)

    @property
    def model(self) -> str:
        return "fake-embeddings"

    async def embed(self, texts: Sequence[str], *, kind: EmbeddingKind) -> list[list[float]]:
        self.texts += texts
        return [self._vector(text) for text in texts]

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.size
        vector[0] = 0.01  # cosine distance is undefined for a zero vector
        for word in re.findall(r"\w+", text.lower()):
            # hash() of a str changes between runs.
            vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % self.size] += 1.0
        return vector


@dataclass
class FakeAuthMailer:
    verification: list[uuid.UUID] = field(default_factory=list)
    password_reset: list[uuid.UUID] = field(default_factory=list)
    login_codes: list[str] = field(default_factory=list)

    async def send_verification(self, user_id: uuid.UUID) -> None:
        self.verification.append(user_id)

    async def send_password_reset(self, user_id: uuid.UUID) -> None:
        self.password_reset.append(user_id)

    async def send_login_code(self, challenge_id: str) -> None:
        self.login_codes.append(challenge_id)


@dataclass
class FakeBookingNotifier:
    events: list[tuple[uuid.UUID, BookingEvent]] = field(default_factory=list)

    def record(self, booking_id: uuid.UUID, event: BookingEvent) -> None:
        self.events.append((booking_id, event))

    async def flush(self) -> None:
        return None


@dataclass
class FakePublisher:
    messages: list[tuple[uuid.UUID, dict[str, Any]]] = field(default_factory=list)

    async def publish(self, user_id: uuid.UUID, message: dict[str, Any]) -> None:
        self.messages.append((user_id, message))
