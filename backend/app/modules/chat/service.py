import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import PermissionDeniedError
from app.core.pagination import CursorPage, CursorParams
from app.db.session import SessionDep
from app.modules.bookings.service import BookingService, BookingServiceDep
from app.modules.chat.exceptions import ChatNotFoundError
from app.modules.chat.models import Chat, ChatMessage
from app.modules.chat.repository import ChatRepository, Side
from app.modules.chat.schemas import (
    PREVIEW_LENGTH,
    ChatLastMessage,
    ChatMessageRead,
    ChatMessageWrite,
    ChatOpen,
    ChatRead,
    ChatUnread,
)
from app.modules.mentors.exceptions import MentorNotFoundError
from app.modules.mentors.service import MentorService, MentorServiceDep
from app.modules.users.models import User, UserRole
from app.realtime import RealtimePublisher
from app.realtime.router import PublisherDep


class ChatService:
    def __init__(
        self,
        session: AsyncSession,
        mentors: MentorService,
        bookings: BookingService,
        publisher: RealtimePublisher,
    ) -> None:
        self.session = session
        self.repo = ChatRepository(session)
        self.mentors = mentors
        self.bookings = bookings
        self.publisher = publisher

    async def open(self, user: User, data: ChatOpen) -> ChatRead:
        """Find or start the thread; nothing is sent until the first message."""
        side = await self._side(user)
        if data.booking_id is not None:
            booking = await self.bookings.get(user, data.booking_id)
            mentor_id, mentee_id = booking.mentor_id, booking.mentee_id
        elif data.mentor_id is not None and user.role is UserRole.MENTEE:
            mentor_id = (await self.mentors.get_published(data.mentor_id)).id
            mentee_id = user.id
        else:
            raise PermissionDeniedError("Mentors answer; a mentee starts the chat.")
        chat = await self.repo.open(mentor_id, mentee_id)
        await self.session.commit()
        return (await self._read(side, [chat]))[0]

    async def page(self, user: User, params: CursorParams) -> CursorPage[ChatRead]:
        side = await self._side_or_none(user)
        if side is None:
            return CursorPage(items=[], next_cursor=None, has_more=False)
        items, cursor = await self.repo.page(side, params)
        return CursorPage(
            items=await self._read(side, items), next_cursor=cursor, has_more=cursor is not None
        )

    async def get(self, user: User, chat_id: uuid.UUID) -> ChatRead:
        side, chat = await self._own(user, chat_id)
        return (await self._read(side, [chat]))[0]

    async def messages(
        self, user: User, chat_id: uuid.UUID, params: CursorParams
    ) -> CursorPage[ChatMessageRead]:
        """Newest first, so the first page is what the chat window shows."""
        await self._own(user, chat_id)
        items, cursor = await self.repo.messages(chat_id, params)
        return CursorPage(
            items=[ChatMessageRead.of(m, user.id) for m in items],
            next_cursor=cursor,
            has_more=cursor is not None,
        )

    async def send(self, user: User, chat_id: uuid.UUID, data: ChatMessageWrite) -> ChatMessageRead:
        # The lock puts concurrent messages of one chat in a single order.
        side, chat = await self._own(user, chat_id, for_update=True)
        message = await self.repo.add(
            ChatMessage(id=uuid.uuid7(), chat_id=chat.id, sender_id=user.id, body=data.body)
        )
        chat.last_message_at = message.created_at
        # Writing means having read what came before.
        setattr(chat, side.read_at.key, message.created_at)
        await self.session.commit()
        event = {"type": "message", "chat_id": str(chat.id)}
        for recipient in (chat.mentee_id, chat.mentor.user_id):
            # The sender too: their other tabs show the message without reloading.
            await self.publisher.publish(recipient, event)
        return ChatMessageRead.of(message, user.id)

    async def mark_read(self, user: User, chat_id: uuid.UUID) -> None:
        side, chat = await self._own(user, chat_id, for_update=True)
        setattr(chat, side.read_at.key, chat.last_message_at)
        await self.session.commit()
        await self.publisher.publish(user.id, {"type": "message_read"})

    async def unread(self, user: User) -> ChatUnread:
        side = await self._side_or_none(user)
        return ChatUnread(count=await self.repo.unread_total(side) if side else 0)

    async def _own(
        self, user: User, chat_id: uuid.UUID, *, for_update: bool = False
    ) -> tuple[Side, Chat]:
        side = await self._side_or_none(user)
        chat = await self.repo.get(chat_id, for_update=for_update)
        if side is None or chat is None or not side.owns(chat):
            # 404, not 403: other people's chats don't exist for the caller.
            raise ChatNotFoundError("Chat not found.")
        return side, chat

    async def _side(self, user: User) -> Side:
        side = await self._side_or_none(user)
        if side is None:
            raise MentorNotFoundError("Create your mentor profile first.")
        return side

    async def _side_or_none(self, user: User) -> Side | None:
        """None for a mentor without a profile: nobody can have written to them yet."""
        if user.role is UserRole.MENTEE:
            return Side(user.id, Chat.mentee_id, user.id, Chat.mentee_read_at)
        if user.role is UserRole.MENTOR:
            try:
                profile = await self.mentors.get_own(user)
            except MentorNotFoundError:
                return None
            return Side(user.id, Chat.mentor_id, profile.id, Chat.mentor_read_at)
        raise PermissionDeniedError("Only mentors and mentees have chats.")

    async def _read(self, side: Side, chats: list[Chat]) -> list[ChatRead]:
        ids = [c.id for c in chats]
        unread = await self.repo.unread(side, ids)
        last = await self.repo.last_messages(ids)
        return [_read_one(c, side, unread.get(c.id, 0), last.get(c.id)) for c in chats]


def _read_one(chat: Chat, side: Side, unread: int, last: ChatMessage | None) -> ChatRead:
    if side.column is Chat.mentee_id:
        other = chat.mentor.display_name
    else:
        # Mentees have no public name; the part of the email before "@" is what they chose.
        other = chat.mentee.email.split("@", 1)[0]
    return ChatRead(
        id=chat.id,
        mentor_id=chat.mentor_id,
        other_name=other,
        last_message=None
        if last is None
        else ChatLastMessage(
            body=last.body[:PREVIEW_LENGTH],
            mine=last.sender_id == side.user_id,
            created_at=last.created_at,
        ),
        last_message_at=chat.last_message_at,
        unread=unread,
    )


def get_chat_service(
    session: SessionDep,
    mentors: MentorServiceDep,
    bookings: BookingServiceDep,
    publisher: PublisherDep,
) -> ChatService:
    return ChatService(session, mentors, bookings, publisher)


ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
