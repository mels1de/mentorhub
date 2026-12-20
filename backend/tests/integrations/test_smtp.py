from typing import Any

import aiosmtplib
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.integrations.email.smtp import SmtpEmailSender
from app.integrations.ports import EmailMessage

MESSAGE = EmailMessage(to="someone@example.com", subject="Hi", text="Hello")


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    calls: dict[str, Any] = {}

    async def fake_send(message: object, **kwargs: Any) -> None:
        calls.update(kwargs)

    monkeypatch.setattr(aiosmtplib, "send", fake_send)
    return calls


async def test_empty_credentials_mean_no_login(sent: dict[str, Any]) -> None:
    settings = Settings(smtp_username="", smtp_password=SecretStr(""))

    await SmtpEmailSender(settings).send(MESSAGE)

    assert sent["username"] is None
    assert sent["password"] is None


async def test_credentials_are_passed_when_set(sent: dict[str, Any]) -> None:
    settings = Settings(smtp_username="relay-user", smtp_password=SecretStr("relay-pass"))

    await SmtpEmailSender(settings).send(MESSAGE)

    assert sent["username"] == "relay-user"
    assert sent["password"] == "relay-pass"
