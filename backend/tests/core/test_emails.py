from pathlib import Path
from typing import Any

import pytest
from jinja2 import UndefinedError

from app.core.config import Settings
from app.emails import TEMPLATES, render

BOOKING: dict[str, Any] = {
    "when": "Mon 04 Jan 2027, 18:00-19:00 (Europe/Kyiv time)",
    "mentor_name": "Olena Kovalenko",
    "duration": 60,
    "price": "45.50",
    "note": "Code review",
    "reason": "Sick",
    "cancelled_by": "mentee",
    "bookings_url": "http://app/bookings",
    "mentor_url": "http://app/mentors/1",
    "review_url": "http://app/bookings?period=past",
}
CONTEXT: dict[str, dict[str, Any]] = {
    "verify_email": {"link": "http://app/verify-email#token=t", "hours": 24},
    "reset_password": {"link": "http://app/reset-password#token=t", "minutes": 30},
    "login_code": {"code": "123456", "minutes": 10},
    **{
        f"lead_followup_{step}": {
            "name": "Ann",
            "goal": "Learn FastAPI",
            "catalog_url": "http://app/mentors",
            "register_url": "http://app/register",
            "mentors": [{"name": "Olena", "headline": "Python", "url": "http://app/mentors/1"}],
            "unsubscribe_url": "http://app/unsubscribe?lead=1&token=t",
        }
        for step in range(3)
    },
    **{
        f"booking_{e}": BOOKING
        for e in (
            "requested",
            "confirmed",
            "declined",
            "cancelled",
            "completed",
            "expired",
            "reminder",
        )
    },
}


def test_every_email_has_both_versions_and_a_test_context() -> None:
    names = {p.stem for p in Path(TEMPLATES).glob("*.txt")}

    assert names == {p.stem for p in Path(TEMPLATES).glob("*.html")} - {"base", "_macros", "_lead"}
    assert names == set(CONTEXT)


@pytest.mark.parametrize("name", sorted(CONTEXT))
def test_templates_render(settings: Settings, name: str) -> None:
    message = render(
        name, to="a@example.com", subject="Subject", settings=settings, **CONTEXT[name]
    )

    assert message.html is not None
    assert "<html" in message.html
    assert "MentorHub" in message.html
    assert "<" not in message.text


def test_user_content_is_escaped_in_html_but_kept_in_text(settings: Settings) -> None:
    context = BOOKING | {"note": '<script>alert("x")</script>', "mentor_name": "Ann & Bob"}

    message = render(
        "booking_requested", to="a@example.com", subject="S", settings=settings, **context
    )

    assert message.html is not None
    assert "<script>" not in message.html
    assert "&lt;script&gt;" in message.html
    assert "Ann &amp; Bob" in message.html
    assert '<script>alert("x")</script>' in message.text


def test_a_missing_variable_fails_loudly(settings: Settings) -> None:
    with pytest.raises(UndefinedError):
        render("login_code", to="a@example.com", subject="S", settings=settings, code="1")
