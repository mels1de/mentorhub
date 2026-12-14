from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session_factory
from app.modules.ai.dependencies import get_embeddings, get_llm
from app.outbox.kick import get_kick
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
    app: FastAPI,
    api: AsyncClient,
    db_session: AsyncSession,
    llm: FakeLLM,
    embeddings: FakeEmbeddings,
) -> AsyncClient:
    app.dependency_overrides[get_llm] = lambda: llm
    app.dependency_overrides[get_embeddings] = lambda: embeddings

    # What is written after a stream must land in the test's transaction too.
    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session_factory] = lambda: session

    async def no_broker() -> None:
        return None

    app.dependency_overrides[get_kick] = lambda: no_broker
    return api


@pytest.fixture
async def mentee(api: AsyncClient, db_session: AsyncSession) -> dict[str, str]:
    await create_user(db_session)
    return bearer(await login(api))
