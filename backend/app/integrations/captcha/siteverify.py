from typing import Any

import httpx
import structlog

from app.core.config import Settings
from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import CaptchaResult, CaptchaVerifier

RECAPTCHA_URL = "https://www.google.com/recaptcha/api/siteverify"
TURNSTILE_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"

# Our configuration is wrong, not the visitor's token.
CONFIG_ERRORS = {"missing-input-secret", "invalid-input-secret", "bad-request"}

logger = structlog.stdlib.get_logger(__name__)


async def _siteverify(http: httpx.AsyncClient, url: str, secret: str, token: str) -> dict[str, Any]:
    try:
        response = await http.post(url, data={"secret": secret, "response": token})
    except httpx.HTTPError as exc:
        raise IntegrationUnavailableError("The captcha service is unavailable.") from exc
    if response.status_code == 429 or response.status_code >= 500:
        raise IntegrationUnavailableError("The captcha service is unavailable.")
    try:
        data = response.json()
    except ValueError as exc:
        raise IntegrationError("The captcha service sent an unusable answer.") from exc
    if not isinstance(data, dict):
        raise IntegrationError("The captcha service sent an unusable answer.")

    errors = set(data.get("error-codes") or [])
    if "internal-error" in errors:
        raise IntegrationUnavailableError("The captcha service is unavailable.")
    if errors & CONFIG_ERRORS:
        logger.error("captcha_misconfigured", url=url, error_codes=sorted(errors))
        raise IntegrationError("The captcha check is misconfigured.")
    return data


class RecaptchaVerifier:
    """reCAPTCHA v3: never interrupts the visitor, returns a score from 0.0 (bot) to 1.0."""

    def __init__(self, http: httpx.AsyncClient, secret: str) -> None:
        self.http = http
        self.secret = secret

    async def verify(self, token: str) -> CaptchaResult:
        data = await _siteverify(self.http, RECAPTCHA_URL, self.secret, token)
        if not data.get("success"):
            return CaptchaResult(success=False)
        if "score" not in data or "action" not in data:
            # A v2 key pair also answers success=true, but without the score we rely on.
            raise IntegrationError("The captcha check is misconfigured.")
        return CaptchaResult(success=True, score=float(data["score"]), action=str(data["action"]))


class TurnstileVerifier:
    """Cloudflare Turnstile: pass or fail; suspicious visitors get an interactive check."""

    def __init__(self, http: httpx.AsyncClient, secret: str, *, test_keys: bool = False) -> None:
        self.http = http
        self.secret = secret
        self.test_keys = test_keys

    async def verify(self, token: str) -> CaptchaResult:
        data = await _siteverify(self.http, TURNSTILE_URL, self.secret, token)
        # Cloudflare's test keys never return the action; a real token without one is suspicious.
        action = None if self.test_keys else str(data.get("action") or "")
        return CaptchaResult(success=bool(data.get("success")), action=action)


def create_captcha_verifier(settings: Settings, http: httpx.AsyncClient) -> CaptchaVerifier | None:
    if settings.captcha_provider == "disabled":
        return None
    secret = settings.captcha_secret_key.get_secret_value()
    if settings.captcha_provider == "recaptcha":
        return RecaptchaVerifier(http, secret)
    return TurnstileVerifier(http, secret, test_keys=settings.captcha_uses_test_keys)
