"""Measures the search on the indexed database: `make ai-eval`.

Compares what the app uses (vectors) with full text and with both merged by rank, so the
decision in ADR-0028 can be repeated after the model or the texts change.

recall@k: share of questions whose answer is among the first k results.
MRR: mean of 1/rank of the right answer, so first place counts more than third.
precision@4: share of the four shown mentors who have a needed skill.
"""

import asyncio
import re
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.db.session import create_engine, create_session_factory
from app.integrations.llm.factory import create_embeddings
from app.integrations.ports import EmbeddingClient
from app.modules.ai.models import KnowledgeChunk, MentorEmbedding
from app.modules.mentors.models import MentorProfile
from evals.questions import EXACT_TERMS, GOALS, KNOWLEDGE

CANDIDATES = 20
RRF_K = 60  # from the reciprocal rank fusion paper


@dataclass(frozen=True)
class Rankings:
    vector: Sequence[uuid.UUID]
    any_word: Sequence[uuid.UUID]
    all_words: Sequence[uuid.UUID]


def fuse(*rankings: Sequence[uuid.UUID]) -> list[uuid.UUID]:
    """Reciprocal rank fusion: cosine distance and ts_rank have no common scale, ranks do."""
    scores: dict[uuid.UUID, float] = {}
    for ranking in rankings:
        for rank, id_ in enumerate(ranking, start=1):
            scores[id_] = scores.get(id_, 0.0) + 1 / (RRF_K + rank)
    return sorted(scores, key=lambda id_: scores[id_], reverse=True)


METHODS: dict[str, Callable[[Rankings], Sequence[uuid.UUID]]] = {
    "vector (used)": lambda r: r.vector,
    "full text, any word": lambda r: r.any_word,
    "hybrid, any word": lambda r: fuse(r.vector, r.any_word),
    "hybrid, all words": lambda r: fuse(r.vector, r.all_words),
}


class Searcher:
    def __init__(self, session: AsyncSession, embeddings: EmbeddingClient) -> None:
        self.session = session
        self.embeddings = embeddings

    async def rank(
        self,
        queries: Sequence[str],
        stmt: Select[uuid.UUID],
        table: type[KnowledgeChunk] | type[MentorEmbedding],
    ) -> list[Rankings]:
        id_column: Any = stmt.selected_columns[0]
        document = func.to_tsvector("english", table.content)

        async def full_text(words: str) -> Sequence[uuid.UUID]:
            query = func.websearch_to_tsquery("english", words)
            matching = stmt.where(document.op("@@")(query))
            order = matching.order_by(func.ts_rank(document, query).desc(), id_column)
            return (await self.session.scalars(order.limit(CANDIDATES))).all()

        results = []
        vectors = await self.embeddings.embed(queries, kind="query")
        for query, vector in zip(queries, vectors, strict=True):
            nearest = stmt.order_by(table.embedding.cosine_distance(vector)).limit(CANDIDATES)
            results.append(
                Rankings(
                    vector=(await self.session.scalars(nearest)).all(),
                    any_word=await full_text(" or ".join(re.findall(r"\w+", query))),
                    all_words=await full_text(query),
                )
            )
        return results


async def knowledge(session: AsyncSession, searcher: Searcher) -> None:
    ids = {
        (row.article, row.title): row.id
        for row in await session.execute(
            select(KnowledgeChunk.id, KnowledgeChunk.article, KnowledgeChunk.title)
        )
    }
    right = [ids[article, title] for _, article, title in KNOWLEDGE]
    results = await searcher.rank(
        [question for question, *_ in KNOWLEDGE], select(KnowledgeChunk.id), KnowledgeChunk
    )
    print(f"\nHelp articles: {len(KNOWLEDGE)} questions, {len(ids)} chunks")
    print(f"{'':<22}{'recall@1':>10}{'recall@3':>10}{'recall@5':>10}{'MRR':>8}")
    for name, method in METHODS.items():
        ranks = []
        for answer, rankings in zip(right, results, strict=True):
            found = list(method(rankings))
            ranks.append(found.index(answer) + 1 if answer in found else None)
        recalls = "".join(
            f"{sum(rank is not None and rank <= k for rank in ranks) / len(ranks):>10.2f}"
            for k in (1, 3, 5)
        )
        print(f"{name:<22}{recalls}{sum(1 / rank for rank in ranks if rank) / len(ranks):>8.2f}")


async def mentors(session: AsyncSession, searcher: Searcher) -> None:
    profiles = await session.scalars(
        select(MentorProfile)
        .where(MentorProfile.is_published)
        .options(selectinload(MentorProfile.skills))
    )
    skills = {profile.id: {skill.name for skill in profile.skills} for profile in profiles}
    published = (
        select(MentorEmbedding.mentor_id)
        .join(MentorProfile, MentorProfile.id == MentorEmbedding.mentor_id)
        .where(MentorProfile.is_published)
    )
    print(f"\nMentors: precision@4, {len(skills)} profiles")
    table: dict[str, list[float]] = {name: [] for name in METHODS}
    for cases in (GOALS, [(term, {term}) for term in EXACT_TERMS]):
        # A skill nobody has can't be found by any method.
        answerable = [
            (goal, needed) for goal, needed in cases if any(own & needed for own in skills.values())
        ]
        results = await searcher.rank([goal for goal, _ in answerable], published, MentorEmbedding)
        for name, method in METHODS.items():
            total = 0.0
            for (_, needed), rankings in zip(answerable, results, strict=True):
                suitable = sum(bool(own & needed) for own in skills.values())
                fits = sum(bool(skills[id_] & needed) for id_ in method(rankings)[:4])
                # With only two suitable mentors in the database, two is a perfect score.
                total += fits / min(4, suitable)
            table[name].append(total / len(answerable))
    print(f"{'':<22}{'goals':>10}{'one word':>10}")
    for name, (goals, terms) in table.items():
        print(f"{name:<22}{goals:>10.2f}{terms:>10.2f}")


async def main() -> None:
    settings = get_settings().model_copy(update={"embeddings_enabled": True})
    engine = create_engine(settings)
    try:
        async with httpx.AsyncClient() as http, create_session_factory(engine)() as session:
            embeddings = create_embeddings(settings, http)
            if embeddings is None:
                raise SystemExit("Embeddings are turned off.")
            print(f"Embeddings: {embeddings.model}")
            searcher = Searcher(session, embeddings)
            await knowledge(session, searcher)
            await mentors(session, searcher)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
