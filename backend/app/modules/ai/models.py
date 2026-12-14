import uuid
from enum import StrEnum
from typing import Any

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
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


class AIConversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_conversations"
    __table_args__ = (Index("ix_ai_conversations_user_id_updated_at", "user_id", "updated_at"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))


class AITurn(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A question with its answer, written together: there is no half-finished state."""

    __tablename__ = "ai_turns"
    __table_args__ = (
        # UNIQUE: two tabs asking at the same time can't both become turn 5.
        UniqueConstraint("conversation_id", "position"),
        CheckConstraint("position >= 1", name="position_positive"),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_conversations.id", ondelete="CASCADE")
    )
    position: Mapped[int] = mapped_column(SmallInteger)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    # A copy, not a link: the article may change after the answer was given.
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)


class PlanStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class LearningPlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "learning_plans"
    __table_args__ = (
        # A double click must not start two slow jobs.
        Index(
            "uq_learning_plans_one_pending",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index("ix_learning_plans_user_id_created_at", "user_id", "created_at"),
        CheckConstraint("(status = 'ready') = (weeks IS NOT NULL)", name="weeks_when_ready"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    goal: Mapped[str] = mapped_column(Text)
    level: Mapped[str] = mapped_column(String(20))
    hours_per_week: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[PlanStatus] = mapped_column(
        Enum(
            PlanStatus,
            name="learning_plan_status",
            native_enum=False,
            create_constraint=True,
            length=16,
            values_callable=lambda members: [m.value for m in members],
        ),
        default=PlanStatus.PENDING,
    )
    weeks: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB(none_as_null=True))
    done_weeks: Mapped[list[int]] = mapped_column(
        ARRAY(SmallInteger), default=list, server_default=text("'{}'")
    )
