import time
from collections.abc import Sequence

import structlog
from pydantic import BaseModel

from app.integrations.exceptions import IntegrationError
from app.integrations.ports import ChatMessage, LLMClient, TokenUsage

logger = structlog.stdlib.get_logger(__name__)


def log_call(llm: LLMClient, feature: str, usage: TokenUsage, started: float) -> None:
    """Tokens and time per feature; never the prompt, it holds what people wrote."""
    logger.info(
        "llm_call",
        feature=feature,
        model=llm.model,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        seconds=round(time.perf_counter() - started, 2),
    )


async def complete(
    llm: LLMClient,
    messages: Sequence[ChatMessage],
    *,
    feature: str,
    system: str,
    max_tokens: int,
) -> str:
    """A whole plain-text answer."""
    started = time.perf_counter()
    parts: list[str] = []
    async for item in llm.stream(messages, system=system, max_tokens=max_tokens):
        if isinstance(item, TokenUsage):
            log_call(llm, feature, item, started)
        else:
            parts.append(item)
    answer = "".join(parts).strip()
    if not answer:
        raise IntegrationError("The AI model gave an empty answer.")
    return answer


async def generate[T: BaseModel](
    llm: LLMClient,
    messages: Sequence[ChatMessage],
    *,
    feature: str,
    system: str,
    schema: type[T],
    max_tokens: int,
) -> T:
    """An answer in the shape of `schema`."""
    started = time.perf_counter()
    answer = await llm.generate(messages, system=system, schema=schema, max_tokens=max_tokens)
    log_call(llm, feature, answer.usage, started)
    return answer.value
