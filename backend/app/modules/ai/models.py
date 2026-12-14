import uuid

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import ForeignKey, Index, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

# embeddinggemma. Another size needs a migration, another model only a re-index.
EMBEDDING_DIMENSIONS = 768


class IndexedText:
    """Text with its vector, and how to tell whether the vector is out of date."""

    content: Mapped[str] = mapped_column(Text)
    # sha256 of the embedding model's name and the text.
    fingerprint: Mapped[str] = mapped_column(String(64))
    embedding: Mapped[list[float]] = mapped_column(VECTOR(EMBEDDING_DIMENSIONS))


def _vector_index(table: str) -> Index:
    return Index(
        f"ix_{table}_embedding",
        "embedding",
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


class KnowledgeChunk(UUIDPrimaryKeyMixin, TimestampMixin, IndexedText, Base):
    """One question of a help article (app/modules/ai/knowledge/*.md)."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint("article", "position"),
        _vector_index("knowledge_chunks"),
    )

    article: Mapped[str] = mapped_column(String(80))
    position: Mapped[int] = mapped_column(SmallInteger)
    title: Mapped[str] = mapped_column(String(200))


class MentorEmbedding(TimestampMixin, IndexedText, Base):
    __tablename__ = "mentor_embeddings"
    __table_args__ = (_vector_index("mentor_embeddings"),)

    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mentor_profiles.id", ondelete="CASCADE"), primary_key=True
    )
