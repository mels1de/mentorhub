import uuid
from collections.abc import AsyncIterable

from fastapi import APIRouter, status
from fastapi.sse import EventSourceResponse

from app.core.pagination import CursorPage, CursorQuery
from app.modules.ai.assistant import AnswerDep
from app.modules.ai.conversations import ConversationServiceDep
from app.modules.ai.matching import MatchDep
from app.modules.ai.schemas import ChatEvent, ConversationDetail, ConversationRead, MatchEvent
from app.modules.auth.dependencies import CurrentUser

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/match", response_class=EventSourceResponse)
async def match_mentors(match: MatchDep) -> AsyncIterable[MatchEvent]:
    """Mentors for a goal described in your own words.

    Server-sent events: first `matches` with the cards, then one `reason` per mentor.
    """
    async for event in match.events():
        yield event


@router.post("/chat", response_class=EventSourceResponse)
async def ask_assistant(answer: AnswerDep) -> AsyncIterable[ChatEvent]:
    """Ask about MentorHub; the answer comes from the help articles and cites them.

    Server-sent events: `delta` with pieces of text, then `done` with the saved turn or
    `failed`. A failed or interrupted answer is not saved.
    """
    async for event in answer.events():
        yield event


@router.get("/conversations")
async def list_conversations(
    user: CurrentUser, params: CursorQuery, conversations: ConversationServiceDep
) -> CursorPage[ConversationRead]:
    """The caller's conversations with the assistant, the latest first."""
    return await conversations.page(user, params)


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: uuid.UUID, user: CurrentUser, conversations: ConversationServiceDep
) -> ConversationDetail:
    return await conversations.get(user, conversation_id)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID, user: CurrentUser, conversations: ConversationServiceDep
) -> None:
    await conversations.delete(user, conversation_id)
