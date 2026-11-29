import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.skills.models import Skill, SkillCategory
from app.modules.skills.repository import SkillRepository
from app.modules.skills.schemas import SkillCreate
from app.modules.skills.service import SkillService
from app.modules.users.models import UserRole
from tests.modules.auth.helpers import bearer, create_user, login

pytestmark = pytest.mark.integration

SKILLS = "/api/v1/skills"
PYTHON = {"name": "Python", "category": "language"}


@pytest.fixture
async def admin(api: AsyncClient, db_session: AsyncSession) -> dict[str, str]:
    await create_user(db_session, "admin@example.com", role=UserRole.ADMIN)
    return bearer(await login(api, "admin@example.com"))


async def create_skill(
    session: AsyncSession, name: str = "Python", category: SkillCategory = SkillCategory.LANGUAGE
) -> Skill:
    return await SkillService(session).create(SkillCreate(name=name, category=category))


async def archive(session: AsyncSession, skill: Skill) -> None:
    await SkillService(session).archive(skill.id)


async def names(api: AsyncClient, **kwargs: Any) -> list[str]:
    response = await api.get(SKILLS, **kwargs)
    assert response.status_code == 200, response.text
    return [item["name"] for item in response.json()["items"]]


async def test_admin_creates_a_skill(api: AsyncClient, admin: dict[str, str]) -> None:
    response = await api.post(
        SKILLS, json={"name": "  System   Design ", "category": "backend"}, headers=admin
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "System Design"
    assert body["slug"] == "system-design"
    assert body["is_active"] is True


@pytest.mark.parametrize("name", ["Python", "pYTHON", "python.", " python "])
async def test_same_name_in_any_spelling_is_409(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str], name: str
) -> None:
    await create_skill(db_session)

    response = await api.post(SKILLS, json=PYTHON | {"name": name}, headers=admin)

    assert response.status_code == 409
    assert response.json()["code"] == "skill_exists"


async def test_similar_languages_can_coexist(api: AsyncClient, admin: dict[str, str]) -> None:
    for name in ("C", "C++", "C#"):
        response = await api.post(SKILLS, json=PYTHON | {"name": name}, headers=admin)
        assert response.status_code == 201, response.text


async def test_conflict_with_an_archived_skill_suggests_restoring(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str]
) -> None:
    await archive(db_session, await create_skill(db_session))

    response = await api.post(SKILLS, json=PYTHON, headers=admin)

    assert response.status_code == 409
    assert "restore" in response.json()["detail"]


async def test_lost_create_race_is_409(
    api: AsyncClient,
    db_session: AsyncSession,
    admin: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await create_skill(db_session)

    async def nothing_yet(*_: object) -> None:
        return None

    monkeypatch.setattr(SkillRepository, "find_by_name_or_slug", nothing_yet)
    response = await api.post(SKILLS, json=PYTHON, headers=admin)

    assert response.status_code == 409
    assert response.json()["code"] == "skill_exists"


async def test_lost_rename_race_is_409(
    api: AsyncClient,
    db_session: AsyncSession,
    admin: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await create_skill(db_session)
    vue = await create_skill(db_session, "Vue")

    async def nothing_yet(*_: object) -> None:
        return None

    monkeypatch.setattr(SkillRepository, "find_by_name", nothing_yet)
    response = await api.patch(f"{SKILLS}/{vue.id}", json={"name": "PYTHON"}, headers=admin)

    assert response.status_code == 409


async def test_database_rejects_a_different_case_duplicate(db_session: AsyncSession) -> None:
    await create_skill(db_session)
    db_session.add(Skill(name="PYTHON", slug="other", category=SkillCategory.LANGUAGE))

    with pytest.raises(IntegrityError, match="uq_skills_name"):
        await db_session.flush()


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": "", "category": "language"},
        {"name": "+++", "category": "language"},
        {"name": "Пайтон", "category": "language"},
        {"name": "a\u0000b", "category": "language"},
        {"name": "x" * 65, "category": "language"},
        {"name": "Python", "category": "unknown"},
    ],
)
async def test_invalid_create_is_422(
    api: AsyncClient, admin: dict[str, str], body: dict[str, str]
) -> None:
    response = await api.post(SKILLS, json=body, headers=admin)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
async def test_writing_needs_authentication(
    api: AsyncClient, db_session: AsyncSession, method: str
) -> None:
    skill = await create_skill(db_session)
    url = SKILLS if method == "POST" else f"{SKILLS}/{skill.id}"

    assert (await api.request(method, url, json=PYTHON)).status_code == 401


@pytest.mark.parametrize("role", [UserRole.MENTEE, UserRole.MENTOR])
@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
async def test_non_admins_cannot_write(
    api: AsyncClient, db_session: AsyncSession, method: str, role: UserRole
) -> None:
    skill = await create_skill(db_session)
    await create_user(db_session, role=role)
    headers = bearer(await login(api))
    url = SKILLS if method == "POST" else f"{SKILLS}/{skill.id}"

    response = await api.request(method, url, json=PYTHON, headers=headers)

    assert response.status_code == 403
    assert response.json()["code"] == "permission_denied"


