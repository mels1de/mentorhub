import hashlib
import uuid
from collections.abc import Sequence

import structlog
from sqlalchemy import delete, func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.integrations.ports import EmbeddingClient
from app.modules.ai.knowledge_base import Chunk, load_chunks
from app.modules.ai.models import KnowledgeChunk, MentorEmbedding
from app.modules.mentors.models import MentorProfile

logger = structlog.stdlib.get_logger(__name__)


def mentor_text(profile: MentorProfile) -> str:
    """What a mentor can teach. No name: it says nothing about the fit, and the model would
    still put people with similar names close to each other."""
    skills = ", ".join(skill.name for skill in profile.skills)
    return (
        f"{profile.headline}. Skills: {skills}. "
        f"{profile.years_of_experience} years of experience.\n{profile.bio}"
    )


class Indexer:
    """Idempotent: texts whose fingerprint has not changed are not embedded again."""

    def __init__(self, session: AsyncSession, embeddings: EmbeddingClient) -> None:
        self.session = session
        self.embeddings = embeddings

    async def knowledge(self, chunks: Sequence[Chunk] | None = None) -> int:
        chunks = load_chunks() if chunks is None else chunks
        known = {
            (row.article, row.position): row.fingerprint
            for row in await self.session.execute(
                select(KnowledgeChunk.article, KnowledgeChunk.position, KnowledgeChunk.fingerprint)
            )
        }
        stale = [
            c for c in chunks if known.get((c.article, c.position)) != self._fingerprint(c.content)
        ]
        # Don't hold a transaction and a connection open while the model works.
        await self.session.commit()
        if stale:
            vectors = await self.embeddings.embed([c.content for c in stale], kind="document")
            stmt = insert(KnowledgeChunk).values(
                [
                    {
                        "id": uuid.uuid7(),
                        "article": c.article,
                        "position": c.position,
                        "title": c.title,
                        "content": c.content,
                        "fingerprint": self._fingerprint(c.content),
                        "embedding": vector,
                    }
                    for c, vector in zip(stale, vectors, strict=True)
                ]
            )
            new = stmt.excluded
            await self.session.execute(
                stmt.on_conflict_do_update(
                    index_elements=["article", "position"],
                    set_={
                        "title": new.title,
                        "content": new.content,
                        "fingerprint": new.fingerprint,
                        "embedding": new.embedding,
                        "updated_at": func.now(),
                    },
                )
            )
        kept = [(c.article, c.position) for c in chunks]
        await self.session.execute(
            delete(KnowledgeChunk).where(
                tuple_(KnowledgeChunk.article, KnowledgeChunk.position).not_in(kept)
            )
        )
        await self.session.commit()
        return len(stale)

    async def mentors(self, mentor_ids: Sequence[uuid.UUID] | None = None) -> int:
        """These mentors, or all of them. Drafts too: publishing then needs no re-index."""
        stmt = select(MentorProfile).options(selectinload(MentorProfile.skills))
        if mentor_ids is not None:
            stmt = stmt.where(MentorProfile.id.in_(mentor_ids))
        texts = {p.id: mentor_text(p) for p in await self.session.scalars(stmt)}
        known = {
            row.mentor_id: row.fingerprint
            for row in await self.session.execute(
                select(MentorEmbedding.mentor_id, MentorEmbedding.fingerprint)
            )
        }
        stale = [id_ for id_, body in texts.items() if known.get(id_) != self._fingerprint(body)]
        await self.session.commit()
        if not stale:
            return 0
        vectors = await self.embeddings.embed([texts[id_] for id_ in stale], kind="document")
        stmt_insert = insert(MentorEmbedding).values(
            [
                {
                    "mentor_id": id_,
                    "content": texts[id_],
                    "fingerprint": self._fingerprint(texts[id_]),
                    "embedding": vector,
                }
                for id_, vector in zip(stale, vectors, strict=True)
            ]
        )
        new = stmt_insert.excluded
        await self.session.execute(
            stmt_insert.on_conflict_do_update(
                index_elements=["mentor_id"],
                set_={
                    "content": new.content,
                    "fingerprint": new.fingerprint,
                    "embedding": new.embedding,
                    "updated_at": func.now(),
                },
            )
        )
        await self.session.commit()
        logger.info("mentors_indexed", count=len(stale))
        return len(stale)

    def _fingerprint(self, body: str) -> str:
        return hashlib.sha256(f"{self.embeddings.model}\n{body}".encode()).hexdigest()
