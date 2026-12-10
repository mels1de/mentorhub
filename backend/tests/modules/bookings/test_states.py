from datetime import UTC, datetime, timedelta

import pytest

from app.modules.bookings.models import BookingStatus as S
from app.modules.bookings.states import (
    TRANSITIONS,
    Action,
    Actor,
    WrongActorError,
    WrongStateError,
    WrongTimeError,
    apply,
)

START = datetime(2027, 1, 4, 10, tzinfo=UTC)
END = START + timedelta(hours=1)
BEFORE, DURING, AFTER = START - timedelta(minutes=1), START + timedelta(minutes=30), END


def run(status: S, action: Action, actor: Actor, now: datetime) -> S:
    return apply(status, action, actor, start=START, end=END, now=now)


@pytest.mark.parametrize(
    ("status", "action", "actor", "now", "result"),
    [
        (S.PENDING, Action.CONFIRM, Actor.MENTOR, BEFORE, S.CONFIRMED),
        (S.PENDING, Action.DECLINE, Actor.MENTOR, BEFORE, S.CANCELLED),
        (S.PENDING, Action.CANCEL, Actor.MENTEE, BEFORE, S.CANCELLED),
        (S.CONFIRMED, Action.CANCEL, Actor.MENTEE, BEFORE, S.CANCELLED),
        (S.CONFIRMED, Action.CANCEL, Actor.MENTOR, BEFORE, S.CANCELLED),
        (S.CONFIRMED, Action.COMPLETE, Actor.MENTOR, AFTER, S.COMPLETED),
        (S.CONFIRMED, Action.COMPLETE, Actor.SYSTEM, AFTER, S.COMPLETED),
        (S.PENDING, Action.EXPIRE, Actor.SYSTEM, START, S.EXPIRED),
    ],
)
def test_allowed_moves(status: S, action: Action, actor: Actor, now: datetime, result: S) -> None:
    assert run(status, action, actor, now) == result


def test_final_states_have_no_way_out() -> None:
    for status in (S.COMPLETED, S.CANCELLED, S.EXPIRED):
        for action in Action:
            with pytest.raises(WrongStateError):
                run(status, action, Actor.SYSTEM, AFTER)


@pytest.mark.parametrize(
    ("status", "action"),
    [(S.CONFIRMED, Action.CONFIRM), (S.CONFIRMED, Action.DECLINE), (S.PENDING, Action.COMPLETE)],
)
def test_moves_missing_from_the_table_are_refused(status: S, action: Action) -> None:
    with pytest.raises(WrongStateError):
        run(status, action, Actor.MENTOR, BEFORE)


@pytest.mark.parametrize(
    ("status", "action", "actor"),
    [
        (S.PENDING, Action.CONFIRM, Actor.MENTEE),
        (S.PENDING, Action.DECLINE, Actor.MENTEE),
        (S.PENDING, Action.CANCEL, Actor.MENTOR),
        (S.CONFIRMED, Action.COMPLETE, Actor.MENTEE),
        (S.PENDING, Action.EXPIRE, Actor.MENTOR),
    ],
)
def test_only_the_right_party_may_act(status: S, action: Action, actor: Actor) -> None:
    with pytest.raises(WrongActorError):
        run(status, action, actor, BEFORE)


@pytest.mark.parametrize(
    ("status", "action", "actor", "now"),
    [
        (S.PENDING, Action.CONFIRM, Actor.MENTOR, START),
        (S.CONFIRMED, Action.CANCEL, Actor.MENTEE, DURING),
        (S.CONFIRMED, Action.COMPLETE, Actor.MENTOR, DURING),
        (S.PENDING, Action.EXPIRE, Actor.SYSTEM, BEFORE),
    ],
)
def test_time_rules(status: S, action: Action, actor: Actor, now: datetime) -> None:
    with pytest.raises(WrongTimeError):
        run(status, action, actor, now)


def test_every_target_is_a_known_status_and_every_row_has_an_actor() -> None:
    for transition in TRANSITIONS.values():
        assert transition.to in S
        assert transition.actors
