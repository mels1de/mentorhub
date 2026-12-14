from fastapi import APIRouter

from app.core.dependencies import SettingsDep
from app.modules.captcha.schemas import CaptchaConfigRead

router = APIRouter(prefix="/captcha", tags=["captcha"])


@router.get("/config")
async def captcha_config(settings: SettingsDep) -> CaptchaConfigRead:
    """Which captcha the forms must use. Site keys are public by design."""
    enabled = settings.captcha_provider != "disabled"
    return CaptchaConfigRead(
        provider=settings.captcha_provider,
        site_key=settings.captcha_site_key if enabled else None,
    )
