"""Nearest texts by meaning. Why not hybrid with full text: ADR-0028 and `make ai-eval`."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.models import KnowledgeChunk, MentorEmbedding
from app.modules.mentors.models import MentorProfile
from app.modules.users.models import User


@dataclass(frozen=True)
class FoundChunk:
    article: str
    title: str
    content: str


@dataclass(frozen=True)
class FoundMentor:
    mentor_id: uuid.UUID
    content: str


class Retriever:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def knowledge(self, vector: Sequence[float], *, limit: int) -> list[FoundChunk]:
        rows = await self.session.execute(
            select(KnowledgeChunk.article, KnowledgeChunk.title, KnowledgeChunk.content)
            .order_by(KnowledgeChunk.embedding.cosine_distance(list(vector)))
            .limit(limit)
        )
        return [FoundChunk(*row) for row in rows]

    async def mentors(
        self, vector: Sequence[float], *, limit: int, max_price: Decimal | None = None
    ) -> list[FoundMentor]:
        # HNSW applies WHERE after the index scan; without this a strict filter may leave fewer
        # rows than LIMIT although more exist.
        await self.session.execute(
            text("SELECT set_config('hnsw.iterative_scan', 'strict_order', true)")
        )
        stmt = (
            select(MentorEmbedding.mentor_id, MentorEmbedding.content)
            .join(MentorProfile, MentorProfile.id == MentorEmbedding.mentor_id)
            .join(User, User.id == MentorProfile.user_id)
            .where(MentorProfile.is_published, User.is_active)
            .order_by(MentorEmbedding.embedding.cosine_distance(list(vector)))
            .limit(limit)
        )
        if max_price is not None:
            stmt = stmt.where(MentorProfile.hourly_rate <= max_price)
        return [FoundMentor(*row) for row in await self.session.execute(stmt)]
