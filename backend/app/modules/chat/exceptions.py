from app.core.exceptions import NotFoundError


class ChatNotFoundError(NotFoundError):
    code = "chat_not_found"
