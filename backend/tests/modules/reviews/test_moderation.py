import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.models import BookingStatus
from app.modules.reviews.models import Moderation, Review
from app.modules.reviews.moderation import moderate
from app.modules.users.models import UserRole
from app.outbox.models import OutboxEvent
from tests.fakes import FakeLLM
from tests.modules.auth.helpers import bearer, create_user, login
from tests.modules.bookings.test_bookings_api import at, insert, make_mentor

pytestmark = pytest.mark.integration

ADMIN = "/api/v1/admin/reviews"
RUDE = "What a complete idiot."

type Headers = dict[str, str]


class Scene:
    def __init__(
        self,
        api: AsyncClient,
        db: AsyncSession,
        mentor_id: str,
        booking_id: uuid.UUID,
        headers: dict[str, Headers],
    ) -> None:
        self.api, self.db, self.mentor_id, self.headers = api, db, mentor_id, headers
        self.booking_url = f"/api/v1/bookings/{booking_id}/review"

    async def post(self, comment: str | None) -> str:
        body = {"rating": 1, "comment": comment}
        response = await self.api.post(self.booking_url, json=body, headers=self.headers["mentee"])
        assert response.status_code == 201, response.text
        review_id: str = response.json()["id"]
        return review_id

    async def check(self, review_id: str, problem: str) -> Moderation | None:
        llm = FakeLLM(data={"problem": problem})
        return await moderate(uuid.UUID(review_id), session=self.db, llm=llm)

    async def public(self) -> Any:
        response = await self.api.get(f"/api/v1/mentors/{self.mentor_id}/reviews")
        return response.json()["items"][0]

    async def decide(self, review_id: str, moderation: str, who: str = "admin") -> Any:
        url = f"{ADMIN}/{review_id}/moderation"
        return await self.api.put(url, json={"moderation": moderation}, headers=self.headers[who])

    async def queue(self) -> list[Any]:
        items: list[Any] = (await self.api.get(ADMIN, headers=self.headers["admin"])).json()[
            "items"
        ]
        return items


@pytest.fixture
async def scene(api: AsyncClient, db_session: AsyncSession) -> Scene:
    mentor_id, mentor = await make_mentor(api, db_session, "mentor@example.com")
    mentee = await create_user(db_session, "mentee@example.com")
    await create_user(db_session, "admin@example.com", role=UserRole.ADMIN)
    booking = await insert(db_session, mentor_id, mentee, at(-2, 10), BookingStatus.COMPLETED)
    headers = {
        "mentor": mentor,
        "mentee": bearer(await login(api, "mentee@example.com")),
        "admin": bearer(await login(api, "admin@example.com")),
    }
    return Scene(api, db_session, mentor_id, booking.id, headers)


async def test_a_flagged_comment_is_hidden_from_everyone_but_its_author(scene: Scene) -> None:
    review_id = await scene.post(RUDE)
    assert (await scene.public())["comment"] == RUDE

    assert await scene.check(review_id, "insult") is Moderation.FLAGGED

    shown = await scene.public()
    assert (shown["rating"], shown["comment"], shown["comment_hidden"]) == (1, None, True)
    own = (await scene.api.get(scene.booking_url, headers=scene.headers["mentee"])).json()
    assert (own["comment"], own["comment_hidden"]) == (RUDE, True)
    theirs = (await scene.api.get(scene.booking_url, headers=scene.headers["mentor"])).json()
    assert theirs["comment"] is None
    [waiting] = await scene.queue()
    assert (waiting["comment"], waiting["moderation_reason"]) == (RUDE, "insult")


async def test_the_admin_has_the_last_word(scene: Scene) -> None:
    review_id = await scene.post("They called my code stupid, but were right.")
    await scene.check(review_id, "insult")

    assert (await scene.decide(review_id, "approved")).status_code == 200

    assert (await scene.public())["comment_hidden"] is False
    assert await scene.queue() == []
    assert await scene.check(review_id, "insult") is None
    assert (await scene.decide(review_id, "rejected")).json()["moderation"] == "rejected"
    assert (await scene.public())["comment"] is None


async def test_a_good_comment_is_approved_and_an_edit_is_checked_again(scene: Scene) -> None:
    review_id = await scene.post("Late and unprepared.")
    assert await scene.check(review_id, "none") is Moderation.APPROVED

    async def edit(**body: Any) -> Moderation:
        response = await scene.api.put(
            f"/api/v1/reviews/{review_id}", json=body, headers=scene.headers["mentee"]
        )
        assert response.status_code == 200
        stmt = select(Review).execution_options(populate_existing=True)
        saved = (await scene.db.scalars(stmt)).one()
        return saved.moderation

    assert await edit(rating=2, comment="Late and unprepared.") == "approved"
    assert await edit(rating=2, comment=RUDE) == "pending"
    assert await edit(rating=2) == "approved"
    stmt = select(OutboxEvent.payload).where(OutboxEvent.topic == "review_saved")
    assert (await scene.db.scalars(stmt)).all() == [{"review_id": review_id}] * 2


async def test_a_comment_edited_during_the_check_keeps_waiting(scene: Scene) -> None:
    review_id = await scene.post("Fine.")

    class EditedMeanwhile(FakeLLM):
        async def generate(self, *args: Any, **kwargs: Any) -> Any:
            stmt = update(Review).values(comment=RUDE)
            await scene.db.execute(stmt.execution_options(synchronize_session=False))
            return await super().generate(*args, **kwargs)

    llm = EditedMeanwhile(data={"problem": "none"})
    assert await moderate(uuid.UUID(review_id), session=scene.db, llm=llm) is None
    assert await scene.db.scalar(select(Review.moderation)) is Moderation.PENDING


async def test_nothing_happens_without_a_comment_or_a_model(scene: Scene) -> None:
    review_id = await scene.post(None)
    assert await scene.check(review_id, "insult") is None
    assert await moderate(uuid.UUID(review_id), session=scene.db, llm=None) is None
    assert (await scene.public())["comment_hidden"] is False


async def test_only_admins_moderate(scene: Scene) -> None:
    review_id = await scene.post(RUDE)
    assert (await scene.api.get(ADMIN)).status_code == 401
    assert (await scene.api.get(ADMIN, headers=scene.headers["mentor"])).status_code == 403
    assert (await scene.decide(review_id, "rejected", "mentor")).status_code == 403
    assert (await scene.decide(review_id, "pending")).status_code == 422
    assert (await scene.decide(str(uuid.uuid7()), "approved")).status_code == 404
