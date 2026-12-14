import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.exceptions import IntegrationUnavailableError
from app.modules.mentors.models import MentorProfile
from app.modules.mentors.repository import MentorRepository
from app.modules.skills.models import Skill, SkillCategory
from app.modules.skills.schemas import SkillCreate
from app.modules.skills.service import SkillService
from app.modules.users.models import User, UserRole
from app.modules.users.service import UserService
from app.outbox.models import OutboxEvent
from tests.fakes import FakeStorage
from tests.modules.auth.helpers import bearer, create_user, login

pytestmark = pytest.mark.integration

MENTORS = "/api/v1/mentors"
ME = f"{MENTORS}/me"
UPLOAD = f"{ME}/avatar/upload"
AVATAR = f"{ME}/avatar"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 20

type Headers = dict[str, str]


@pytest.fixture
async def mentor(db_session: AsyncSession) -> User:
    return await create_user(db_session, "mentor@example.com", role=UserRole.MENTOR)


@pytest.fixture
async def headers(api: AsyncClient, mentor: User) -> Headers:
    return bearer(await login(api, "mentor@example.com"))


@pytest.fixture
async def python(db_session: AsyncSession) -> Skill:
    return await create_skill(db_session, "Python")


async def create_skill(session: AsyncSession, name: str) -> Skill:
    data = SkillCreate(name=name, category=SkillCategory.LANGUAGE)
    return await SkillService(session).create(data)


def profile_body(*skills: Skill, **changes: Any) -> dict[str, Any]:
    return {
        "display_name": "Olena K.",
        "headline": "Senior Python engineer",
        "bio": "Line one.\nLine two.",
        "hourly_rate": "45.50",
        "years_of_experience": 8,
        "skill_ids": [str(skill.id) for skill in skills],
    } | changes


