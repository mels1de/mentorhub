import json
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import BaseModel, SecretStr

from app.core.config import Settings
from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.llm.anthropic import THINKING_HEADROOM, AnthropicLLM
from app.integrations.ports import ChatMessage, TokenUsage

HELLO = [ChatMessage(role="user", content="hello")]


class Answer(BaseModel):
    score: int


def message(text: str, stop_reason: str | None = "end_turn") -> dict[str, Any]:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-test",
        "content": [{"type": "text", "text": text}] if text else [],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 7, "output_tokens": 2},
    }


def claude(
    status: int = 200, *, body: Any = None, events: list[dict[str, Any]] | None = None
) -> tuple[AnthropicLLM, list[dict[str, Any]]]:
    """The real SDK over a fake network: nothing leaves the process."""
    seen: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(json.loads(request.content))
        if events is None:
            return httpx2.Response(status, json=body)
        text = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
        return httpx2.Response(status, text=text, headers={"content-type": "text/event-stream"})

    client = anthropic.AsyncAnthropic(
        api_key="test",
        max_retries=0,
        http_client=anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler)),
    )
    return AnthropicLLM(client, "claude-test"), seen


def stream_events(*texts: str, stop_reason: str = "end_turn") -> list[dict[str, Any]]:
    return [
        {"type": "message_start", "message": message("", None)},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        *(
            {
                "type": "content_block_delta",
                "index": 0,
                "delta": {"type": "text_delta", "text": text},
            }
            for text in texts
        ),
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": stop_reason, "stop_sequence": None},
            "usage": {"output_tokens": 2},
        },
        {"type": "message_stop"},
    ]


async def collect(llm: AnthropicLLM) -> list[str | TokenUsage]:
    return [item async for item in llm.stream(HELLO, system="be brief", max_tokens=50)]


async def test_streams_text_and_ends_with_the_usage() -> None:
    llm, seen = claude(events=stream_events("Hi ", "there"))

    assert await collect(llm) == ["Hi ", "there", TokenUsage(7, 2)]
    assert seen[0]["system"] == "be brief"
    assert seen[0]["max_tokens"] == 50 + THINKING_HEADROOM


async def test_a_refusal_is_an_error() -> None:
    llm, _ = claude(events=stream_events(stop_reason="refusal"))

    with pytest.raises(IntegrationError):
        await collect(llm)


async def test_generate_returns_the_validated_answer() -> None:
    llm, seen = claude(body=message('{"score": 4}'))

    answer = await llm.generate(HELLO, system="", schema=Answer, max_tokens=50)

    assert answer.value == Answer(score=4)
    assert seen[0]["output_config"]["format"]["type"] == "json_schema"
    assert seen[0]["output_config"]["effort"] == "low"


async def test_a_cut_off_answer_is_an_error() -> None:
    llm, _ = claude(body=message('{"score": 4}', "max_tokens"))

    with pytest.raises(IntegrationError):
        await llm.generate(HELLO, system="", schema=Answer, max_tokens=50)


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (429, IntegrationUnavailableError),
        (529, IntegrationUnavailableError),
        (401, IntegrationError),
        (400, IntegrationError),
    ],
)
async def test_http_errors(status: int, error: type[IntegrationError]) -> None:
    llm, _ = claude(status, body={"type": "error", "error": {"type": "x", "message": "y"}})

    with pytest.raises(error) as caught:
        await collect(llm)
    assert type(caught.value) is error


def test_claude_needs_a_key() -> None:
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        Settings(_env_file=None, llm_provider="anthropic", anthropic_api_key=SecretStr(""))
