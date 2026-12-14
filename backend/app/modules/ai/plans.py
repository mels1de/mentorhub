import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import structlog
from fastapi import Depends
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import CursorPage, CursorParams
from app.db.pagination import paginate_keyset
from app.db.session import SessionDep
from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import ChatMessage, LLMClient
from app.modules.ai.calls import generate
from app.modules.ai.exceptions import PlanConflictError, PlanNotFoundError
from app.modules.ai.models import LearningPlan, PlanStatus
from app.modules.ai.prompts import PLAN_SYSTEM, plan_prompt
from app.modules.ai.schemas import PlanDraft, PlanRequest, PlanSummary
from app.modules.notifications.schemas import NewNotification
from app.modules.notifications.service import NotificationService
from app.modules.users.models import User
from app.outbox import relay as outbox
from app.outbox.kick import Kick, KickDep
from app.realtime import RealtimePublisher

TOPIC = "learning_plan"
PLAN_MAX_TOKENS = 2500
ATTEMPTS = 2
# Longer than every retry of the task together: after that nobody is writing this plan.
STALE_AFTER = timedelta(minutes=30)

logger = structlog.stdlib.get_logger(__name__)


class PlanService:
    def __init__(self, session: AsyncSession, kick: Kick) -> None:
        self.session = session
        self.kick = kick

    async def create(self, user: User, request: PlanRequest) -> LearningPlan:
        """Ask for a plan; a worker writes it, because that takes from seconds to minutes."""
        user_id = user.id
        await self.session.execute(
            update(LearningPlan)
            .where(
                LearningPlan.user_id == user_id,
                LearningPlan.status == PlanStatus.PENDING,
                LearningPlan.created_at < datetime.now(UTC) - STALE_AFTER,
            )
            .values(status=PlanStatus.FAILED)
        )
        plan = LearningPlan(
            id=uuid.uuid7(),
            user_id=user_id,
            goal=request.goal,
            level=request.level,
            hours_per_week=request.hours_per_week,
            status=PlanStatus.PENDING,
            done_weeks=[],
        )
        self.session.add(plan)
        outbox.add(self.session, TOPIC, {"plan_id": str(plan.id)})
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise PlanConflictError("Your previous plan is still being written.") from exc
        await self.kick()
        return plan

    async def page(self, user: User, params: CursorParams) -> CursorPage[PlanSummary]:
        items, cursor = await paginate_keyset(
            self.session,
            select(LearningPlan).where(LearningPlan.user_id == user.id),
            params,
            order_by=[LearningPlan.created_at, LearningPlan.id],
        )
        return CursorPage(
            items=[PlanSummary.model_validate(item) for item in items],
            next_cursor=cursor,
            has_more=cursor is not None,
        )

    async def get(
        self, user: User, plan_id: uuid.UUID, *, for_update: bool = False
    ) -> LearningPlan:
        plan = await self.session.get(LearningPlan, plan_id, with_for_update=for_update or None)
        if plan is None or plan.user_id != user.id:
            raise PlanNotFoundError("Plan not found.")
        return plan

    async def set_week(
        self, user: User, plan_id: uuid.UUID, week: int, *, done: bool
    ) -> LearningPlan:
        # Locked: two quick clicks would otherwise overwrite each other's list.
        plan = await self.get(user, plan_id, for_update=True)
        if plan.status is not PlanStatus.READY:
            raise PlanConflictError("This plan is not ready yet.")
        others = set(plan.done_weeks) - {week}
        plan.done_weeks = sorted(others | {week} if done else others)
        await self.session.commit()
        return plan

    async def delete(self, user: User, plan_id: uuid.UUID) -> None:
        await self.get(user, plan_id)
        await self.session.execute(delete(LearningPlan).where(LearningPlan.id == plan_id))
        await self.session.commit()


def get_plan_service(session: SessionDep, kick: KickDep) -> PlanService:
    return PlanService(session, kick)


PlanServiceDep = Annotated[PlanService, Depends(get_plan_service)]


async def write_plan(
    plan_id: uuid.UUID,
    *,
    session: AsyncSession,
    llm: LLMClient | None,
    publisher: RealtimePublisher,
    last_try: bool,
) -> PlanStatus | None:
    """The worker's half. None: nothing to do, the plan is finished or deleted.

    Raises IntegrationUnavailableError when a later try may succeed.
    """
    plan = await session.get(LearningPlan, plan_id)
    if plan is None or plan.status is not PlanStatus.PENDING:
        return None
    user_id = plan.user_id
    prompt = plan_prompt(plan.goal, plan.level, plan.hours_per_week)
    await session.commit()  # no open transaction while the model works

    draft = None
    if llm is not None:
        try:
            draft = await _draft(llm, prompt)
        except IntegrationUnavailableError:
            if not last_try:
                raise
            logger.warning("plan_failed", plan_id=str(plan_id), reason="unavailable")
        except IntegrationError:
            logger.warning("plan_failed", plan_id=str(plan_id), reason="unusable")
    return await finish_plan(plan_id, user_id, draft, session=session, publisher=publisher)


async def _draft(llm: LLMClient, prompt: str) -> PlanDraft:
    """Another attempt helps when the answer was malformed: the model answers differently."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return await generate(
                llm,
                [ChatMessage(role="user", content=prompt)],
                feature="plan",
                system=PLAN_SYSTEM,
                schema=PlanDraft,
                max_tokens=PLAN_MAX_TOKENS,
            )
        except IntegrationUnavailableError:
            raise
        except IntegrationError:
            if attempt == ATTEMPTS:
                raise
    raise AssertionError("unreachable")


async def finish_plan(
    plan_id: uuid.UUID,
    user_id: uuid.UUID,
    draft: PlanDraft | None,
    *,
    session: AsyncSession,
    publisher: RealtimePublisher,
) -> PlanStatus | None:
    status = PlanStatus.FAILED if draft is None else PlanStatus.READY
    # Only a pending plan: a task delivered twice must not replace what the first one wrote.
    saved = await session.scalar(
        update(LearningPlan)
        .where(LearningPlan.id == plan_id, LearningPlan.status == PlanStatus.PENDING)
        .values(status=status, weeks=None if draft is None else draft.model_dump()["weeks"])
        .returning(LearningPlan.id)
    )
    if saved is None:
        await session.rollback()
        return None
    ready = status is PlanStatus.READY
    await NotificationService(session).add(
        NewNotification(
            user_id=user_id,
            kind="learning_plan",
            title="Your learning plan is ready" if ready else "We could not write your plan",
            body="Eight weeks, one step at a time." if ready else "Please try again later.",
            link=f"/plans/{plan_id}" if ready else "/plans",
            dedupe_key=f"learning_plan:{plan_id}",
        )
    )
    await session.commit()
    await publisher.publish(user_id, {"type": "notification", "kind": "learning_plan"})
    return status
