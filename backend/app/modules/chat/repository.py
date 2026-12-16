import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, Select, func, literal_column, select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, joinedload

from app.core.pagination import CursorParams
from app.db.pagination import paginate_keyset
from app.modules.chat.models import Chat, ChatMessage

NEVER: ColumnElement[datetime] = literal_column("'-infinity'::timestamptz")


@dataclass(frozen=True)
class Side:
    """Who is looking: which column holds their part of a chat and their reads."""

    user_id: uuid.UUID
    column: InstrumentedAttribute[uuid.UUID]
    party_id: uuid.UUID
    read_at: InstrumentedAttribute[datetime | None]

    def owns(self, chat: Chat) -> bool:
        owner: uuid.UUID = getattr(chat, self.column.key)
        return owner == self.party_id


class ChatRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def open(self, mentor_id: uuid.UUID, mentee_id: uuid.UUID) -> Chat:
        # Two first messages at once must not make two threads: the unique pair decides.
        await self.session.execute(
            insert(Chat)
            .values(id=uuid.uuid7(), mentor_id=mentor_id, mentee_id=mentee_id)
            .on_conflict_do_nothing(index_elements=["mentor_id", "mentee_id"])
        )
        stmt = _loaded().where(Chat.mentor_id == mentor_id, Chat.mentee_id == mentee_id)
        found: Chat = (await self.session.scalars(stmt)).one()
        return found

    async def get(self, chat_id: uuid.UUID, *, for_update: bool = False) -> Chat | None:
        stmt = _loaded().where(Chat.id == chat_id)
        if for_update:
            stmt = stmt.with_for_update(of=Chat)
        found: Chat | None = await self.session.scalar(stmt)
        return found

    async def page(self, side: Side, params: CursorParams) -> tuple[list[Chat], str | None]:
        # A chat opened but never written to is not worth a line in the list.
        written = select(ChatMessage.id).where(ChatMessage.chat_id == Chat.id).exists()
        stmt = _loaded().where(side.column == side.party_id, written)
        return await paginate_keyset(
            self.session,
            stmt,
            params,
            order_by=[Chat.last_message_at, Chat.id],
        )

    async def unread(self, side: Side, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, int]:
        stmt = (
            _unread(side)
            .where(ChatMessage.chat_id.in_(ids))
            .group_by(ChatMessage.chat_id)
            .with_only_columns(ChatMessage.chat_id, func.count())
        )
        rows = await self.session.execute(stmt)
        return dict(rows.all())

    async def unread_total(self, side: Side) -> int:
        stmt = _unread(side).where(side.column == side.party_id)
        return (await self.session.scalar(stmt.with_only_columns(func.count()))) or 0

    async def last_messages(self, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, ChatMessage]:
        stmt = (
            select(ChatMessage)
            .where(ChatMessage.chat_id.in_(ids))
            .ext(distinct_on(ChatMessage.chat_id))
            .order_by(ChatMessage.chat_id, ChatMessage.created_at.desc(), ChatMessage.id.desc())
        )
        return {m.chat_id: m for m in (await self.session.scalars(stmt)).all()}

    async def messages(
        self, chat_id: uuid.UUID, params: CursorParams
    ) -> tuple[list[ChatMessage], str | None]:
        stmt = select(ChatMessage).where(ChatMessage.chat_id == chat_id)
        return await paginate_keyset(
            self.session, stmt, params, order_by=[ChatMessage.created_at, ChatMessage.id]
        )

    async def add(self, message: ChatMessage) -> ChatMessage:
        self.session.add(message)
        await self.session.flush()
        # The time comes from the database clock; read it back.
        await self.session.refresh(message, ["created_at"])
        return message


def _loaded() -> Select[Chat]:
    return select(Chat).options(
        joinedload(Chat.mentor, innerjoin=True),
        joinedload(Chat.mentee, innerjoin=True),
    )


def _unread(side: Side) -> Select[uuid.UUID]:
    seen: ColumnElement[datetime] = func.coalesce(side.read_at, NEVER)
    return (
        select(ChatMessage.chat_id)
        .join(Chat, Chat.id == ChatMessage.chat_id)
        .where(ChatMessage.sender_id != side.user_id, ChatMessage.created_at > seen)
    )
