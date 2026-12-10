import uuid

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import CursorParams
from app.db.pagination import paginate_keyset
from app.modules.notifications.models import Notification
from app.modules.notifications.schemas import NewNotification


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, new: NewNotification) -> bool:
        """Insert unless this user already has the same dedupe_key; True if inserted."""
        stmt = (
            insert(Notification)
            .values(id=uuid.uuid7(), **_values(new))
            .on_conflict_do_nothing(index_elements=["user_id", "dedupe_key"])
            .returning(Notification.id)
        )
        return (await self.session.scalar(stmt)) is not None

    async def page(
        self, user_id: uuid.UUID, params: CursorParams, *, unread_only: bool
    ) -> tuple[list[Notification], str | None]:
        stmt = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            stmt = stmt.where(Notification.read_at.is_(None))
        return await paginate_keyset(
            self.session, stmt, params, order_by=[Notification.created_at, Notification.id]
        )

    async def unread_count(self, user_id: uuid.UUID) -> int:
        stmt = select(func.count()).where(
            Notification.user_id == user_id, Notification.read_at.is_(None)
        )
        return (await self.session.scalar(stmt)) or 0

    async def mark_read(self, user_id: uuid.UUID, notification_id: uuid.UUID | None) -> int:
        """Mark one (or, with None, every) unread notification of this user as read."""
        stmt = (
            update(Notification)
            .where(Notification.user_id == user_id, Notification.read_at.is_(None))
            .values(read_at=func.now())
            .execution_options(synchronize_session=False)
        )
        if notification_id is not None:
            stmt = stmt.where(Notification.id == notification_id)
        result = await self.session.execute(stmt)
        return int(getattr(result, "rowcount", 0) or 0)

    async def exists(self, user_id: uuid.UUID, notification_id: uuid.UUID) -> bool:
        stmt = select(Notification.id).where(
            Notification.id == notification_id, Notification.user_id == user_id
        )
        return (await self.session.scalar(stmt)) is not None


def _values(new: NewNotification) -> dict[str, object]:
    return {
        "user_id": new.user_id,
        "kind": new.kind,
        "title": new.title,
        "body": new.body,
        "link": new.link,
        "dedupe_key": new.dedupe_key,
    }
