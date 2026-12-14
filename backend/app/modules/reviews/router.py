import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.pagination import CursorPage, CursorParams, Page
from app.modules.auth.dependencies import AdminUser, CurrentUser, MenteeUser
from app.modules.reviews.schemas import (
    ModerationDecision,
    ReviewAdminParams,
    ReviewAdminRead,
    ReviewRead,
    ReviewWrite,
)
from app.modules.reviews.service import ReviewServiceDep

router = APIRouter(tags=["reviews"])


@router.post("/bookings/{booking_id}/review", status_code=status.HTTP_201_CREATED)
async def create_review(
    booking_id: uuid.UUID, user: MenteeUser, data: ReviewWrite, reviews: ReviewServiceDep
) -> ReviewRead:
    """Review a completed session; one review per booking."""
    return ReviewRead.of(await reviews.create(user, booking_id, data), viewer_id=user.id)


@router.get("/bookings/{booking_id}/review")
async def read_booking_review(
    booking_id: uuid.UUID, user: CurrentUser, reviews: ReviewServiceDep
) -> ReviewRead:
    return ReviewRead.of(await reviews.for_booking(user, booking_id), viewer_id=user.id)


@router.put("/reviews/{review_id}")
async def update_review(
    review_id: uuid.UUID, user: MenteeUser, data: ReviewWrite, reviews: ReviewServiceDep
) -> ReviewRead:
    """The author may change a review for 7 days after writing it."""
    return ReviewRead.of(await reviews.update(user, review_id, data), viewer_id=user.id)


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(review_id: uuid.UUID, user: MenteeUser, reviews: ReviewServiceDep) -> None:
    await reviews.delete(user, review_id)


@router.get("/mentors/{mentor_id}/reviews")
async def list_mentor_reviews(
    mentor_id: uuid.UUID,
    params: Annotated[CursorParams, Query()],
    reviews: ReviewServiceDep,
) -> CursorPage[ReviewRead]:
    """Newest first."""
    return await reviews.page(mentor_id, params)


@router.get("/admin/reviews")
async def list_reviews_to_moderate(
    _: AdminUser, params: Annotated[ReviewAdminParams, Query()], reviews: ReviewServiceDep
) -> Page[ReviewAdminRead]:
    """Comments by moderation status, by default those the AI has hidden. Oldest first."""
    return await reviews.admin_page(params)


@router.put("/admin/reviews/{review_id}/moderation")
async def moderate_review(
    review_id: uuid.UUID, admin: AdminUser, data: ModerationDecision, reviews: ReviewServiceDep
) -> ReviewAdminRead:
    """Show the comment or keep it hidden. The star rating counts in both cases."""
    return ReviewAdminRead.model_validate(await reviews.decide(admin, review_id, data))
