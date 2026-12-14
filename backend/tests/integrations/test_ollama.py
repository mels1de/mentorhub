import json
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.llm.ollama import OllamaEmbeddings, OllamaLLM
from app.integrations.ports import ChatMessage, TokenUsage

HELLO = [ChatMessage(role="user", content="hello")]


class Answer(BaseModel):
    score: int


def server(
    *replies: dict[str, Any], status: int = 200
) -> tuple[httpx.AsyncClient, list[dict[str, Any]]]:
    """Answers every request with the replies as JSON lines."""
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(status, text="\n".join(json.dumps(reply) for reply in replies))

    return httpx.AsyncClient(transport=httpx.MockTransport(handler)), seen


def piece(text: str, **extra: Any) -> dict[str, Any]:
    return {"message": {"role": "assistant", "content": text}, "done": False, **extra}


async def collect(llm: OllamaLLM) -> list[str | TokenUsage]:
    return [item async for item in llm.stream(HELLO, system="be brief", max_tokens=50)]


async def test_streams_text_and_ends_with_the_usage() -> None:
    http, seen = server(
        piece("Hi "), piece("there"), piece("", done=True, prompt_eval_count=7, eval_count=2)
    )

    items = await collect(OllamaLLM(http, "http://ai.test/", "small", threads=6))

    assert items == ["Hi ", "there", TokenUsage(7, 2)]
    assert seen[0]["messages"][0] == {"role": "system", "content": "be brief"}
    assert seen[0]["options"]["num_predict"] == 50
    assert seen[0]["options"]["num_thread"] == 6
    assert seen[0]["think"] is False


async def test_generate_constrains_and_validates_the_answer() -> None:
    http, seen = server(piece('{"score": 4}', done=True, prompt_eval_count=3, eval_count=5))

    answer = await OllamaLLM(http, "http://ai.test", "small").generate(
        HELLO, system="", schema=Answer, max_tokens=50
    )

    assert answer.value == Answer(score=4)
    assert answer.usage == TokenUsage(3, 5)
    assert seen[0]["format"] == Answer.model_json_schema()


async def test_an_answer_outside_the_schema_is_an_error() -> None:
    http, _ = server(piece('{"score": "many"}', done=True))

    with pytest.raises(IntegrationError):
        await OllamaLLM(http, "http://ai.test", "small").generate(
            HELLO, system="", schema=Answer, max_tokens=50
        )


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (500, IntegrationUnavailableError),
        (429, IntegrationUnavailableError),
        (404, IntegrationUnavailableError),
        (400, IntegrationError),
    ],
)
async def test_http_errors(status: int, error: type[IntegrationError]) -> None:
    http, _ = server({"error": "x"}, status=status)

    with pytest.raises(error) as caught:
        await collect(OllamaLLM(http, "http://ai.test", "small"))
    assert type(caught.value) is error


async def test_an_error_in_the_middle_of_a_stream() -> None:
    http, _ = server(piece("Hi"), {"error": "model crashed"})

    with pytest.raises(IntegrationUnavailableError):
        await collect(OllamaLLM(http, "http://ai.test", "small"))


async def test_embeddings_tell_questions_from_documents() -> None:
    http, seen = server({"embeddings": [[0.1, 0.2]]})
    client = OllamaEmbeddings(http, "http://ai.test", "embed")

    assert await client.embed(["cats"], kind="query") == [[0.1, 0.2]]
    await client.embed(["cats"], kind="document")

    assert seen[0]["input"] != seen[1]["input"]


async def test_a_missing_vector_is_an_error() -> None:
    http, _ = server({"embeddings": [[0.1]]})

    with pytest.raises(IntegrationError):
        await OllamaEmbeddings(http, "http://ai.test", "embed").embed(["a", "b"], kind="document")
