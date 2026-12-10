import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.pagination import CursorPage, CursorParams
from app.modules.auth.dependencies import CurrentUser, MenteeUser
from app.modules.reviews.schemas import ReviewRead, ReviewWrite
from app.modules.reviews.service import ReviewServiceDep

router = APIRouter(tags=["reviews"])


@router.post("/bookings/{booking_id}/review", status_code=status.HTTP_201_CREATED)
async def create_review(
    booking_id: uuid.UUID, user: MenteeUser, data: ReviewWrite, reviews: ReviewServiceDep
) -> ReviewRead:
    """Review a completed session; one review per booking."""
    return ReviewRead.model_validate(await reviews.create(user, booking_id, data))


@router.get("/bookings/{booking_id}/review")
async def read_booking_review(
    booking_id: uuid.UUID, user: CurrentUser, reviews: ReviewServiceDep
) -> ReviewRead:
    return ReviewRead.model_validate(await reviews.for_booking(user, booking_id))


@router.put("/reviews/{review_id}")
async def update_review(
    review_id: uuid.UUID, user: MenteeUser, data: ReviewWrite, reviews: ReviewServiceDep
) -> ReviewRead:
    """The author may change a review for 7 days after writing it."""
    return ReviewRead.model_validate(await reviews.update(user, review_id, data))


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
