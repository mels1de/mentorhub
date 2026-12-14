from dataclasses import replace

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.indexing import Indexer
from app.modules.ai.knowledge_base import Chunk
from app.modules.ai.models import KnowledgeChunk, MentorEmbedding
from tests.fakes import FakeEmbeddings
from tests.modules.ai.helpers import add_mentor

pytestmark = pytest.mark.integration

CANCEL = Chunk("cancelling", 0, "How do I cancel?", "How do I cancel? Press Cancel.")
PAY = Chunk("prices", 0, "How do I pay?", "How do I pay? In cash.")


async def titles(session: AsyncSession) -> list[str]:
    stmt = select(KnowledgeChunk.title).order_by(KnowledgeChunk.article)
    return list((await session.scalars(stmt)).all())


async def test_only_new_and_changed_articles_are_embedded(db_session: AsyncSession) -> None:
    embeddings = FakeEmbeddings()
    indexer = Indexer(db_session, embeddings)

    assert await indexer.knowledge([CANCEL, PAY]) == 2
    assert await indexer.knowledge([CANCEL, PAY]) == 0
    assert await indexer.knowledge([CANCEL, replace(PAY, content="By card.")]) == 1

    assert embeddings.texts == [CANCEL.content, PAY.content, "By card."]


async def test_removed_articles_leave_the_index(db_session: AsyncSession) -> None:
    indexer = Indexer(db_session, FakeEmbeddings())
    await indexer.knowledge([CANCEL, PAY])

    await indexer.knowledge([PAY])

    assert await titles(db_session) == ["How do I pay?"]


async def test_another_embedding_model_re_embeds_everything(db_session: AsyncSession) -> None:
    class NewModel(FakeEmbeddings):
        @property
        def model(self) -> str:
            return "new"

    await Indexer(db_session, FakeEmbeddings()).knowledge([CANCEL, PAY])

    assert await Indexer(db_session, NewModel()).knowledge([CANCEL, PAY]) == 2


async def test_a_mentor_is_re_embedded_after_an_edit(db_session: AsyncSession) -> None:
    profile = await add_mentor(db_session, "Olena", "I teach Python.")
    await add_mentor(db_session, "Taras", "I teach Go.")
    embeddings = FakeEmbeddings()
    indexer = Indexer(db_session, embeddings)
    assert await indexer.mentors() == 2

    profile.bio = "I teach Rust."
    await db_session.commit()

    assert await indexer.mentors([profile.id]) == 1
    assert "Rust" in embeddings.texts[-1]
    # The name says nothing about the fit, and it would be sent to the model provider.
    assert not any("Olena" in text for text in embeddings.texts)
    stored = await db_session.get(MentorEmbedding, profile.id, populate_existing=True)
    assert stored is not None
    assert "Rust" in stored.content
