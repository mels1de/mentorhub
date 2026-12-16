import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, status

from app.core.dependencies import SettingsDep
from app.core.pagination import CursorPage, CursorQuery
from app.core.rate_limit import RateLimiter
from app.db.redis import RedisDep
from app.modules.auth.dependencies import CurrentUser
from app.modules.chat.schemas import (
    ChatMessageRead,
    ChatMessageWrite,
    ChatOpen,
    ChatRead,
    ChatUnread,
)
from app.modules.chat.service import ChatServiceDep

MESSAGES_PER_MINUTE = 30

router = APIRouter(prefix="/chats", tags=["chat"])


async def sending_limit(user: CurrentUser, redis: RedisDep, settings: SettingsDep) -> None:
    # Per account, not per IP: a person typing fast is fine, a script flooding a mentor is not.
    if settings.rate_limit_enabled:
        await RateLimiter(redis).hit(
            f"chat:user:{user.id}", limit=MESSAGES_PER_MINUTE, window=timedelta(minutes=1)
        )


@router.post("")
async def open_chat(user: CurrentUser, data: ChatOpen, chat: ChatServiceDep) -> ChatRead:
    """Find the chat with a mentor (or of a booking), starting it if needed."""
    return await chat.open(user, data)


@router.get("")
async def list_chats(
    user: CurrentUser, params: CursorQuery, chat: ChatServiceDep
) -> CursorPage[ChatRead]:
    """The caller's chats, the most recently active first."""
    return await chat.page(user, params)


@router.get("/unread")
async def unread_messages(user: CurrentUser, chat: ChatServiceDep) -> ChatUnread:
    return await chat.unread(user)


@router.get("/{chat_id}")
async def read_chat(chat_id: uuid.UUID, user: CurrentUser, chat: ChatServiceDep) -> ChatRead:
    return await chat.get(user, chat_id)


@router.get("/{chat_id}/messages")
async def list_messages(
    chat_id: uuid.UUID, user: CurrentUser, params: CursorQuery, chat: ChatServiceDep
) -> CursorPage[ChatMessageRead]:
    """Newest first; follow `next_cursor` for older messages."""
    return await chat.messages(user, chat_id, params)


@router.post(
    "/{chat_id}/messages",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(sending_limit)],
)
async def send_message(
    chat_id: uuid.UUID, user: CurrentUser, data: ChatMessageWrite, chat: ChatServiceDep
) -> ChatMessageRead:
    return await chat.send(user, chat_id, data)


@router.put("/{chat_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(chat_id: uuid.UUID, user: CurrentUser, chat: ChatServiceDep) -> None:
    """Everything sent so far has been seen."""
    await chat.mark_read(user, chat_id)
