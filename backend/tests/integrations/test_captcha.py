from collections.abc import Callable
from urllib.parse import parse_qs

import httpx
import pytest

from app.integrations.captcha.siteverify import RecaptchaVerifier, TurnstileVerifier
from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import CaptchaResult

type Handler = Callable[[httpx.Request], httpx.Response]


def answering(status: int = 200, **body: object) -> httpx.AsyncClient:
    payload = {key.replace("_", "-") if key == "error_codes" else key: body[key] for key in body}
    return client(lambda _: httpx.Response(status, json=payload))


def client(handler: Handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_recaptcha_sends_secret_and_token_and_reads_the_score() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"success": True, "score": 0.7, "action": "login"})

    result = await RecaptchaVerifier(client(handler), "s3cret").verify("tok")

    assert result == CaptchaResult(success=True, score=0.7, action="login")
    assert seen[0].url.host == "www.google.com"
    # In the body, never in the URL: URLs end up in logs.
    assert parse_qs(seen[0].content.decode()) == {"secret": ["s3cret"], "response": ["tok"]}
    assert not seen[0].url.query


async def test_expired_token_is_a_refusal_not_an_error() -> None:
    http = answering(success=False, error_codes=["timeout-or-duplicate"])

    assert not (await RecaptchaVerifier(http, "s").verify("old")).success


async def test_recaptcha_v2_keys_are_reported_as_misconfiguration() -> None:
    with pytest.raises(IntegrationError, match="misconfigured"):
        await RecaptchaVerifier(answering(success=True), "s").verify("tok")


async def test_wrong_secret_is_our_error() -> None:
    http = answering(success=False, error_codes=["invalid-input-secret"])

    with pytest.raises(IntegrationError, match="misconfigured") as caught:
        await TurnstileVerifier(http, "bad").verify("tok")
    assert not isinstance(caught.value, IntegrationUnavailableError)


@pytest.mark.parametrize("status", [429, 500, 503])
async def test_vendor_outage_is_unavailable(status: int) -> None:
    with pytest.raises(IntegrationUnavailableError):
        await TurnstileVerifier(answering(status), "s").verify("tok")


async def test_timeout_is_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(IntegrationUnavailableError):
        await TurnstileVerifier(client(handler), "s").verify("tok")


async def test_turnstile_missing_action_is_tolerated_only_with_test_keys() -> None:
    real = await TurnstileVerifier(answering(success=True), "s").verify("tok")
    test = await TurnstileVerifier(answering(success=True), "s", test_keys=True).verify("tok")

    assert real.action == ""
    assert test.action is None
