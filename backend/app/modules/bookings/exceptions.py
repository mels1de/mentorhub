from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError


class BookingNotFoundError(NotFoundError):
    code = "booking_not_found"


class SlotUnavailableError(BusinessRuleError):
    code = "slot_unavailable"


class SlotTakenError(ConflictError):
    code = "slot_taken"


class MenteeBusyError(ConflictError):
    code = "mentee_busy"


class BookingStateError(ConflictError):
    code = "booking_state_conflict"


class BookingTimeError(BusinessRuleError):
    code = "booking_time_rule"
