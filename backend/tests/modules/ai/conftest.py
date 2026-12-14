import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.dependencies import get_embeddings, get_llm
from tests.fakes import FakeEmbeddings, FakeLLM
from tests.modules.auth.helpers import bearer, create_user, login


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def embeddings() -> FakeEmbeddings:
    return FakeEmbeddings()


@pytest.fixture
async def ai_api(
    app: FastAPI, api: AsyncClient, llm: FakeLLM, embeddings: FakeEmbeddings
) -> AsyncClient:
    app.dependency_overrides[get_llm] = lambda: llm
    app.dependency_overrides[get_embeddings] = lambda: embeddings
    return api


@pytest.fixture
async def mentee(api: AsyncClient, db_session: AsyncSession) -> dict[str, str]:
    await create_user(db_session)
    return bearer(await login(api))
