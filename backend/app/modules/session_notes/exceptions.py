from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError


class NotesNotFoundError(NotFoundError):
    code = "notes_not_found"


class NotesNotAllowedError(BusinessRuleError):
    code = "notes_not_allowed"


class NotesSharedError(ConflictError):
    code = "notes_shared"
