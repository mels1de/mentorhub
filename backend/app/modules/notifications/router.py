import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.pagination import CursorPage
from app.modules.auth.dependencies import CurrentUser
from app.modules.notifications.schemas import (
    MarkedRead,
    NotificationListParams,
    NotificationRead,
    UnreadCount,
)
from app.modules.notifications.service import NotificationServiceDep

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(
    user: CurrentUser,
    params: Annotated[NotificationListParams, Query()],
    notifications: NotificationServiceDep,
) -> CursorPage[NotificationRead]:
    """The caller's notifications, newest first."""
    return await notifications.page(user, params)


@router.get("/unread-count")
async def unread_count(user: CurrentUser, notifications: NotificationServiceDep) -> UnreadCount:
    return UnreadCount(count=await notifications.unread_count(user))


@router.post("/read-all")
async def mark_all_read(user: CurrentUser, notifications: NotificationServiceDep) -> MarkedRead:
    return MarkedRead(marked=await notifications.mark_all_read(user))


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(
    notification_id: uuid.UUID, user: CurrentUser, notifications: NotificationServiceDep
) -> None:
    await notifications.mark_read(user, notification_id)
