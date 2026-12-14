from app.core.exceptions import PermissionDeniedError


class CaptchaFailedError(PermissionDeniedError):
    code = "captcha_failed"
