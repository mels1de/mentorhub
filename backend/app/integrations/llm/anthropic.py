from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import contextmanager

import anthropic
import structlog
from anthropic.types import AssistantMessageParam, MessageParam, UserMessageParam
from pydantic import BaseModel, ValidationError

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import ChatMessage, Generated, TokenUsage

TIMEOUT = anthropic.Timeout(60.0, connect=3.0)
# max_tokens covers the model's thinking too, so a tight budget would cut the answer itself.
THINKING_HEADROOM = 4000
UNAVAILABLE = "The AI model is unavailable right now. Please try again later."

logger = structlog.stdlib.get_logger(__name__)


@contextmanager
def _translated_errors() -> Iterator[None]:
    try:
        yield
    except (
        anthropic.APIConnectionError,
        anthropic.RateLimitError,
        anthropic.InternalServerError,
    ) as exc:
        raise IntegrationUnavailableError(UNAVAILABLE) from exc
    except anthropic.APIStatusError as exc:
        # Wrong key, unknown model, no credit: ours to fix. The body may quote the prompt.
        logger.error("llm_refused_request", status=exc.status_code)
        raise IntegrationError("The AI model refused the request.") from exc


def _params(messages: Sequence[ChatMessage]) -> list[MessageParam]:
    return [
        UserMessageParam(role="user", content=m.content)
        if m.role == "user"
        else AssistantMessageParam(role="assistant", content=m.content)
        for m in messages
    ]


class AnthropicLLM:
    """Claude. The SDK retries timeouts, 429 and 5xx twice on its own."""

    def __init__(self, client: anthropic.AsyncAnthropic, model: str) -> None:
        self.client = client
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    async def generate[T: BaseModel](
        self, messages: Sequence[ChatMessage], *, system: str, schema: type[T], max_tokens: int
    ) -> Generated[T]:
        with _translated_errors():
            try:
                response = await self.client.messages.parse(
                    model=self._model,
                    system=system,
                    messages=_params(messages),
                    max_tokens=max_tokens + THINKING_HEADROOM,
                    output_config={"effort": "low"},
                    output_format=schema,
                )
            except ValidationError as exc:
                raise IntegrationError("The AI model gave an unusable answer.") from exc
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise IntegrationError("The AI model gave an unusable answer.")
        usage = TokenUsage(response.usage.input_tokens, response.usage.output_tokens)
        return Generated(value=response.parsed_output, usage=usage)

    async def stream(
        self, messages: Sequence[ChatMessage], *, system: str, max_tokens: int
    ) -> AsyncIterator[str | TokenUsage]:
        with _translated_errors():
            async with self.client.messages.stream(
                model=self._model,
                system=system,
                messages=_params(messages),
                max_tokens=max_tokens + THINKING_HEADROOM,
                output_config={"effort": "low"},
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
        if final.stop_reason == "refusal":
            raise IntegrationError("The AI model declined to answer this.")
        yield TokenUsage(final.usage.input_tokens, final.usage.output_tokens)
