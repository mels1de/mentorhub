from app.core.exceptions import AppError


class AIDisabledError(AppError):
    status_code = 503
    code = "ai_disabled"
    title = "Service Unavailable"
