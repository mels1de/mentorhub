from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.exceptions import IntegrationUnavailableError
from app.modules.ai import conversations
from app.modules.ai.assistant import cited_sources
from app.modules.ai.indexing import Indexer
from app.modules.ai.knowledge_base import Chunk
from app.modules.ai.models import AITurn
from app.modules.ai.retrieval import FoundChunk
from tests.fakes import FakeEmbeddings, FakeLLM
from tests.modules.ai.helpers import events
from tests.modules.auth.helpers import bearer, create_user, login

CHAT = "/api/v1/ai/chat"
CONVERSATIONS = "/api/v1/ai/conversations"

type Headers = dict[str, str]


@pytest.fixture
async def articles(db_session: AsyncSession) -> None:
    await Indexer(db_session, FakeEmbeddings()).knowledge(
        [
            Chunk("cancelling", 0, "How do I cancel?", "Cancelling. cancel session\nPress Cancel."),
            Chunk("prices", 0, "How do I pay?", "Prices. pay money\nIn cash."),
        ]
    )


async def ask(api: AsyncClient, headers: Headers, question: str, **extra: Any) -> Any:
    response = await api.post(CHAT, json={"question": question, **extra}, headers=headers)
    return events(response)[-1]


def test_only_cited_sources_are_kept() -> None:
    found = [FoundChunk("a", f"Title {n}", f"Topic. Title {n}\nBody {n}") for n in (1, 2, 3)]

    sources = cited_sources("First [1]. Both [1, 3]. Made up [9].", found)

    assert [(source.number, source.title, source.content) for source in sources] == [
        (1, "Title 1", "Body 1"),
        (3, "Title 3", "Body 3"),
    ]
    assert cited_sources("No idea.", found) == []


@pytest.mark.integration
@pytest.mark.usefixtures("articles")
async def test_an_answer_is_streamed_and_then_saved(
    ai_api: AsyncClient, mentee: Headers, llm: FakeLLM
) -> None:
    llm.reply = "Press Cancel [1]."

    response = await ai_api.post(CHAT, json={"question": "how to cancel a session"}, headers=mentee)

    *deltas, done = events(response)
    assert "".join(delta["text"] for delta in deltas).strip() == "Press Cancel [1]."
    assert done["turn"]["sources"] == [
        {"number": 1, "title": "How do I cancel?", "content": "Press Cancel."}
    ]
    saved = await ai_api.get(f"{CONVERSATIONS}/{done['conversation_id']}", headers=mentee)
    assert saved.json()["title"] == "how to cancel a session"
    assert saved.json()["turns"] == [done["turn"]]
    listed = await ai_api.get(CONVERSATIONS, headers=mentee)
    assert [item["id"] for item in listed.json()["items"]] == [done["conversation_id"]]


@pytest.mark.integration
@pytest.mark.usefixtures("articles")
async def test_a_follow_up_sees_the_history(
    ai_api: AsyncClient, mentee: Headers, llm: FakeLLM, embeddings: FakeEmbeddings
) -> None:
    llm.reply = "Press Cancel [1]."
    first = await ask(ai_api, mentee, "how to cancel a session")

    second = await ask(ai_api, mentee, "and then?", conversation_id=first["conversation_id"])

    assert second["turn"]["position"] == 2
    question, answer, prompt = llm.calls[1]
    assert (question.role, question.content) == ("user", "how to cancel a session")
    assert (answer.role, answer.content) == ("assistant", "Press Cancel.")
    assert "and then?" in prompt.content
    assert embeddings.texts[-1] == "how to cancel a session\nand then?"


@pytest.mark.integration
@pytest.mark.usefixtures("articles")
async def test_a_failed_answer_is_not_saved(
    ai_api: AsyncClient, db_session: AsyncSession, mentee: Headers, llm: FakeLLM
) -> None:
    llm.error = IntegrationUnavailableError("The model is down.")

    last = await ask(ai_api, mentee, "how to cancel")

    assert last == {"type": "failed", "detail": "The model is down."}
    assert await db_session.scalar(select(func.count()).select_from(AITurn)) == 0


@pytest.mark.integration
@pytest.mark.usefixtures("articles")
async def test_other_peoples_conversations_do_not_exist(
    ai_api: AsyncClient, db_session: AsyncSession, mentee: Headers
) -> None:
    mine = (await ask(ai_api, mentee, "how to cancel"))["conversation_id"]
    await create_user(db_session, "other@example.com")
    other = bearer(await login(ai_api, "other@example.com"))
    url = f"{CONVERSATIONS}/{mine}"

    assert (await ai_api.get(url, headers=other)).status_code == 404
    assert (await ai_api.delete(url, headers=other)).status_code == 404
    body = {"question": "what did they ask?", "conversation_id": mine}
    assert (await ai_api.post(CHAT, json=body, headers=other)).status_code == 404
    assert (await ai_api.get(CONVERSATIONS, headers=other)).json()["items"] == []


@pytest.mark.integration
@pytest.mark.usefixtures("articles")
async def test_delete(ai_api: AsyncClient, mentee: Headers) -> None:
    url = f"{CONVERSATIONS}/{(await ask(ai_api, mentee, 'how to cancel'))['conversation_id']}"

    assert (await ai_api.delete(url, headers=mentee)).status_code == 204
    assert (await ai_api.get(url, headers=mentee)).status_code == 404


@pytest.mark.integration
@pytest.mark.usefixtures("articles")
async def test_a_full_conversation(
    ai_api: AsyncClient, mentee: Headers, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(conversations, "MAX_TURNS", 1)
    first = await ask(ai_api, mentee, "how to cancel")

    body = {"question": "and then?", "conversation_id": first["conversation_id"]}
    response = await ai_api.post(CHAT, json=body, headers=mentee)

    assert response.status_code == 409
    assert response.json()["code"] == "conversation_full"


@pytest.mark.integration
async def test_needs_a_login_and_a_question(ai_api: AsyncClient, mentee: Headers) -> None:
    assert (await ai_api.post(CHAT, json={"question": "hello"})).status_code == 401
    assert (await ai_api.get(CONVERSATIONS)).status_code == 401
    empty = await ai_api.post(CHAT, json={"question": "  "}, headers=mentee)
    assert empty.status_code == 422
