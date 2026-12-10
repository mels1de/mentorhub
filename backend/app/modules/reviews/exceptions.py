from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError


class ReviewNotFoundError(NotFoundError):
    code = "review_not_found"


class ReviewExistsError(ConflictError):
    code = "review_exists"


class ReviewNotAllowedError(BusinessRuleError):
    code = "review_not_allowed"


class ReviewLockedError(BusinessRuleError):
    code = "review_locked"
