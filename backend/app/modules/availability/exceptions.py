from app.core.exceptions import BusinessRuleError


class OverrideOutOfRangeError(BusinessRuleError):
    code = "override_out_of_range"
