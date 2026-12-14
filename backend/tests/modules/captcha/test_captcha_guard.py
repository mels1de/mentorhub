import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import CaptchaResult
from app.modules.captcha.dependencies import get_captcha_verifier
from tests.fakes import FakeCaptcha

pytestmark = pytest.mark.integration

REGISTER = {"email": "ann@example.com", "password": "correct horse battery", "role": "mentee"}
LEAD = {
    "name": "Ann",
    "email": "ann@example.com",
    "goal": "Get my first backend job",
    "consent": True,
}
TOKEN = {"X-Captcha-Token": "tok"}


@pytest.fixture
def captcha(app: FastAPI, api: AsyncClient) -> FakeCaptcha:
    fake = FakeCaptcha()
    app.dependency_overrides[get_captcha_verifier] = lambda: fake
    return fake


def passed(action: str | None, score: float | None = 0.9) -> CaptchaResult:
    return CaptchaResult(success=True, score=score, action=action)


@pytest.mark.parametrize(
    ("path", "body", "action", "expected"),
    [
        ("/auth/register", REGISTER, "register", 201),
        ("/auth/login", {"email": "a@example.com", "password": "nope-nope"}, "login", 401),
        ("/leads", LEAD, "lead", 202),
    ],
)
async def test_each_public_form_is_guarded(
    api: AsyncClient,
    captcha: FakeCaptcha,
    path: str,
    body: dict[str, object],
    action: str,
    expected: int,
) -> None:
    captcha.result = passed(action)

    without = await api.post(f"/api/v1{path}", json=body)
    with_token = await api.post(f"/api/v1{path}", json=body, headers=TOKEN)

    assert without.status_code == 403
    assert without.json()["code"] == "captcha_failed"
    assert with_token.status_code == expected
    assert captcha.tokens == ["tok"]


@pytest.mark.parametrize(
    "result",
    [
        CaptchaResult(success=False),
        passed("login"),
        passed("lead", score=0.49),
        passed(""),
    ],
    ids=["invalid", "token-of-another-form", "low-score", "no-action"],
)
async def test_bad_tokens_are_refused(
    api: AsyncClient, captcha: FakeCaptcha, result: CaptchaResult
) -> None:
    captcha.result = result

    response = await api.post("/api/v1/leads", json=LEAD, headers=TOKEN)

    assert response.status_code == 403
    assert response.json()["code"] == "captcha_failed"


@pytest.mark.parametrize("result", [passed("lead", score=0.5), passed(None, score=None)])
async def test_threshold_score_and_scoreless_providers_pass(
    api: AsyncClient, captcha: FakeCaptcha, result: CaptchaResult
) -> None:
    captcha.result = result

    assert (await api.post("/api/v1/leads", json=LEAD, headers=TOKEN)).status_code == 202


async def test_vendor_outage_lets_people_in(api: AsyncClient, captcha: FakeCaptcha) -> None:
    captcha.error = IntegrationUnavailableError("down")

    assert (await api.post("/api/v1/leads", json=LEAD, headers=TOKEN)).status_code == 202


async def test_misconfiguration_is_not_hidden(api: AsyncClient, captcha: FakeCaptcha) -> None:
    captcha.error = IntegrationError("misconfigured")

    assert (await api.post("/api/v1/leads", json=LEAD, headers=TOKEN)).status_code == 502


async def test_disabled_captcha_needs_no_token(api: AsyncClient) -> None:
    config = await api.get("/api/v1/captcha/config")

    assert config.json() == {"provider": "disabled", "site_key": None}
    assert (await api.post("/api/v1/leads", json=LEAD)).status_code == 202
