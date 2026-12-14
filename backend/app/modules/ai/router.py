import uuid
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Path, status
from fastapi.sse import EventSourceResponse

from app.core.pagination import CursorPage, CursorQuery
from app.modules.ai.assistant import AnswerDep
from app.modules.ai.conversations import ConversationServiceDep
from app.modules.ai.dependencies import AIQuota, LLMDep
from app.modules.ai.matching import MatchDep
from app.modules.ai.plans import PlanServiceDep
from app.modules.ai.schemas import (
    PLAN_WEEKS,
    ChatEvent,
    ConversationDetail,
    ConversationRead,
    MatchEvent,
    PlanRead,
    PlanRequest,
    PlanSummary,
    WeekUpdate,
)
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


@router.post("/plans", status_code=status.HTTP_202_ACCEPTED, dependencies=[AIQuota])
async def request_plan(
    data: PlanRequest, user: CurrentUser, _: LLMDep, plans: PlanServiceDep
) -> PlanSummary:
    """Ask for an eight-week learning plan. It is written in the background: a notification
    comes when it is ready, or ask for the plan again until it is no longer `pending`."""
    return PlanSummary.model_validate(await plans.create(user, data))


@router.get("/plans")
async def list_plans(
    user: CurrentUser, params: CursorQuery, plans: PlanServiceDep
) -> CursorPage[PlanSummary]:
    """The caller's plans, the newest first."""
    return await plans.page(user, params)


@router.get("/plans/{plan_id}")
async def get_plan(plan_id: uuid.UUID, user: CurrentUser, plans: PlanServiceDep) -> PlanRead:
    return PlanRead.model_validate(await plans.get(user, plan_id))


@router.put("/plans/{plan_id}/weeks/{week}")
async def update_week(
    plan_id: uuid.UUID,
    week: Annotated[int, Path(ge=1, le=PLAN_WEEKS)],
    data: WeekUpdate,
    user: CurrentUser,
    plans: PlanServiceDep,
) -> PlanRead:
    """Mark a week as done or not done."""
    return PlanRead.model_validate(await plans.set_week(user, plan_id, week, done=data.done))


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan(plan_id: uuid.UUID, user: CurrentUser, plans: PlanServiceDep) -> None:
    await plans.delete(user, plan_id)
