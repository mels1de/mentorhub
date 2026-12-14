from app.core.exceptions import AppError, NotFoundError


class AIDisabledError(AppError):
    status_code = 503
    code = "ai_disabled"
    title = "Service Unavailable"


class ConversationNotFoundError(NotFoundError):
    code = "conversation_not_found"


class ConversationFullError(AppError):
    status_code = 409
    code = "conversation_full"
    title = "Conflict"


class PlanNotFoundError(NotFoundError):
    code = "plan_not_found"


class PlanConflictError(AppError):
    status_code = 409
    code = "plan_conflict"
    title = "Conflict"
