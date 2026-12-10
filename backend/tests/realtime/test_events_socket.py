import json
import uuid
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from redis import Redis as SyncRedis
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User, UserRole
from app.realtime import channel
from app.realtime import router as realtime

pytestmark = pytest.mark.integration

USER = User(id=uuid.uuid7(), email="u@example.com", role=UserRole.MENTEE, is_active=True)


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    app = create_app(settings)
    app.dependency_overrides[get_current_user] = lambda: USER
    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    # TestClient runs the app in its own thread and event loop, lifespan included.
    with TestClient(app) as client:
        yield client


@pytest.fixture
def publisher(settings: Settings) -> Iterator[SyncRedis]:
    redis = SyncRedis.from_url(settings.redis_url, decode_responses=True)
    yield redis
    redis.flushdb()
    redis.close()


def ticket(client: TestClient) -> str:
    response = client.post("/api/v1/realtime/ticket")
    assert response.status_code == 200
    assert response.json()["expires_in"] == 30
    value: str = response.json()["ticket"]
    return value


def test_published_events_reach_the_users_socket(client: TestClient, publisher: SyncRedis) -> None:
    with client.websocket_connect(f"/ws/events?ticket={ticket(client)}") as socket:
        publisher.publish(channel(uuid.uuid7()), json.dumps({"type": "for someone else"}))
        publisher.publish(channel(USER.id), json.dumps({"type": "notification"}))

        assert socket.receive_json() == {"type": "notification"}


def test_a_ticket_opens_one_socket_only(client: TestClient) -> None:
    value = ticket(client)
    with client.websocket_connect(f"/ws/events?ticket={value}"):
        pass

    with (
        pytest.raises(WebSocketDisconnect) as refused,
        client.websocket_connect(f"/ws/events?ticket={value}"),
    ):
        pass
    assert refused.value.code == realtime.POLICY_VIOLATION


@pytest.mark.parametrize("query", ["", "?ticket=", "?ticket=forged"])
def test_sockets_without_a_valid_ticket_are_refused(client: TestClient, query: str) -> None:
    with (
        pytest.raises(WebSocketDisconnect) as refused,
        client.websocket_connect(f"/ws/events{query}"),
    ):
        pass
    assert refused.value.code == realtime.POLICY_VIOLATION


def test_idle_sockets_get_a_ping(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(realtime, "HEARTBEAT_SECONDS", 0.2)
    monkeypatch.setattr(realtime, "POLL_SECONDS", 0.1)

    with client.websocket_connect(f"/ws/events?ticket={ticket(client)}") as socket:
        assert socket.receive_json() == {"type": "ping"}


def test_tickets_need_a_logged_in_user(app: FastAPI) -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as client:
        assert client.post("/api/v1/realtime/ticket").status_code == 401