async def save(api: AsyncClient, headers: Headers, *skills: Skill, **changes: Any) -> Any:
    response = await api.put(ME, json=profile_body(*skills, **changes), headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def publish(api: AsyncClient, session: AsyncSession, mentor: User, headers: Headers) -> None:
    await UserService(session).mark_email_verified(mentor)
    response = await api.post(f"{ME}/publish", headers=headers)
    assert response.status_code == 200, response.text


async def upload(
    api: AsyncClient, storage: FakeStorage, mentor: User, headers: Headers, data: bytes = PNG
) -> str:
    """Ask for an upload URL and store `data` the way the browser's PUT would."""
    body = {"content_type": "image/png", "content_length": len(data)}
    response = await api.post(UPLOAD, json=body, headers=headers)
    assert response.status_code == 200, response.text
    upload_id: str = response.json()["upload_id"]
    await storage.put(f"uploads/avatars/{mentor.id}/{upload_id}", data, content_type="image/png")
    return upload_id


# --- profile ---------------------------------------------------------------------------


async def test_profile_is_created_then_replaced(
    api: AsyncClient, db_session: AsyncSession, headers: Headers, python: Skill
) -> None:
    vue = await create_skill(db_session, "Vue")
    created = await save(api, headers, vue, python)

    assert created["is_published"] is False
    assert created["hourly_rate"] == "45.50"
    assert [s["name"] for s in created["skills"]] == ["Python", "Vue"]

    updated = await save(api, headers, vue, headline="Frontend lead", hourly_rate="60")

    assert updated["id"] == created["id"]
    assert updated["headline"] == "Frontend lead"
    assert [s["name"] for s in updated["skills"]] == ["Vue"]
    assert (await api.get(ME, headers=headers)).json() == updated


async def test_own_profile_is_404_until_created(api: AsyncClient, headers: Headers) -> None:
    for method, url in [("GET", ME), ("POST", f"{ME}/unpublish"), ("DELETE", AVATAR)]:
        response = await api.request(method, url, headers=headers)
        assert response.status_code == 404
        assert response.json()["code"] == "mentor_not_found"


@pytest.mark.parametrize(
    "changes",
    [
        {"display_name": "   "},
        {"display_name": "x" * 81},
        {"headline": "two\nlines"},
        {"bio": "nul\u0000byte"},
        {"hourly_rate": "-1"},
        {"hourly_rate": "1.005"},
        {"hourly_rate": "1000000"},
        {"hourly_rate": "NaN"},
        {"years_of_experience": 61},
        {"skill_ids": []},
        {"skill_ids": [str(uuid.uuid4()) for _ in range(16)]},
    ],
)
async def test_invalid_profile_is_422(
    api: AsyncClient, headers: Headers, python: Skill, changes: dict[str, Any]
) -> None:
    response = await api.put(ME, json=profile_body(python, **changes), headers=headers)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_unknown_skill_is_rejected(api: AsyncClient, headers: Headers, python: Skill) -> None:
    unknown = str(uuid.uuid4())
    body = profile_body(skill_ids=[str(python.id), unknown])

    response = await api.put(ME, json=body, headers=headers)

    assert response.status_code == 422
    assert response.json()["code"] == "unknown_skills"
    assert response.json()["skill_ids"] == [unknown]


async def test_archived_skill_can_stay_but_not_be_added(
    api: AsyncClient, db_session: AsyncSession, headers: Headers, python: Skill
) -> None:
    flash = await create_skill(db_session, "Flash")
    await save(api, headers, python)
    for skill in (python, flash):
        await SkillService(db_session).archive(skill.id)

    kept = await save(api, headers, python, headline="Still here")
    added = await api.put(ME, json=profile_body(python, flash), headers=headers)

    assert [s["name"] for s in kept["skills"]] == ["Python"]
    assert added.status_code == 422
    assert added.json()["skill_ids"] == [str(flash.id)]


async def test_lost_create_race_is_409(
    api: AsyncClient, headers: Headers, python: Skill, monkeypatch: pytest.MonkeyPatch
) -> None:
    await save(api, headers, python)

    async def nothing_yet(*_: object, **__: object) -> None:
        return None

    monkeypatch.setattr(MentorRepository, "get_by_user", nothing_yet)
    response = await api.put(ME, json=profile_body(python), headers=headers)

    assert response.status_code == 409
    assert response.json()["code"] == "mentor_profile_conflict"


async def test_database_rejects_a_negative_rate(
    db_session: AsyncSession, mentor: User, python: Skill
) -> None:
    fields = profile_body() | {"hourly_rate": -1}
    del fields["skill_ids"]
    db_session.add(MentorProfile(user_id=mentor.id, skills=[python], **fields))

    with pytest.raises(IntegrityError, match="hourly_rate_not_negative"):
        await db_session.flush()


OWN_ENDPOINTS = [
    ("GET", ME),
    ("PUT", ME),
    ("POST", f"{ME}/publish"),
    ("POST", f"{ME}/unpublish"),
    ("POST", UPLOAD),
    ("PUT", AVATAR),
    ("DELETE", AVATAR),
]


@pytest.mark.parametrize(("method", "url"), OWN_ENDPOINTS)
async def test_own_endpoints_need_authentication(api: AsyncClient, method: str, url: str) -> None:
    assert (await api.request(method, url)).status_code == 401


@pytest.mark.parametrize("role", [UserRole.MENTEE, UserRole.ADMIN])
@pytest.mark.parametrize(("method", "url"), OWN_ENDPOINTS)
async def test_own_endpoints_are_for_mentors_only(
    api: AsyncClient, db_session: AsyncSession, method: str, url: str, role: UserRole
) -> None:
    await create_user(db_session, role=role)

    response = await api.request(method, url, headers=bearer(await login(api)))

    assert response.status_code == 403


# --- publishing ------------------------------------------------------------------------


async def test_published_profile_is_public_without_private_fields(
    api: AsyncClient, db_session: AsyncSession, mentor: User, headers: Headers, python: Skill
) -> None:
    profile = await save(api, headers, python)
    await publish(api, db_session, mentor, headers)

    response = await api.get(f"{MENTORS}/{profile['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["display_name"] == "Olena K."
    assert not {"email", "user_id", "avatar_key", "is_published"} & body.keys()


async def test_publishing_needs_a_confirmed_email(
    api: AsyncClient, headers: Headers, python: Skill
) -> None:
    await save(api, headers, python)

    response = await api.post(f"{ME}/publish", headers=headers)

    assert response.status_code == 422
    assert response.json()["code"] == "email_not_verified"


async def test_unpublished_disabled_and_unknown_mentors_are_404(
    api: AsyncClient, db_session: AsyncSession, mentor: User, headers: Headers, python: Skill
) -> None:
    profile = await save(api, headers, python)
    url = f"{MENTORS}/{profile['id']}"
    assert (await api.get(url)).status_code == 404

    await publish(api, db_session, mentor, headers)
    assert (await api.get(url)).status_code == 200
    assert (await api.post(f"{ME}/unpublish", headers=headers)).json()["is_published"] is False
    assert (await api.get(url)).status_code == 404

    await publish(api, db_session, mentor, headers)
    mentor.is_active = False
    await db_session.commit()
    assert (await api.get(url)).status_code == 404
    assert (await api.get(f"{MENTORS}/{uuid.uuid4()}")).status_code == 404


# --- avatar ----------------------------------------------------------------------------


async def test_avatar_upload_confirm_replace_and_remove(
    api: AsyncClient, storage: FakeStorage, mentor: User, headers: Headers, python: Skill
) -> None:
    profile = await save(api, headers, python)
    first = await upload(api, storage, mentor, headers)

    response = await api.put(AVATAR, json={"upload_id": first}, headers=headers)

    assert response.status_code == 200
    [first_key] = storage.objects
    assert first_key.startswith(f"avatars/{profile['id']}/")
    assert first_key.endswith(".png")
    assert first_key in response.json()["avatar_url"]

    second = await upload(api, storage, mentor, headers, JPEG)
    await api.put(AVATAR, json={"upload_id": second}, headers=headers)

    [second_key] = storage.objects
    assert second_key.endswith(".jpg")
    # The type comes from the content, not from what the client declared.
    assert storage.objects[second_key][1] == "image/jpeg"

    assert (await api.delete(AVATAR, headers=headers)).status_code == 204
    assert storage.objects == {}
    assert (await api.get(ME, headers=headers)).json()["avatar_url"] is None


@pytest.mark.parametrize("data", [b"<svg onload=alert(1)>", b"x" * 20, PNG + b"0" * 2_100_000])
async def test_a_wrong_file_is_rejected_and_deleted(
    api: AsyncClient,
    storage: FakeStorage,
    mentor: User,
    headers: Headers,
    python: Skill,
    data: bytes,
) -> None:
    await save(api, headers, python)
    upload_id = await upload(api, storage, mentor, headers)
    key = f"uploads/avatars/{mentor.id}/{upload_id}"
    await storage.put(key, data, content_type="image/png")

    response = await api.put(AVATAR, json={"upload_id": upload_id}, headers=headers)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_avatar"
    assert storage.objects == {}


async def test_file_swapped_after_the_check_is_rejected(
    api: AsyncClient,
    storage: FakeStorage,
    mentor: User,
    headers: Headers,
    python: Skill,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await save(api, headers, python)
    upload_id = await upload(api, storage, mentor, headers)
    key = f"uploads/avatars/{mentor.id}/{upload_id}"
    copy = storage.copy

    async def swap_then_copy(source: str, target: str, *, etag: str, content_type: str) -> bool:
        await storage.put(key, b"<script>", content_type="text/html")
        return await copy(source, target, etag=etag, content_type=content_type)

    monkeypatch.setattr(storage, "copy", swap_then_copy)
    response = await api.put(AVATAR, json={"upload_id": upload_id}, headers=headers)

    assert response.status_code == 422
    assert (await api.get(ME, headers=headers)).json()["avatar_url"] is None


async def test_confirming_without_an_upload_is_422(
    api: AsyncClient, headers: Headers, python: Skill
) -> None:
    await save(api, headers, python)

    response = await api.put(AVATAR, json={"upload_id": str(uuid.uuid4())}, headers=headers)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_avatar"


async def test_someone_elses_upload_cannot_be_claimed(
    api: AsyncClient,
    db_session: AsyncSession,
    storage: FakeStorage,
    mentor: User,
    headers: Headers,
    python: Skill,
) -> None:
    await save(api, headers, python)
    upload_id = await upload(api, storage, mentor, headers)
    await create_user(db_session, "other@example.com", role=UserRole.MENTOR)
    other = bearer(await login(api, "other@example.com"))
    await save(api, other, python)

    response = await api.put(AVATAR, json={"upload_id": upload_id}, headers=other)

    assert response.status_code == 422
    assert len(storage.objects) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"content_type": "image/svg+xml", "content_length": 10},
        {"content_type": "image/png", "content_length": 0},
        {"content_type": "image/png", "content_length": 2 * 1024 * 1024 + 1},
    ],
)
async def test_upload_request_is_validated(
    api: AsyncClient, headers: Headers, python: Skill, body: dict[str, Any]
) -> None:
    await save(api, headers, python)

    assert (await api.post(UPLOAD, json=body, headers=headers)).status_code == 422


async def test_failed_cleanup_does_not_fail_the_request(
    api: AsyncClient,
    storage: FakeStorage,
    mentor: User,
    headers: Headers,
    python: Skill,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await save(api, headers, python)
    upload_id = await upload(api, storage, mentor, headers)

    async def unavailable(key: str) -> None:
        raise IntegrationUnavailableError("down")

    monkeypatch.setattr(storage, "delete", unavailable)
    response = await api.put(AVATAR, json={"upload_id": upload_id}, headers=headers)

    assert response.status_code == 200
    assert response.json()["avatar_url"]


async def test_saving_a_profile_asks_for_a_new_ai_index(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user(db_session, role=UserRole.MENTOR)
    skill = await create_skill(db_session, "Python")
    headers = bearer(await login(api))

    response = await api.put("/api/v1/mentors/me", json=profile_body(skill), headers=headers)

    event = await db_session.scalar(select(OutboxEvent).where(OutboxEvent.topic == "mentor_saved"))
    assert event is not None
    assert event.payload == {"mentor_id": response.json()["id"]}
