from collections.abc import Awaitable, Callable
from typing import Annotated

import structlog
from fastapi import Depends, Header, Request

from app.core.config import Settings
from app.core.dependencies import SettingsDep
from app.integrations.exceptions import IntegrationUnavailableError
from app.integrations.ports import CaptchaVerifier
from app.modules.captcha.exceptions import CaptchaFailedError

logger = structlog.stdlib.get_logger(__name__)

REFUSED = (
    "We could not confirm that you are human. Turn off ad blockers for this page and try again."
)

CaptchaToken = Annotated[str | None, Header(alias="X-Captcha-Token", max_length=4096)]


def get_captcha_verifier(request: Request) -> CaptchaVerifier | None:
    verifier: CaptchaVerifier | None = request.app.state.captcha
    return verifier


CaptchaVerifierDep = Annotated[CaptchaVerifier | None, Depends(get_captcha_verifier)]


def captcha(
    action: str,
) -> Callable[[CaptchaVerifierDep, SettingsDep, CaptchaToken], Awaitable[None]]:
    """Route dependency: the request must carry a fresh captcha token issued for `action`."""

    async def dependency(
        verifier: CaptchaVerifierDep, settings: SettingsDep, token: CaptchaToken = None
    ) -> None:
        if verifier is not None:
            await check_captcha(verifier, settings, token, action)

    return dependency


async def check_captcha(
    verifier: CaptchaVerifier, settings: Settings, token: str | None, action: str
) -> None:
    if not token:
        logger.info("captcha_refused", action=action, reason="missing")
        raise CaptchaFailedError(REFUSED)
    try:
        result = await verifier.verify(token)
    except IntegrationUnavailableError:
        # Fail open: an outage at the vendor must not stop logins; rate limits still apply.
        logger.warning("captcha_skipped", action=action)
        return

    reason = None
    if not result.success:
        reason = "invalid_token"
    elif result.action is not None and result.action != action:
        reason = "wrong_action"
    elif result.score is not None and result.score < settings.captcha_min_score:
        reason = "low_score"
    if reason:
        logger.info("captcha_refused", action=action, reason=reason, score=result.score)
        raise CaptchaFailedError(REFUSED)
