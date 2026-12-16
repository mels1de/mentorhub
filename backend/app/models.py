# Every feature module's models must be imported here, otherwise Alembic autogenerate
# does not see their tables and proposes to drop them.
from app.db.base import Base
from app.modules.ai.models import (
    AIConversation,
    AITurn,
    KnowledgeChunk,
    LearningPlan,
    MentorEmbedding,
)
from app.modules.availability.models import AvailabilityOverride, AvailabilityRule
from app.modules.bookings.models import Booking
from app.modules.chat.models import Chat, ChatMessage
from app.modules.leads.models import Lead
from app.modules.mentors.models import MentorProfile
from app.modules.notifications.models import Notification
from app.modules.reviews.models import Review
from app.modules.session_notes.models import SessionNotes
from app.modules.skills.models import Skill
from app.modules.users.models import User
from app.outbox.models import OutboxEvent

__all__ = [
    "AIConversation",
    "AITurn",
    "AvailabilityOverride",
    "AvailabilityRule",
    "Base",
    "Booking",
    "Chat",
    "ChatMessage",
    "KnowledgeChunk",
    "Lead",
    "LearningPlan",
    "MentorEmbedding",
    "MentorProfile",
    "Notification",
    "OutboxEvent",
    "Review",
    "SessionNotes",
    "Skill",
    "User",
]
