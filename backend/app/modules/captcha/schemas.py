from pydantic import BaseModel

from app.core.config import CaptchaProvider


class CaptchaConfigRead(BaseModel):
    provider: CaptchaProvider
    site_key: str | None
