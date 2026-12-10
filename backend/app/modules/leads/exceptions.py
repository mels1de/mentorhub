from app.core.exceptions import NotFoundError


class InvalidUnsubscribeLinkError(NotFoundError):
    code = "invalid_unsubscribe_link"
