import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import CursorPage
from app.db.session import SessionDep
from app.modules.notifications.exceptions import NotificationNotFoundError
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.schemas import (
    NewNotification,
    NotificationListParams,
    NotificationRead,
)
from app.modules.users.models import User


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = NotificationRepository(session)

    async def add(self, new: NewNotification) -> bool:
        """For other modules; the caller commits (together with whatever caused it)."""
        return await self.repo.add(new)

    async def page(
        self, user: User, params: NotificationListParams
    ) -> CursorPage[NotificationRead]:
        items, cursor = await self.repo.page(user.id, params, unread_only=params.unread_only)
        return CursorPage(
            items=[NotificationRead.model_validate(n) for n in items],
            next_cursor=cursor,
            has_more=cursor is not None,
        )

    async def unread_count(self, user: User) -> int:
        return await self.repo.unread_count(user.id)

    async def mark_read(self, user: User, notification_id: uuid.UUID) -> None:
        # Marking an already read one is fine (idempotent); someone else's is a 404.
        marked = await self.repo.mark_read(user.id, notification_id)
        if not marked and not await self.repo.exists(user.id, notification_id):
            raise NotificationNotFoundError("Notification not found.")
        await self.session.commit()

    async def mark_all_read(self, user: User) -> int:
        count = await self.repo.mark_read(user.id, None)
        await self.session.commit()
        return count


def get_notification_service(session: SessionDep) -> NotificationService:
    return NotificationService(session)


NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]
