import uuid

import structlog
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import LLMClient
from app.modules.session_notes.models import NotesStatus, SessionNotes
from app.modules.session_notes.summary import summarize

logger = structlog.stdlib.get_logger(__name__)


async def draft_summary(
    notes_id: uuid.UUID, *, session: AsyncSession, llm: LLMClient | None, last_try: bool
) -> NotesStatus | None:
    """None: nothing to do. Raises IntegrationUnavailableError when a later try may succeed."""
    row = await session.get(SessionNotes, notes_id)
    if row is None or row.status is not NotesStatus.PENDING:
        return None
    notes = row.notes
    await session.commit()  # no open transaction while the model works

    draft = None
    if llm is not None:
        try:
            draft = await summarize(llm, notes)
        except IntegrationUnavailableError:
            if not last_try:
                raise
            logger.warning("summary_failed", notes_id=str(notes_id), reason="unavailable")
        except IntegrationError:
            logger.warning("summary_failed", notes_id=str(notes_id), reason="unusable")
    status = NotesStatus.FAILED if draft is None else NotesStatus.READY
    # Notes changed meanwhile have their own task, and what the mentor shared is never replaced.
    saved = await session.scalar(
        update(SessionNotes)
        .where(
            SessionNotes.id == notes_id,
            SessionNotes.notes == notes,
            SessionNotes.status == NotesStatus.PENDING,
        )
        .values(
            status=status,
            summary=draft.summary if draft else None,
            action_items=draft.action_items if draft else [],
        )
        .returning(SessionNotes.id)
    )
    await session.commit()
    return None if saved is None else status
