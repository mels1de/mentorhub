import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import structlog
from fastapi import Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import PermissionDeniedError
from app.core.pagination import CursorPage, CursorParams, Page
from app.db.session import SessionDep
from app.modules.bookings.models import BookingStatus
from app.modules.bookings.service import BookingService, BookingServiceDep
from app.modules.mentors.service import MentorService, MentorServiceDep
from app.modules.reviews.exceptions import (
    ReviewExistsError,
    ReviewLockedError,
    ReviewNotAllowedError,
    ReviewNotFoundError,
)
from app.modules.reviews.models import Moderation, Review
from app.modules.reviews.repository import ReviewRepository
from app.modules.reviews.schemas import (
    ModerationDecision,
    ReviewAdminParams,
    ReviewAdminRead,
    ReviewRead,
    ReviewWrite,
)
from app.modules.users.models import User
from app.outbox import relay as outbox

EDIT_WINDOW = timedelta(days=7)
SAVED_TOPIC = "review_saved"

logger = structlog.stdlib.get_logger(__name__)


class ReviewService:
    def __init__(
        self, session: AsyncSession, bookings: BookingService, mentors: MentorService
    ) -> None:
        self.session = session
        self.repo = ReviewRepository(session)
        self.bookings = bookings
        self.mentors = mentors

    async def create(self, user: User, booking_id: uuid.UUID, data: ReviewWrite) -> Review:
        booking = await self.bookings.get(user, booking_id)
        if booking.mentee_id != user.id:
            raise PermissionDeniedError("Only the mentee reviews a session.")
        if booking.status is not BookingStatus.COMPLETED:
            raise ReviewNotAllowedError("Only a completed session can be reviewed.")

        profile = await self.mentors.lock_for_rating(booking.mentor_id)
        review = Review(
            id=uuid.uuid7(),
            booking_id=booking.id,
            mentor_id=booking.mentor_id,
            mentee_id=user.id,
            rating=data.rating,
            comment=data.comment,
        )
        self._needs_check(review)
        self.repo.add(review)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            # The UNIQUE on booking_id, not a prior SELECT, decides: it also holds for races.
            await self.session.rollback()
            raise ReviewExistsError("This session already has a review.") from exc
        self.mentors.set_rating(profile, *await self.repo.aggregate(profile.id))
        await self.session.commit()
        await self.mentors.rating_committed()
        return review

    async def for_booking(self, user: User, booking_id: uuid.UUID) -> Review:
        await self.bookings.get(user, booking_id)  # 404 unless the caller took part
        review = await self.repo.get_by_booking(booking_id)
        if review is None:
            raise ReviewNotFoundError("This session has no review yet.")
        return review

    async def update(self, user: User, review_id: uuid.UUID, data: ReviewWrite) -> Review:
        review = await self._editable(user, review_id)
        profile = await self.mentors.lock_for_rating(review.mentor_id)
        changed = review.comment != data.comment
        review.rating, review.comment = data.rating, data.comment
        if changed:
            self._needs_check(review)
        await self.session.flush()
        self.mentors.set_rating(profile, *await self.repo.aggregate(profile.id))
        await self.session.commit()
        await self.mentors.rating_committed()
        # updated_at is set by the database; load it now, async, not lazily during serialisation.
        await self.session.refresh(review, ["updated_at"])
        return review

    async def delete(self, user: User, review_id: uuid.UUID) -> None:
        review = await self._editable(user, review_id)
        profile = await self.mentors.lock_for_rating(review.mentor_id)
        await self.repo.delete(review)
        await self.session.flush()
        self.mentors.set_rating(profile, *await self.repo.aggregate(profile.id))
        await self.session.commit()
        await self.mentors.rating_committed()

    async def page(self, mentor_id: uuid.UUID, params: CursorParams) -> CursorPage[ReviewRead]:
        await self.mentors.get_published(mentor_id)
        items, cursor = await self.repo.page(mentor_id, params)
        return CursorPage(
            items=[ReviewRead.of(r) for r in items],
            next_cursor=cursor,
            has_more=cursor is not None,
        )

    async def distribution(self, mentor_id: uuid.UUID) -> dict[int, int]:
        """How many reviews gave 1, 2, 3, 4 and 5 stars."""
        return await self.repo.distribution(mentor_id)

    async def admin_page(self, params: ReviewAdminParams) -> Page[ReviewAdminRead]:
        items, total = await self.repo.by_moderation(params.moderation, params)
        return Page.create([ReviewAdminRead.model_validate(r) for r in items], total, params)

    async def decide(
        self, admin: User, review_id: uuid.UUID, decision: ModerationDecision
    ) -> Review:
        """The last word on a comment: the AI never changes it afterwards."""
        review = await self.repo.get(review_id)
        if review is None:
            raise ReviewNotFoundError("Review not found.")
        review.moderation = decision.moderation
        await self.session.commit()
        logger.info(
            "review_moderated",
            review_id=str(review_id),
            admin_id=str(admin.id),
            decision=decision.moderation.value,
        )
        return review

    def _needs_check(self, review: Review) -> None:
        review.moderation_reason = None
        if review.comment is None:
            review.moderation = Moderation.APPROVED
            return
        review.moderation = Moderation.PENDING
        outbox.add(self.session, SAVED_TOPIC, {"review_id": str(review.id)})

    async def _editable(self, user: User, review_id: uuid.UUID) -> Review:
        review = await self.repo.get(review_id)
        if review is None:
            raise ReviewNotFoundError("Review not found.")
        if review.mentee_id != user.id:
            raise PermissionDeniedError("Only the author can change a review.")
        if datetime.now(UTC) - review.created_at > EDIT_WINDOW:
            raise ReviewLockedError("A review can be changed only within 7 days.")
        return review


def get_review_service(
    session: SessionDep, bookings: BookingServiceDep, mentors: MentorServiceDep
) -> ReviewService:
    return ReviewService(session, bookings, mentors)


ReviewServiceDep = Annotated[ReviewService, Depends(get_review_service)]
