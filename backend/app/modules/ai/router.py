from collections.abc import AsyncIterable

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse

from app.modules.ai.matching import MatchDep
from app.modules.ai.schemas import MatchEvent

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/match", response_class=EventSourceResponse)
async def match_mentors(match: MatchDep) -> AsyncIterable[MatchEvent]:
    """Mentors for a goal described in your own words.

    Server-sent events: first `matches` with the cards, then one `reason` per mentor.
    """
    async for event in match.events():
        yield event
