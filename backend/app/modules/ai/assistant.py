import re
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

import structlog
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import AppError
from app.db.session import SessionDep, SessionFactoryDep
from app.integrations.exceptions import IntegrationError
from app.integrations.ports import ChatMessage, LLMClient, TokenUsage
from app.modules.ai.calls import log_call
from app.modules.ai.conversations import ConversationService, ConversationServiceDep
from app.modules.ai.dependencies import AIQuota, EmbeddingsDep, LLMDep
from app.modules.ai.prompts import ASSISTANT_SYSTEM, question_block
from app.modules.ai.retrieval import FoundChunk, Retriever
from app.modules.ai.schemas import (
    AnswerDelta,
    AnswerDone,
    AnswerFailed,
    ChatRequest,
    Source,
    TurnRead,
)
from app.modules.auth.dependencies import CurrentUser

SOURCES = 4
HISTORY_TURNS = 3
ANSWER_MAX_TOKENS = 500

logger = structlog.stdlib.get_logger(__name__)


def cited_sources(answer: str, found: list[FoundChunk]) -> list[Source]:
    """The sources the answer refers to. Numbers the model made up match nothing."""
    numbers = {int(n) for group in re.findall(r"\[([\d,\s]+)\]", answer) for n in _numbers(group)}
    return [
        Source(number=number, title=chunk.title, content=chunk.content.partition("\n")[2])
        for number, chunk in enumerate(found, start=1)
        if number in numbers
    ]


def _numbers(group: str) -> list[str]:
    return re.findall(r"\d{1,3}", group)


@dataclass(frozen=True)
class Answer:
    """One question on its way to an answer. Opens a session only to save the result."""

    user_id: uuid.UUID
    conversation_id: uuid.UUID | None
    question: str
    messages: list[ChatMessage]
    found: list[FoundChunk]
    llm: LLMClient
    sessions: async_sessionmaker[AsyncSession]

    async def events(self) -> AsyncIterator[AnswerDelta | AnswerDone | AnswerFailed]:
        started = time.perf_counter()
        parts: list[str] = []
        try:
            async for item in self.llm.stream(
                self.messages, system=ASSISTANT_SYSTEM, max_tokens=ANSWER_MAX_TOKENS
            ):
                if isinstance(item, TokenUsage):
                    log_call(self.llm, "assistant", item, started)
                else:
                    parts.append(item)
                    yield AnswerDelta(text=item)
            text = "".join(parts).strip()
            if not text:
                raise IntegrationError("The AI model gave an empty answer.")
            async with self.sessions() as session:
                turn = await ConversationService(session).add_turn(
                    self.user_id,
                    self.conversation_id,
                    question=self.question,
                    answer=text,
                    sources=cited_sources(text, self.found),
                )
        except AppError as exc:
            # The status line is long gone; the error has to be an event.
            logger.warning("assistant_failed", code=exc.code, model=self.llm.model)
            yield AnswerFailed(detail=exc.detail or exc.title)
            return
        yield AnswerDone(conversation_id=turn.conversation_id, turn=TurnRead.model_validate(turn))


async def prepare_answer(
    request: ChatRequest,
    user: CurrentUser,
    session: SessionDep,
    sessions: SessionFactoryDep,
    conversations: ConversationServiceDep,
    embeddings: EmbeddingsDep,
    llm: LLMDep,
    _quota: Annotated[None, AIQuota],
) -> Answer:
    """Everything that can fail with a proper status code, before the first byte is sent."""
    history = (
        await conversations.recent_turns(user, request.conversation_id, limit=HISTORY_TURNS)
        if request.conversation_id
        else []
    )
    await session.commit()
    # "And how much is it?" means nothing on its own: search with the previous question too.
    query = "\n".join([*(turn.question for turn in history[-1:]), request.question])
    [vector] = await embeddings.embed([query], kind="query")
    found = await Retriever(session).knowledge(vector, limit=SOURCES)

    messages: list[ChatMessage] = []
    for turn in history:
        messages.append(ChatMessage(role="user", content=turn.question))
        # Old numbers would be mixed up with the new sources.
        answer = re.sub(r"\s*\[[\d,\s]+\]", "", turn.answer)
        messages.append(ChatMessage(role="assistant", content=answer))
    prompt = question_block([chunk.content for chunk in found], request.question)
    messages.append(ChatMessage(role="user", content=prompt))
    return Answer(
        user_id=user.id,
        conversation_id=request.conversation_id,
        question=request.question,
        messages=messages,
        found=found,
        llm=llm,
        sessions=sessions,
    )


AnswerDep = Annotated[Answer, Depends(prepare_answer)]
