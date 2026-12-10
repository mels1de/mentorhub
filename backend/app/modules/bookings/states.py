"""The booking state machine: every allowed move is one row of TRANSITIONS.

pending ──confirm──▶ confirmed ──complete──▶ completed
   │  ╲                  │
   │   decline/cancel    cancel
   │         ╲           │
 expire       ▶ cancelled ◀
   ▼
expired
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from app.modules.bookings.models import BookingStatus as S


class Action(StrEnum):
    CONFIRM = "confirm"
    DECLINE = "decline"
    CANCEL = "cancel"
    COMPLETE = "complete"
    EXPIRE = "expire"


class Actor(StrEnum):
    MENTEE = "mentee"
    MENTOR = "mentor"
    SYSTEM = "system"


class When(StrEnum):
    BEFORE_START = "before_start"
    AFTER_START = "after_start"
    AFTER_END = "after_end"


@dataclass(frozen=True, slots=True)
class Transition:
    to: S
    actors: frozenset[Actor]
    when: When


MENTEE, MENTOR, SYSTEM = Actor.MENTEE, Actor.MENTOR, Actor.SYSTEM


def _to(status: S, *actors: Actor, when: When) -> Transition:
    return Transition(status, frozenset(actors), when)


TRANSITIONS: dict[tuple[S, Action], Transition] = {
    (S.PENDING, Action.CONFIRM): _to(S.CONFIRMED, MENTOR, when=When.BEFORE_START),
    (S.PENDING, Action.DECLINE): _to(S.CANCELLED, MENTOR, when=When.BEFORE_START),
    (S.PENDING, Action.CANCEL): _to(S.CANCELLED, MENTEE, when=When.BEFORE_START),
    (S.CONFIRMED, Action.CANCEL): _to(S.CANCELLED, MENTEE, MENTOR, when=When.BEFORE_START),
    (S.CONFIRMED, Action.COMPLETE): _to(S.COMPLETED, MENTOR, SYSTEM, when=When.AFTER_END),
    (S.PENDING, Action.EXPIRE): _to(S.EXPIRED, SYSTEM, when=When.AFTER_START),
}


class TransitionError(Exception):
    """Base for the reasons a move is refused; the service maps them to API errors."""


class WrongStateError(TransitionError):
    pass


class WrongActorError(TransitionError):
    pass


class WrongTimeError(TransitionError):
    pass


def apply(
    status: S, action: Action, actor: Actor, *, start: datetime, end: datetime, now: datetime
) -> S:
    """The status after `action`, or a TransitionError saying why it isn't allowed."""
    transition = TRANSITIONS.get((status, action))
    if transition is None:
        raise WrongStateError(f"A {status} booking can't be {PAST_TENSE[action]}.")
    if actor not in transition.actors:
        raise WrongActorError(f"The {actor} can't {action} this booking.")
    match transition.when:
        case When.BEFORE_START if now >= start:
            raise WrongTimeError(
                f"The session has already started; it can't be {PAST_TENSE[action]}."
            )
        case When.AFTER_START if now < start:
            raise WrongTimeError("The session hasn't started yet.")
        case When.AFTER_END if now < end:
            raise WrongTimeError("The session can be completed only after it ends.")
    return transition.to


PAST_TENSE = {
    Action.CONFIRM: "confirmed",
    Action.DECLINE: "declined",
    Action.CANCEL: "cancelled",
    Action.COMPLETE: "completed",
    Action.EXPIRE: "expired",
}