async def test_guests_list_active_skills_sorted_by_name(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    for name in ("Vue", "angular", "Python"):
        await create_skill(db_session, name)
    await archive(db_session, await create_skill(db_session, "Flash"))

    assert await names(api) == ["angular", "Python", "Vue"]


async def test_pagination(api: AsyncClient, db_session: AsyncSession) -> None:
    for name in ("A", "B", "C"):
        await create_skill(db_session, name)

    body = (await api.get(SKILLS, params={"page": 2, "size": 2})).json()

    assert [item["name"] for item in body["items"]] == ["C"]
    assert (body["total"], body["pages"]) == (3, 2)


async def test_search_is_case_insensitive_and_filters_by_category(
    api: AsyncClient, db_session: AsyncSession
) -> None:
    await create_skill(db_session, "JavaScript")
    await create_skill(db_session, "Java")
    await create_skill(db_session, "Java Spring", SkillCategory.BACKEND)

    assert await names(api, params={"q": "SCRIPT"}) == ["JavaScript"]
    assert await names(api, params={"q": "java", "category": "backend"}) == ["Java Spring"]
    assert await names(api, params={"q": "cobol"}) == []


async def test_search_matches_a_literal_slash(api: AsyncClient, db_session: AsyncSession) -> None:
    await create_skill(db_session, "CI/CD", SkillCategory.DEVOPS)

    assert await names(api, params={"q": "i/c"}) == ["CI/CD"]


@pytest.mark.parametrize("q", ["%", "_", "\\", "P%n"])
async def test_like_wildcards_are_literal(
    api: AsyncClient, db_session: AsyncSession, q: str
) -> None:
    await create_skill(db_session)

    assert await names(api, params={"q": q}) == []


@pytest.mark.parametrize(
    "params", [{"size": 101}, {"category": "unknown"}, {"q": "a\u0000"}, {"q": "x" * 65}]
)
async def test_invalid_list_params_are_422(api: AsyncClient, params: dict[str, Any]) -> None:
    assert (await api.get(SKILLS, params=params)).status_code == 422


async def test_only_admins_list_archived(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str]
) -> None:
    await archive(db_session, await create_skill(db_session))
    await create_user(db_session)
    mentee = bearer(await login(api))
    params = {"include_archived": True}

    assert (await api.get(SKILLS, params=params)).status_code == 401
    assert (await api.get(SKILLS, params=params, headers=mentee)).status_code == 403
    assert await names(api, params=params, headers=admin) == ["Python"]


async def test_public_read_with_a_bad_token_is_401(api: AsyncClient) -> None:
    assert (await api.get(SKILLS, headers=bearer("garbage"))).status_code == 401


async def test_read_one(api: AsyncClient, db_session: AsyncSession) -> None:
    skill = await create_skill(db_session)

    response = await api.get(f"{SKILLS}/{skill.id}")

    assert response.status_code == 200
    assert response.json()["slug"] == "python"


async def test_archived_skill_is_404_except_for_admins(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str]
) -> None:
    skill = await create_skill(db_session)
    await archive(db_session, skill)
    url = f"{SKILLS}/{skill.id}"

    response = await api.get(url)

    assert response.status_code == 404
    assert response.json()["code"] == "skill_not_found"
    assert (await api.get(url, headers=admin)).status_code == 200


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
async def test_unknown_id_is_404(api: AsyncClient, admin: dict[str, str], method: str) -> None:
    response = await api.request(method, f"{SKILLS}/{uuid.uuid7()}", json={}, headers=admin)

    assert response.status_code == 404
    assert response.json()["code"] == "skill_not_found"


async def test_patch_changes_only_sent_fields_and_keeps_the_slug(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str]
) -> None:
    skill = await create_skill(db_session)

    response = await api.patch(f"{SKILLS}/{skill.id}", json={"name": "Python 3"}, headers=admin)

    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["slug"], body["category"]) == ("Python 3", "python", "language")


async def test_own_name_in_another_case_is_not_a_conflict(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str]
) -> None:
    skill = await create_skill(db_session, "javascript")

    response = await api.patch(f"{SKILLS}/{skill.id}", json={"name": "JavaScript"}, headers=admin)

    assert response.status_code == 200
    assert response.json()["name"] == "JavaScript"


async def test_rename_to_a_taken_name_is_409(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str]
) -> None:
    await create_skill(db_session)
    vue = await create_skill(db_session, "Vue")

    response = await api.patch(f"{SKILLS}/{vue.id}", json={"name": "python"}, headers=admin)

    assert response.status_code == 409


@pytest.mark.parametrize("field", ["name", "category", "is_active"])
async def test_patch_rejects_explicit_null(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str], field: str
) -> None:
    skill = await create_skill(db_session)

    response = await api.patch(f"{SKILLS}/{skill.id}", json={field: None}, headers=admin)

    assert response.status_code == 422


async def test_delete_archives_idempotently_and_patch_restores(
    api: AsyncClient, db_session: AsyncSession, admin: dict[str, str]
) -> None:
    skill = await create_skill(db_session)
    url = f"{SKILLS}/{skill.id}"

    assert (await api.delete(url, headers=admin)).status_code == 204
    assert (await api.delete(url, headers=admin)).status_code == 204
    assert await names(api) == []

    restored = await api.patch(url, json={"is_active": True}, headers=admin)
    assert restored.status_code == 200
    assert await names(api) == ["Python"]
