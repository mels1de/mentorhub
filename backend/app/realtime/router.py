import asyncio
import contextlib
from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from redis.asyncio.client import PubSub

from app.db.redis import RedisDep
from app.modules.auth.dependencies import CurrentUser
from app.realtime import TICKET_TTL, RealtimePublisher, RedisPublisher, Tickets, channel

# Proxies drop idle connections (nginx after its read timeout); a ping keeps them open and
# lets the browser notice a dead connection.
HEARTBEAT_SECONDS = 25
POLL_SECONDS = 1.0
POLICY_VIOLATION = 4401  # 4000-4999 are free for applications; mirrors HTTP 401

router = APIRouter(prefix="/realtime", tags=["realtime"])
ws_router = APIRouter()


class Ticket(BaseModel):
    ticket: str
    expires_in: int = Field(description="Seconds. Use it once, to open /ws/events?ticket=…")


def get_tickets(redis: RedisDep) -> Tickets:
    return Tickets(redis)


def get_publisher(redis: RedisDep) -> RealtimePublisher:
    return RedisPublisher(redis)


PublisherDep = Annotated[RealtimePublisher, Depends(get_publisher)]


@router.post("/ticket")
async def issue_ticket(
    user: CurrentUser, tickets: Annotated[Tickets, Depends(get_tickets)]
) -> Ticket:
    return Ticket(ticket=await tickets.issue(user.id), expires_in=int(TICKET_TTL.total_seconds()))


@ws_router.websocket("/ws/events")
async def events(websocket: WebSocket, ticket: str = "") -> None:
    """Pushes events (e.g. `{"type": "notification"}`) to the ticket's user; pings when idle."""
    redis: Redis = websocket.app.state.redis
    user_id = await Tickets(redis).redeem(ticket) if ticket else None
    if user_id is None:
        # Closing before accept() rejects the handshake (HTTP 403 for the browser).
        await websocket.close(code=POLICY_VIOLATION)
        return
    pubsub = redis.pubsub()
    # Subscribe before accepting: once the client sees the socket open, nothing is missed.
    await pubsub.subscribe(channel(user_id))
    await websocket.accept()
    forward = asyncio.create_task(_forward(websocket, pubsub))
    listen = asyncio.create_task(_until_closed(websocket))
    try:
        await asyncio.wait({forward, listen}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in (forward, listen):
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
                await task
        await pubsub.unsubscribe()
        await pubsub.aclose()


async def _forward(websocket: WebSocket, pubsub: PubSub) -> None:
    idle = 0.0
    while True:
        message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=POLL_SECONDS)
        if message is not None:
            await websocket.send_text(message["data"])
            idle = 0.0
            continue
        idle += POLL_SECONDS
        if idle >= HEARTBEAT_SECONDS:
            await websocket.send_json({"type": "ping"})
            idle = 0.0


async def _until_closed(websocket: WebSocket) -> None:
    """The client sends nothing we need, but reading is how a disconnect is noticed."""
    with contextlib.suppress(WebSocketDisconnect):
        while True:
            await websocket.receive_text()
