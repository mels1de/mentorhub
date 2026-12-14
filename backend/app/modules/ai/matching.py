from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

import structlog
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionDep
from app.integrations.exceptions import IntegrationError
from app.integrations.ports import ChatMessage, EmbeddingClient, LLMClient
from app.modules.ai.calls import complete
from app.modules.ai.dependencies import AIQuota, EmbeddingsDep, LLMDep
from app.modules.ai.prompts import MATCH_REMINDER, MATCH_SYSTEM, escape, source_block
from app.modules.ai.retrieval import Retriever
from app.modules.ai.schemas import MatchesFound, MatchExplained, MatchRequest
from app.modules.mentors.schemas import MentorCard
from app.modules.mentors.service import MentorService, MentorServiceDep

MATCHES = 4
REASON_MAX_TOKENS = 250

logger = structlog.stdlib.get_logger(__name__)


@dataclass(frozen=True)
class Candidate:
    card: MentorCard
    profile: str


class MentorFinder:
    """Search alone decides who is shown and in which order."""

    def __init__(
        self, session: AsyncSession, embeddings: EmbeddingClient, mentors: MentorService
    ) -> None:
        self.session = session
        self.embeddings = embeddings
        self.mentors = mentors

    async def find(self, request: MatchRequest) -> list[Candidate]:
        # commit() gives the connection back to the pool: a slow model must not drain it.
        await self.session.commit()
        [vector] = await self.embeddings.embed([request.goal], kind="query")
        found = await Retriever(self.session).mentors(
            vector, limit=MATCHES, max_price=request.max_price
        )
        cards = await self.mentors.cards([mentor.mentor_id for mentor in found])
        return [
            Candidate(cards[mentor.mentor_id], mentor.content)
            for mentor in found
            if mentor.mentor_id in cards
        ]


@dataclass(frozen=True)
class Match:
    """What the model explains. Holds no DB session: it is closed before streaming starts."""

    goal: str
    candidates: list[Candidate]
    llm: LLMClient

    async def events(self) -> AsyncIterator[MatchesFound | MatchExplained]:
        yield MatchesFound(mentors=[candidate.card for candidate in self.candidates])
        # One call per mentor: with all profiles in one prompt a small model mixes up whose
        # skills are whose, and one hostile bio could rewrite what is said about the others.
        for candidate in self.candidates:
            yield MatchExplained(mentor_id=candidate.card.id, reason=await self._reason(candidate))

    async def _reason(self, candidate: Candidate) -> str | None:
        prompt = (
            f"{source_block(1, candidate.profile)}\n\n"
            f"<goal>\n{escape(self.goal)}\n</goal>\n\n{MATCH_REMINDER}"
        )
        try:
            return await complete(
                self.llm,
                [ChatMessage(role="user", content=prompt)],
                feature="match",
                system=MATCH_SYSTEM,
                max_tokens=REASON_MAX_TOKENS,
            )
        except IntegrationError:
            # The list is useful without explanations.
            logger.warning("match_reason_failed", model=self.llm.model, exc_info=True)
            return None


async def prepare_match(
    request: MatchRequest,
    session: SessionDep,
    embeddings: EmbeddingsDep,
    llm: LLMDep,
    mentors: MentorServiceDep,
    _quota: Annotated[None, AIQuota],
) -> Match:
    """Everything that can fail with a proper status code, before the first byte is sent."""
    candidates = await MentorFinder(session, embeddings, mentors).find(request)
    return Match(goal=request.goal, candidates=candidates, llm=llm)


MatchDep = Annotated[Match, Depends(prepare_match)]
