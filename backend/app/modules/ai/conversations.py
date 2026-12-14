import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import CursorPage, CursorParams
from app.db.pagination import paginate_keyset
from app.db.session import SessionDep
from app.modules.ai.exceptions import ConversationFullError, ConversationNotFoundError
from app.modules.ai.models import AIConversation, AITurn
from app.modules.ai.schemas import ConversationDetail, ConversationRead, Source, TurnRead
from app.modules.users.models import User

MAX_TURNS = 50
TITLE_LENGTH = 80


class ConversationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def page(self, user: User, params: CursorParams) -> CursorPage[ConversationRead]:
        items, cursor = await paginate_keyset(
            self.session,
            select(AIConversation).where(AIConversation.user_id == user.id),
            params,
            order_by=[AIConversation.updated_at, AIConversation.id],
        )
        return CursorPage(
            items=[ConversationRead.model_validate(item) for item in items],
            next_cursor=cursor,
            has_more=cursor is not None,
        )

    async def get(self, user: User, conversation_id: uuid.UUID) -> ConversationDetail:
        conversation = await self._own(user, conversation_id)
        turns = await self.session.scalars(
            select(AITurn)
            .where(AITurn.conversation_id == conversation_id)
            .order_by(AITurn.position)
        )
        return ConversationDetail(
            id=conversation.id,
            title=conversation.title,
            updated_at=conversation.updated_at,
            turns=[TurnRead.model_validate(turn) for turn in turns],
        )

    async def delete(self, user: User, conversation_id: uuid.UUID) -> None:
        await self._own(user, conversation_id)
        await self.session.execute(
            delete(AIConversation).where(AIConversation.id == conversation_id)
        )
        await self.session.commit()

    async def recent_turns(
        self, user: User, conversation_id: uuid.UUID, *, limit: int
    ) -> list[AITurn]:
        """The last turns, oldest first; refuses a conversation that can't take another."""
        await self._own(user, conversation_id)
        stmt = (
            select(AITurn)
            .where(AITurn.conversation_id == conversation_id)
            .order_by(AITurn.position.desc())
            .limit(limit)
        )
        turns = list((await self.session.scalars(stmt)).all())
        if turns and turns[0].position >= MAX_TURNS:
            raise ConversationFullError("This conversation is full. Please start a new one.")
        return turns[::-1]

    async def add_turn(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID | None,
        *,
        question: str,
        answer: str,
        sources: list[Source],
    ) -> AITurn:
        if conversation_id is None:
            conversation = AIConversation(user_id=user_id, title=_title(question))
            self.session.add(conversation)
            await self.session.flush()
            conversation_id, position = conversation.id, 1
        else:
            # Locks the row, so turns of one conversation are numbered one after the other. It
            # also finds out that the conversation was deleted while the answer was written.
            touched = await self.session.scalar(
                update(AIConversation)
                .where(AIConversation.id == conversation_id, AIConversation.user_id == user_id)
                .values(updated_at=func.now())
                .returning(AIConversation.id)
            )
            if touched is None:
                raise ConversationNotFoundError("This conversation was deleted.")
            last = await self.session.scalar(
                select(func.max(AITurn.position)).where(AITurn.conversation_id == conversation_id)
            )
            position = (last or 0) + 1
        turn = AITurn(
            conversation_id=conversation_id,
            position=position,
            question=question,
            answer=answer,
            sources=[source.model_dump() for source in sources],
        )
        self.session.add(turn)
        await self.session.commit()
        return turn

    async def _own(self, user: User, conversation_id: uuid.UUID) -> AIConversation:
        conversation = await self.session.get(AIConversation, conversation_id)
        if conversation is None or conversation.user_id != user.id:
            raise ConversationNotFoundError("Conversation not found.")
        return conversation


def _title(question: str) -> str:
    line = " ".join(question.split())
    return line if len(line) <= TITLE_LENGTH else line[: TITLE_LENGTH - 1].rstrip() + "…"


def get_conversation_service(session: SessionDep) -> ConversationService:
    return ConversationService(session)


ConversationServiceDep = Annotated[ConversationService, Depends(get_conversation_service)]
